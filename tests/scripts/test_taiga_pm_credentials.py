# ABOUTME: Offline tests for the interactive product manager Taiga credentials setup.
# ABOUTME: Verify identity checks, password secrecy and private file creation.
import getpass
import json
import stat
import sys
import warnings
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from taiga_pm_credentials import TaigaError, main

PASSWORD = " fake-test-secret "
HOST = "https://backlog.growthgarage.org"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CHOLOBOTS_TAIGA_PM_CREDENTIALS", raising=False)
    monkeypatch.delenv("TAIGA_API_URL", raising=False)
    factory = Mock()
    factory.return_value.get.return_value = {
        "username": "pm",
        "full_name": "Test Manager",
    }
    return factory


def run(client, *args):
    return main(
        list(args),
        prompt=lambda _: "pm",
        secret=lambda _: PASSWORD,
        client_factory=client,
    )


def test_private_credentials_verified_before_saving(tmp_path, client, capsys):
    assert run(client) == 0
    client.assert_called_once_with(HOST, "pm", PASSWORD)
    client.return_value.get.assert_called_once_with("/api/v1/users/me")
    path = tmp_path / ".config/cholobots/taiga-pm.json"
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert json.loads(path.read_text()) == {"username": "pm", "password": PASSWORD}
    out, err = capsys.readouterr()
    assert f"Saved credentials for pm (Test Manager) to {path}" in out
    assert PASSWORD.strip() not in out + err


def test_existing_file_requires_force_and_replacement_is_private(
    tmp_path, client, monkeypatch, capsys
):
    path = tmp_path / "custom"
    monkeypatch.setenv("CHOLOBOTS_TAIGA_PM_CREDENTIALS", "~/custom")
    path.write_text("old")
    path.chmod(0o644)
    assert run(client) == 1
    assert "--force" in capsys.readouterr().err
    client.assert_not_called()
    assert path.read_text() == "old"
    assert run(client, "--force") == 0
    assert json.loads(path.read_text())["password"] == PASSWORD
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_force_does_not_overwrite_symlink_target(tmp_path, client):
    target = tmp_path / "target"
    target.write_text("unrelated")
    path = tmp_path / "credentials"
    path.symlink_to(target)
    assert run(client, "--path", str(path), "--force") == 0
    assert not path.is_symlink()
    assert target.read_text() == "unrelated"


@pytest.mark.parametrize("failure", ["auth", "profile"])
def test_verification_error_is_not_echoed(tmp_path, client, capsys, failure):
    (client if failure == "auth" else client.return_value.get).side_effect = TaigaError(
        PASSWORD
    )
    path = tmp_path / "credentials"
    assert run(client, "--path", str(path)) == 1
    assert not path.exists()
    out, err = capsys.readouterr()
    assert "ERROR:" in err
    assert PASSWORD.strip() not in out + err


@pytest.mark.parametrize("profile,reason", [
    ({"username": "slave1-codex"}, "personal Taiga account"),
    ({}, "verify your Taiga login"),
    (None, "verify your Taiga login"),
])
def test_invalid_identity_cannot_replace_credentials(tmp_path, client, profile, reason, capsys):
    client.return_value.get.return_value = profile
    path = tmp_path / "credentials"
    path.write_text("old")
    assert run(client, "--path", str(path), "--force") == 1
    assert reason in capsys.readouterr().err
    assert path.read_text() == "old"


def test_getpass_fallback_cannot_echo_password(client, capsys):
    def fallback(_):
        warnings.warn("cannot hide input", getpass.GetPassWarning)
        pytest.fail("must not continue when the terminal would echo input")

    assert main([], prompt=lambda _: "pm", secret=fallback, client_factory=client) == 1
    assert "interactive terminal" in capsys.readouterr().err
    client.assert_not_called()


def test_inherited_foreign_host_requires_explicit_override(client, monkeypatch, capsys):
    monkeypatch.setenv("TAIGA_API_URL", HOST + ".example")
    assert run(client) == 1
    assert "--api-url" in capsys.readouterr().err
    client.assert_not_called()
    assert run(client, "--api-url", "https://taiga.example/") == 0
    client.assert_called_once_with("https://taiga.example", "pm", PASSWORD)


@pytest.mark.parametrize(
    "url", ["http://taiga.example", HOST + "@other.example", HOST + "/{a,b}"]
)
def test_unsafe_endpoint_rejected(client, url, capsys):
    assert run(client, "--api-url", url) == 1
    assert "HTTPS Taiga origin" in capsys.readouterr().err
    client.assert_not_called()
