# ABOUTME: Pytest tests for scripts/taiga_sync_from_push.py, the fork workflow's push-to-Taiga driver.
# ABOUTME: Covers the PR floor, de-duplication, skip rules, merged sub-PRs, push ranges and the update script.
import io
import json
import os
import sys
import urllib.error
from email.message import Message
from types import TracebackType

import pytest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))

import taiga_sync_from_push as sync  # noqa: E402
from taiga_sync_from_push import (  # noqa: E402
    ZERO_SHA,
    GitHubError,
    commits_in_push,
    fetch_merged_children,
    labels_at,
    fetch_pulls,
    min_pr_from_env,
    sync_pr,
    upstream_prs_for_commits,
    with_merged_sub_prs,
)

BEFORE = "b" * 40
AFTER = "a" * 40


def gh_pr(number, title="", body="", branch="feature/x", labels=(), merged=True, base="main",
          merged_at="2026-11-09T12:00:00Z", head_repo="MrsBohemian/Cholobots"):
    """A PR in the shape GET repos/{repo}/commits/{sha}/pulls (and GET pulls) returns."""
    return {
        "number": number,
        "title": title,
        "body": body,
        "head": {"ref": branch, "repo": {"full_name": head_repo} if head_repo else None},
        "base": {"ref": base},
        "labels": [{"name": name} for name in labels],
        "merged_at": merged_at if merged else None,
        "html_url": f"https://github.com/MrsBohemian/Cholobots/pull/{number}",
    }


def fake_fetch(mapping):
    return lambda sha: mapping.get(sha, [])


class Recorder:
    """Captures update-script calls and returns a preset exit code per ref."""

    def __init__(self, failing_refs=()):
        self.calls = []
        self.failing_refs = {str(ref) for ref in failing_refs}

    def __call__(self, argv, env_extra):
        self.calls.append((argv, env_extra))
        ref = argv[-3]
        return 1 if ref in self.failing_refs else 0


def numbers(prs):
    return [pr["number"] for pr in prs]


# --- floor and filtering ----------------------------------------------------


def test_floor_skips_pr_7_and_keeps_pr_8():
    logs = []
    prs = upstream_prs_for_commits(
        ["s6", "s7", "s8"],
        fake_fetch({"s6": [gh_pr(6)], "s7": [gh_pr(7)], "s8": [gh_pr(8)]}),
        min_pr=8,
        log=logs.append,
    )
    assert numbers(prs) == [8]
    assert "PR #7 is below TAIGA_SYNC_MIN_UPSTREAM_PR=8, skipped" in logs
    assert "PR #6 is below TAIGA_SYNC_MIN_UPSTREAM_PR=8, skipped" in logs


def test_dedupes_pr_seen_through_merge_and_head_commits():
    prs = upstream_prs_for_commits(
        ["head", "merge"],
        fake_fetch({"head": [gh_pr(9)], "merge": [gh_pr(9)]}),
        min_pr=8,
        log=lambda _: None,
    )
    assert numbers(prs) == [9]


def test_skips_unmerged_and_non_main_base():
    logs = []
    prs = upstream_prs_for_commits(
        ["s1"],
        fake_fetch({"s1": [gh_pr(10, merged=False), gh_pr(11, base="feature/x"), gh_pr(12)]}),
        min_pr=8,
        log=logs.append,
    )
    assert numbers(prs) == [12]
    assert any("PR #10" in line and "not merged" in line for line in logs)
    assert any("PR #11" in line and "feature/x" in line for line in logs)


def test_commit_without_pr_is_skipped():
    logs = []
    prs = upstream_prs_for_commits(["lonely"], fake_fetch({}), min_pr=8, log=logs.append)
    assert prs == []
    assert "commit lonely has no upstream PR, skipped" in logs


def test_order_follows_commit_order():
    prs = upstream_prs_for_commits(
        ["s1", "s2", "s3"],
        fake_fetch({"s1": [gh_pr(14)], "s2": [gh_pr(9)], "s3": [gh_pr(14), gh_pr(11)]}),
        min_pr=8,
        log=lambda _: None,
    )
    assert numbers(prs) == [14, 9, 11]


def test_returned_pr_carries_what_the_update_needs():
    [pr] = upstream_prs_for_commits(
        ["s1"],
        fake_fetch({"s1": [gh_pr(8, title="#184: x", body=None, branch="feature/184-x",
                                   labels=("close-tasks-on-merge",))]}),
        min_pr=8,
        log=lambda _: None,
    )
    assert pr == {
        "number": 8,
        "title": "#184: x",
        "body": "",
        "branch": "feature/184-x",
        "labels": ["close-tasks-on-merge"],
        "url": "https://github.com/MrsBohemian/Cholobots/pull/8",
        "merged_at": "2026-11-09T12:00:00Z",
        "head_repo": "MrsBohemian/Cholobots",
    }


def test_min_pr_env_defaults_to_8_and_rejects_non_int():
    assert min_pr_from_env({}) == 8
    assert min_pr_from_env({"TAIGA_SYNC_MIN_UPSTREAM_PR": ""}) == 8
    assert min_pr_from_env({"TAIGA_SYNC_MIN_UPSTREAM_PR": "12"}) == 12
    with pytest.raises(ValueError):
        min_pr_from_env({"TAIGA_SYNC_MIN_UPSTREAM_PR": "eight"})


# --- merged sub-PRs -----------------------------------------------------------


def parent_pr(number=20, branch="feature/346-x", merged_at="2026-11-09T12:00:00Z",
              head_repo="MrsBohemian/Cholobots"):
    [pr] = upstream_prs_for_commits(
        ["s1"],
        fake_fetch({"s1": [gh_pr(number, title=f"#346: parent {number}", branch=branch,
                                 merged_at=merged_at, head_repo=head_repo)]}),
        min_pr=8,
        log=lambda _: None,
    )
    return pr


def fake_children(mapping):
    return lambda branch: mapping.get(branch, [])


def test_merged_sub_pr_is_synced_after_its_parent():
    logs = []
    child = gh_pr(21, title="fix(#361): y", base="feature/346-x", branch="fix/361-y",
                  labels=("mark-done-on-merge",), merged_at="2026-11-09T11:00:00Z")
    prs = with_merged_sub_prs([parent_pr()], fake_children({"feature/346-x": [child]}),
                              min_pr=8, log=logs.append)
    assert numbers(prs) == [20, 21]
    assert prs[1] == {
        "number": 21,
        "title": "fix(#361): y",
        "body": "",
        "branch": "fix/361-y",
        "labels": ["mark-done-on-merge"],
        "url": "https://github.com/MrsBohemian/Cholobots/pull/21",
        "merged_at": "2026-11-09T11:00:00Z",
        "head_repo": "MrsBohemian/Cholobots",
    }
    assert "PR #21 merged into feature/346-x, reaches main through #20" in logs


def test_sub_pr_merged_after_parent_is_skipped():
    logs = []
    child = gh_pr(21, base="feature/346-x", branch="fix/361-y", merged_at="2026-11-09T13:00:00Z")
    prs = with_merged_sub_prs([parent_pr()], fake_children({"feature/346-x": [child]}),
                              min_pr=8, log=logs.append)
    assert numbers(prs) == [20]
    assert any("PR #21" in line and "after" in line for line in logs)


def test_closed_unmerged_sub_pr_is_skipped():
    logs = []
    child = gh_pr(21, base="feature/346-x", branch="fix/361-y", merged=False)
    prs = with_merged_sub_prs([parent_pr()], fake_children({"feature/346-x": [child]}),
                              min_pr=8, log=logs.append)
    assert numbers(prs) == [20]
    assert any("PR #21" in line and "not merged" in line for line in logs)


def test_nested_sub_prs_are_followed():
    children = fake_children({
        "feature/346-x": [gh_pr(21, base="feature/346-x", branch="feature/347-z",
                                merged_at="2026-11-09T11:00:00Z")],
        "feature/347-z": [gh_pr(22, base="feature/347-z", branch="fix/361-y",
                                merged_at="2026-11-09T10:00:00Z")],
    })
    prs = with_merged_sub_prs([parent_pr()], children, min_pr=8, log=lambda _: None)
    assert numbers(prs) == [20, 21, 22]


def test_sub_pr_seen_from_two_parents_is_synced_once():
    shared = gh_pr(22, base="feature/a", branch="fix/361-y", merged_at="2026-11-09T09:00:00Z")
    children = fake_children({
        "feature/a": [shared],
        "feature/b": [shared, gh_pr(20, base="feature/b", branch="feature/a",
                                    merged_at="2026-11-09T10:00:00Z")],
    })
    prs = with_merged_sub_prs([parent_pr(20, branch="feature/a"), parent_pr(21, branch="feature/b")],
                              children, min_pr=8, log=lambda _: None)
    assert numbers(prs) == [20, 22, 21]


def test_sub_pr_below_floor_is_not_synced_but_its_sub_prs_are():
    logs = []
    children = fake_children({
        "feature/346-x": [gh_pr(7, base="feature/346-x", branch="feature/old",
                                merged_at="2026-11-09T11:00:00Z")],
        "feature/old": [gh_pr(22, base="feature/old", branch="fix/361-y",
                              merged_at="2026-11-09T10:00:00Z")],
    })
    prs = with_merged_sub_prs([parent_pr()], children, min_pr=8, log=logs.append)
    assert numbers(prs) == [20, 22]
    assert "PR #22 merged into feature/old, reaches main through #7" in logs


def test_fork_head_branch_is_not_looked_up():
    logs = []

    def children(branch):
        raise AssertionError(f"unexpected lookup of {branch!r}")

    for head_repo in ("someone/Cholobots", None):
        prs = with_merged_sub_prs([parent_pr(branch="main", head_repo=head_repo)], children,
                                  min_pr=8, log=logs.append)
        assert numbers(prs) == [20]
    assert any("PR #20" in line and "fork" in line for line in logs)


def test_sub_pr_below_floor_is_skipped():
    logs = []
    child = gh_pr(7, base="feature/346-x", branch="fix/361-y", merged_at="2026-11-09T11:00:00Z")
    prs = with_merged_sub_prs([parent_pr()], fake_children({"feature/346-x": [child]}),
                              min_pr=8, log=logs.append)
    assert numbers(prs) == [20]
    assert any("PR #7" in line and "TAIGA_SYNC_MIN_UPSTREAM_PR" in line for line in logs)


def test_parent_without_branch_is_not_looked_up():
    def children(branch):
        raise AssertionError(f"unexpected lookup of {branch!r}")

    prs = with_merged_sub_prs([parent_pr(branch="")], children, min_pr=8, log=lambda _: None)
    assert numbers(prs) == [20]


def test_main_syncs_sub_pr_with_its_own_labels(monkeypatch):
    run_update = Recorder()
    child = gh_pr(21, title="fix(#361): y", base="feature/346-x", branch="fix/361-y",
                  labels=("mark-done-on-merge",), merged_at="2026-11-09T11:00:00Z")
    looked_up = []

    def fetch_children(branch, token):
        looked_up.append((branch, token))
        return [child] if branch == "feature/346-x" else []

    monkeypatch.setenv("GITHUB_TOKEN", "tok")
    monkeypatch.delenv("TAIGA_SYNC_MIN_UPSTREAM_PR", raising=False)
    rc = sync.main(["--before", ZERO_SHA, "--after", AFTER], run_git=FakeGit(),
                   fetch=lambda sha, token: [gh_pr(20, title="#346: x", branch="feature/346-x")],
                   fetch_children=fetch_children, run_update=run_update,
                   fetch_events=lambda n, t: [])

    assert rc == 0
    assert ("feature/346-x", "tok") in looked_up
    assert [argv[-3:] for argv, _ in run_update.calls] == [
        ["346", "20", "https://github.com/MrsBohemian/Cholobots/pull/20"],
        ["361", "21", "https://github.com/MrsBohemian/Cholobots/pull/21"],
    ]
    assert run_update.calls[0][1]["PR_LABELS"] == ""
    assert run_update.calls[1][1]["PR_LABELS"] == "mark-done-on-merge"


def test_main_children_github_error_is_a_red_run(monkeypatch, capsys):
    def fetch_children(branch, token):
        raise GitHubError("GET pulls?base=feature/346-x failed: HTTP 403")

    run_update = Recorder()
    monkeypatch.setenv("GITHUB_TOKEN", "tok")
    rc = sync.main(["--before", ZERO_SHA, "--after", AFTER], run_git=FakeGit(),
                   fetch=lambda sha, token: [gh_pr(20, title="#346: x", branch="feature/346-x")],
                   fetch_children=fetch_children, run_update=run_update,
                   fetch_events=lambda n, t: [])
    assert rc == 1
    assert "HTTP 403" in capsys.readouterr().err
    assert run_update.calls == []


def label_event(kind, name, created_at):
    return {"event": kind, "label": {"name": name}, "created_at": created_at}


def test_labels_at_undoes_label_changes_made_after_the_merge():
    events = [
        label_event("labeled", "mark-done-on-merge", "2026-11-09T10:00:00Z"),
        label_event("unlabeled", "mark-done-on-merge", "2026-11-09T13:00:00Z"),
        label_event("labeled", "close-tasks-on-merge", "2026-11-09T14:00:00Z"),
        {"event": "assigned", "created_at": "2026-11-09T15:00:00Z"},
    ]
    # Merged 11:00: the done label was on, removed at 13:00; the close label was added at 14:00.
    assert sorted(labels_at(["close-tasks-on-merge"], events, "2026-11-09T11:00:00Z")) == [
        "mark-done-on-merge"]


def test_labels_at_keeps_changes_made_at_or_before_the_merge():
    events = [label_event("labeled", "mark-done-on-merge", "2026-11-09T11:00:00Z")]
    assert labels_at(["mark-done-on-merge"], events, "2026-11-09T11:00:00Z") == ["mark-done-on-merge"]


def test_sub_pr_labels_are_those_at_its_merge_not_current():
    child = gh_pr(21, title="fix(#361): y", base="feature/346-x", branch="fix/361-y",
                  labels=("mark-done-on-merge",), merged_at="2026-11-09T11:00:00Z")
    events = {21: [label_event("labeled", "mark-done-on-merge", "2026-11-09T13:00:00Z")]}
    prs = with_merged_sub_prs([parent_pr()], fake_children({"feature/346-x": [child]}),
                              min_pr=8, log=lambda m: None,
                              fetch_events=lambda number: events[number])
    assert prs[1]["labels"] == []


def test_main_syncs_sub_pr_with_labels_from_its_merge_time(monkeypatch):
    run_update = Recorder()
    child = gh_pr(21, title="fix(#361): y", base="feature/346-x", branch="fix/361-y",
                  labels=(), merged_at="2026-11-09T11:00:00Z")
    events = [label_event("labeled", "mark-done-on-merge", "2026-11-09T10:00:00Z"),
              label_event("unlabeled", "mark-done-on-merge", "2026-11-09T13:00:00Z")]
    monkeypatch.setenv("GITHUB_TOKEN", "tok")
    monkeypatch.delenv("TAIGA_SYNC_MIN_UPSTREAM_PR", raising=False)
    rc = sync.main(["--before", ZERO_SHA, "--after", AFTER], run_git=FakeGit(),
                   fetch=lambda sha, token: [gh_pr(20, title="#346: x", branch="feature/346-x")],
                   fetch_children=lambda b, t: [child] if b == "feature/346-x" else [],
                   run_update=run_update, fetch_events=lambda n, t: events)
    assert rc == 0
    assert run_update.calls[1][1]["PR_LABELS"] == "mark-done-on-merge"


def test_fetch_label_events_requests_the_pr_issue_events(monkeypatch):
    urls = []

    def fake_get(url, token):
        urls.append(url)
        return []

    monkeypatch.setattr(sync, "_get_json", fake_get)
    assert sync.fetch_label_events(21, "tok") == []
    assert urls == ["https://api.github.com/repos/MrsBohemian/Cholobots/issues/21/events"
                    "?per_page=100&page=1"]


# --- push range ---------------------------------------------------------------


class FakeGit:
    def __init__(self, known=(), rev_list=""):
        self.known = set(known)
        self.rev_list = rev_list
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)
        if args[0] == "cat-file":
            return (0 if args[2].split("^")[0] in self.known else 1), ""
        if args[0] == "rev-list":
            return 0, self.rev_list
        raise AssertionError(f"unexpected git call {args}")


def test_zero_before_processes_only_after():
    git = FakeGit()
    logs = []
    assert commits_in_push(ZERO_SHA, AFTER, git, log=logs.append) == [AFTER]
    assert not any(call[0] == "rev-list" for call in git.calls)
    assert logs


def test_unknown_before_processes_only_after():
    git = FakeGit(known=())
    logs = []
    assert commits_in_push(BEFORE, AFTER, git, log=logs.append) == [AFTER]
    assert any(BEFORE in line for line in logs)


def test_known_before_lists_range_oldest_first():
    git = FakeGit(known={BEFORE}, rev_list="c1\nc2\n")
    assert commits_in_push(BEFORE, AFTER, git, log=lambda _: None) == ["c1", "c2"]
    assert ["rev-list", "--reverse", f"{BEFORE}..{AFTER}"] in git.calls


# --- driving the update script ------------------------------------------------


def test_drives_update_script_per_claimed_ref():
    run_update = Recorder()
    pr = {
        "number": 8,
        "title": "#184: Run the Taiga sync on the fork",
        "body": "Some text\nFixes bug #12\n",
        "branch": "feature/184-fork-taiga-sync",
        "labels": ["close-tasks-on-merge", "mark-done-on-merge"],
        "url": "https://github.com/MrsBohemian/Cholobots/pull/8",
    }
    assert sync_pr(pr, run_update, log=lambda _: None) is True

    assert [argv[1:] for argv, _ in run_update.calls] == [
        ["--skip-if-synced", "184", "8", pr["url"]],
        ["--skip-if-synced", "12", "8", pr["url"]],
    ]
    for argv, env_extra in run_update.calls:
        assert argv[0].endswith("taiga-update-on-merge.sh")
        assert env_extra == {"PR_LABELS": "close-tasks-on-merge mark-done-on-merge"}


def test_bare_mention_drives_nothing():
    run_update = Recorder()
    logs = []
    pr = {
        "number": 9,
        "title": "docs: mention #184 in passing",
        "body": "See #12 for context.",
        "branch": "docs/notes",
        "labels": [],
        "url": "https://github.com/MrsBohemian/Cholobots/pull/9",
    }
    assert sync_pr(pr, run_update, log=logs.append) is True
    assert run_update.calls == []
    assert any("claims no Taiga item" in line for line in logs)


def test_dry_run_is_passed_through():
    run_update = Recorder()
    pr = {"number": 8, "title": "#184: x", "body": "", "branch": "", "labels": [],
          "url": "https://github.com/MrsBohemian/Cholobots/pull/8"}
    sync_pr(pr, run_update, dry_run=True, log=lambda _: None)
    [(argv, _)] = run_update.calls
    assert argv[1:] == ["--dry-run", "--skip-if-synced", "184", "8", pr["url"]]


def test_update_failure_continues_then_exits_nonzero(monkeypatch, capsys):
    run_update = Recorder(failing_refs={184})
    fetch = fake_fetch({
        "c1": [gh_pr(8, title="#184: first", body="Fixes bug #12")],
        "c2": [gh_pr(9, title="fix(#13): second")],
    })
    git = FakeGit(known={BEFORE}, rev_list="c1\nc2\n")
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.delenv("TAIGA_SYNC_MIN_UPSTREAM_PR", raising=False)

    rc = sync.main(["--before", BEFORE, "--after", AFTER],
                   run_git=git, fetch=lambda sha, token: fetch(sha),
                   fetch_children=lambda b, t: [], run_update=run_update,
                   fetch_events=lambda n, t: [])

    assert rc == 1
    assert [argv[-3] for argv, _ in run_update.calls] == ["184", "12", "13"]


def test_main_reads_push_range_from_env_and_succeeds(monkeypatch):
    run_update = Recorder()
    seen = []

    def fetch(sha, token):
        seen.append((sha, token))
        return [gh_pr(8, title="#184: x")]

    monkeypatch.setenv("GITHUB_TOKEN", "tok")
    monkeypatch.setenv("PUSH_BEFORE", ZERO_SHA)
    monkeypatch.setenv("PUSH_AFTER", AFTER)
    rc = sync.main([], run_git=FakeGit(), fetch=fetch, fetch_children=lambda b, t: [],
                   run_update=run_update)

    assert rc == 0
    assert seen == [(AFTER, "tok")]
    assert len(run_update.calls) == 1


def test_main_requires_github_token(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    rc = sync.main(["--before", ZERO_SHA, "--after", AFTER],
                   run_git=FakeGit(), fetch=lambda s, t: [], fetch_children=lambda b, t: [],
                   run_update=Recorder())
    assert rc == 2


def test_main_github_error_is_a_red_run(monkeypatch, capsys):
    def fetch(sha, token):
        raise GitHubError("GET commits/aaa/pulls failed: HTTP 403")

    monkeypatch.setenv("GITHUB_TOKEN", "tok")
    rc = sync.main(["--before", ZERO_SHA, "--after", AFTER],
                   run_git=FakeGit(), fetch=fetch, fetch_children=lambda b, t: [],
                   run_update=Recorder())
    assert rc == 1
    assert "HTTP 403" in capsys.readouterr().err


# --- GitHub read --------------------------------------------------------------


class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        return None


def test_fetch_pulls_requests_upstream_commit_pulls(monkeypatch):
    captured = {}

    def urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        return FakeResponse(json.dumps([gh_pr(8)]).encode())

    monkeypatch.setattr(sync.urllib.request, "urlopen", urlopen)
    assert numbers(fetch_pulls("abc", "tok")) == [8]
    assert captured["url"] == "https://api.github.com/repos/MrsBohemian/Cholobots/commits/abc/pulls"
    assert captured["headers"]["Authorization"] == "Bearer tok"
    assert captured["headers"]["Accept"] == "application/vnd.github+json"


def test_fetch_pulls_http_error_names_the_status(monkeypatch):
    def urlopen(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 404, "Not Found", Message(), io.BytesIO(b"{}"))

    monkeypatch.setattr(sync.urllib.request, "urlopen", urlopen)
    with pytest.raises(GitHubError, match="HTTP 404"):
        fetch_pulls("abc", "tok")


def test_fetch_merged_children_requests_closed_prs_on_the_base_branch(monkeypatch):
    captured = {}

    def urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        return FakeResponse(json.dumps([gh_pr(21, base="feature/346-x")]).encode())

    monkeypatch.setattr(sync.urllib.request, "urlopen", urlopen)
    assert numbers(fetch_merged_children("feature/346-x", "tok")) == [21]
    assert captured["url"] == (
        "https://api.github.com/repos/MrsBohemian/Cholobots/pulls"
        "?state=closed&base=feature%2F346-x&per_page=100&page=1"
    )
    assert captured["headers"]["Authorization"] == "Bearer tok"
    assert captured["headers"]["Accept"] == "application/vnd.github+json"


def test_fetch_merged_children_follows_pages(monkeypatch):
    urls = []
    pages = {1: [gh_pr(100 + n) for n in range(100)], 2: [gh_pr(300)]}

    def urlopen(request, timeout):
        urls.append(request.full_url)
        page = int(request.full_url.rsplit("page=", 1)[1])
        return FakeResponse(json.dumps(pages[page]).encode())

    monkeypatch.setattr(sync.urllib.request, "urlopen", urlopen)
    assert len(fetch_merged_children("feature/346-x", "tok")) == 101
    assert [url.rsplit("&", 1)[1] for url in urls] == ["page=1", "page=2"]


def test_fetch_merged_children_http_error_names_the_status(monkeypatch):
    def urlopen(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", Message(), io.BytesIO(b"{}"))

    monkeypatch.setattr(sync.urllib.request, "urlopen", urlopen)
    with pytest.raises(GitHubError, match="HTTP 403"):
        fetch_merged_children("feature/346-x", "tok")
