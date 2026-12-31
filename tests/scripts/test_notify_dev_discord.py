# ABOUTME: Test the planning report webhook with offline HTTP responses.
# ABOUTME: Cover message splitting, mention suppression and safe delivery errors.
import json
from unittest.mock import Mock
from urllib.error import URLError

import pytest

from scripts.notify_dev_discord import main

URL = "https://discord.invalid/api/webhooks/123/private-token"
ENV = "DEV_DISCORD_WEBHOOK_URL"


@pytest.fixture
def message(tmp_path, monkeypatch):
    monkeypatch.setenv(ENV, URL)
    path = tmp_path / "message.txt"
    path.write_text("¡Hola! @everyone <@123> <@&456>\n", encoding="utf-8")
    return path


def test_posts_file_as_json_without_pings(message):
    transport = Mock(return_value=(204, None))
    assert main(["--message-file", str(message)], transport=transport) == 0
    method, url, headers, body = transport.call_args.args
    assert (method, url, headers) == ("POST", URL, {"Content-Type": "application/json"})
    assert json.loads(body) == {
        "content": message.read_text(encoding="utf-8"),
        "allowed_mentions": {"parse": []},
    }
    transport.assert_called_once()


@pytest.mark.parametrize("value", [None, ""])
def test_missing_webhook_only_suggests_manual_paste(message, monkeypatch, capsys, value):
    monkeypatch.chdir(message.parent)
    (message.parent / ".env").write_text(f"{ENV}={URL}\n")
    if value is None:
        monkeypatch.delenv(ENV)
    else:
        monkeypatch.setenv(ENV, value)
    transport = Mock()
    assert main(["--message-file", str(message)], transport=transport) == 2
    transport.assert_not_called()
    assert capsys.readouterr().err == "DEV_DISCORD_WEBHOOK_URL is not set; paste the message yourself\n"


@pytest.mark.parametrize(
    "chunks",
    [
        [("é" * 749 + "\n") * 2] * 3,
        ["a" * 2000, "b" * 2000, "c" * 500],
        ["x" * 2000, "\nnext line"],
    ],
)
def test_preserves_lines_and_hard_splits_overlong_text(message, chunks):
    message.write_text("".join(chunks), encoding="utf-8")
    transport = Mock(return_value=(200, {}))
    assert main(["--message-file", str(message)], transport=transport) == 0
    bodies = [json.loads(call.args[3]) for call in transport.call_args_list]
    assert [body["content"] for body in bodies] == chunks
    assert all(body["allowed_mentions"] == {"parse": []} for body in bodies)


def test_http_error_stops_delivery_and_hides_url_and_response(message, capsys):
    message.write_text("A" * 4500)
    transport = Mock(side_effect=[(204, None), (400, {"message": URL})])
    assert main(["--message-file", str(message)], transport=transport) == 1
    assert transport.call_count == 2
    assert capsys.readouterr() == ("", "ERROR: webhook returned HTTP 400\n")


@pytest.mark.parametrize("error", [URLError(URL), RuntimeError(URL)])
def test_transport_error_does_not_expose_webhook(message, capsys, error):
    transport = Mock(side_effect=error)
    assert main(["--message-file", str(message)], transport=transport) == 1
    assert capsys.readouterr() == ("", "ERROR: webhook request failed\n")


@pytest.mark.parametrize("data", [None, b"\xff", b"  \n"])
def test_missing_invalid_or_empty_file_makes_no_request(message, capsys, data):
    if data is None:
        message.unlink()
    else:
        message.write_bytes(data)
    transport = Mock()
    assert main(["--message-file", str(message)], transport=transport) == 1
    transport.assert_not_called()
    assert capsys.readouterr().err.startswith("ERROR:")


def test_urllib_uses_timeout_and_reports_redirect_status(message, monkeypatch, capsys):
    # Let the opener process a real redirect status so following it would send twice.
    redirect = Mock(code=302, msg="Found")
    redirect.info.return_value = {"location": "https://other.invalid/"}
    send = Mock(return_value=redirect)
    monkeypatch.setattr("urllib.request.getproxies", lambda: {})
    monkeypatch.setattr("urllib.request.HTTPSHandler.https_open", send)
    assert main(["--message-file", str(message)]) == 1
    send.assert_called_once()
    assert send.call_args.args[0].timeout == 30
    assert capsys.readouterr() == ("", "ERROR: webhook returned HTTP 302\n")
