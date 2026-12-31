# ABOUTME: Test the read-only Taiga comment CLI with fake paginated history responses.
# ABOUTME: Cover ref lookup, filtering, ordering, output and failure handling.
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from taiga_item_comments import main  # noqa: E402
from taiga_client import TaigaClient, TaigaError, TaigaHttpError  # noqa: E402


class FakeClient(TaigaClient):
    """Exercise the real list_all with a server that caps pages at one entry."""

    def __init__(self, entries=(), failure=None):
        self.entries = list(entries)
        self.failure = failure
        self.calls = []

    def get(self, path, **params):
        self.calls.append((path, params))
        if path.endswith("/by_ref"):
            if self.failure == 404:
                raise TaigaHttpError(404, "https://private.invalid/secret")
            return {"id": 987}
        page = params["page"]
        if self.failure and page == 2:
            raise TaigaHttpError(self.failure, "https://private.invalid/secret")
        if page > len(self.entries) and page > 1:
            raise TaigaHttpError(404, path)
        return self.entries[page - 1:page]


def entry(day, text, username="lee", deleted=None):
    return {
        "id": f"uuid-{day}",
        "user": {"username": username, "name": "Lee Smith"},
        "created_at": f"2026-12-{day:02d}T00:00:00Z",
        "comment": text,
        "delete_comment_date": deleted,
    }


@pytest.mark.parametrize("kind,collection,history", [
    ("story", "userstories", "userstory"),
    ("issue", "issues", "issue"),
    ("epic", "epics", "epic"),
])
def test_paths_and_paged_json(kind, collection, history, capsys):
    client = FakeClient([entry(2, "second"), entry(1, "first\nline two")])
    assert main(["53", "--type", kind, "--json"], client_factory=lambda: client) == 0
    lookup, *pages = client.calls
    assert lookup == (f"/api/v1/{collection}/by_ref", {"ref": 53, "project": 39})
    assert pages == [
        (f"/api/v1/history/{history}/987", {"type": "comment", "page": page, "page_size": 100})
        for page in (1, 2, 3)
    ]
    assert json.loads(capsys.readouterr().out) == {
        "ref": 53, "type": kind, "count": 2,
        "comments": [
            {"id": "uuid-1", "author_username": "lee", "author_name": "Lee Smith",
             "created": "2026-12-01T00:00:00Z", "text": "first\nline two"},
            {"id": "uuid-2", "author_username": "lee", "author_name": "Lee Smith",
             "created": "2026-12-02T00:00:00Z", "text": "second"},
        ],
    }


def test_filters_are_exact_and_case_sensitive(capsys):
    client = FakeClient([
        entry(4, "PM feedback", username="Lee"),
        entry(3, "PM feedback", username="leena"),
        entry(2, "pm feedback"),
        entry(1, "earlier PM feedback from wiki:page"),
    ])
    args = ["53", "--type", "epic", "--project-id", "42", "--grep", "PM feedback", "--author", "lee", "--json"]
    assert main(args, client_factory=lambda: client) == 0
    assert client.calls[0][1]["project"] == 42
    result = json.loads(capsys.readouterr().out)
    assert result["count"] == len(result["comments"]) == 1
    assert result["comments"][0]["id"] == "uuid-1"


def test_text_excludes_deleted_and_empty_comments(capsys):
    client = FakeClient([
        entry(6, "last"), entry(5, "deleted", deleted="2026-12-07T00:00:00Z"),
        entry(4, ""), entry(3, None), entry(2, "  "), entry(1, "first"),
    ])
    assert main(["53", "--type", "issue"], client_factory=lambda: client) == 0
    out = capsys.readouterr().out
    assert "deleted" not in out
    assert out.index("first") < out.index("last")
    assert out.rstrip().endswith("count: 2")


def test_empty_history(capsys):
    assert main(["53", "--type", "story"], client_factory=FakeClient) == 0
    assert capsys.readouterr().out == "count: 0\n"


@pytest.mark.parametrize("status", [404, 503])
def test_unknown_ref_or_failed_later_page_never_prints_partial_results_or_secrets(status, capsys):
    client = FakeClient([entry(2, "recent")], failure=status)
    assert main(["53", "--type", "story", "--json"], client_factory=lambda: client) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("ERROR:") and str(status) in err
    assert "secret" not in err


def test_auth_error_does_not_print_credentials(capsys):
    def failed_auth():
        raise TaigaError("transport failed with secret")

    assert main(["53", "--type", "epic"], client_factory=failed_auth) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("ERROR:")
    assert "secret" not in err
