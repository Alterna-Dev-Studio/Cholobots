#!/usr/bin/env python3
# ABOUTME: Run the post-merge Taiga sync for a push to the fork's main: each pushed commit -> its merged upstream PR,
# ABOUTME: plus the sub-PRs merged into that PR's branch; applies floor and de-duplication, drives taiga-update-on-merge.sh.
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS_DIR)

from taiga_closing_refs import extract_closing_refs  # noqa: E402

UPSTREAM_REPO = "MrsBohemian/Cholobots"
UPDATE_SCRIPT = os.path.join(SCRIPTS_DIR, "taiga-update-on-merge.sh")
MIN_PR_ENV = "TAIGA_SYNC_MIN_UPSTREAM_PR"
# Upstream PRs below #8 are never synced. PR #7 is #32's dump-only PR and #32
# carries close-tasks-on-merge, so processing it would close #93/#96/#101
# unfinished. PRs up to #7 merged while no sync could run and are never replayed.
DEFAULT_MIN_PR = 8
ZERO_SHA = "0" * 40
GITHUB_API = "https://api.github.com"
PAGE_SIZE = 100


class GitHubError(Exception):
    """A GitHub API read failed; the message names the HTTP status or cause."""


def min_pr_from_env(environ):
    """The PR-number floor; a missing or empty value never lowers it below the default."""
    raw = (environ.get(MIN_PR_ENV) or "").strip()
    if not raw:
        return DEFAULT_MIN_PR
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{MIN_PR_ENV} must be an integer, got {raw!r}") from None


def default_run_git(args):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    return result.returncode, result.stdout


def commits_in_push(before, after, run_git, log=print):
    """Pushed commits, oldest first. Without a usable `before`, only `after`."""
    if before == ZERO_SHA:
        log(f"Push created the branch (before is all zeros); processing only {after}")
        return [after]
    rc, _ = run_git(["cat-file", "-e", f"{before}^{{commit}}"])
    if rc != 0:
        log(f"Push base {before} is not in the local clone; processing only {after}")
        return [after]
    rc, out = run_git(["rev-list", "--reverse", f"{before}..{after}"])
    if rc != 0:
        raise RuntimeError(f"git rev-list {before}..{after} failed")
    return [line.strip() for line in out.splitlines() if line.strip()]


def _get_json(url, token):
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "cholobots-taiga-sync",
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise GitHubError(f"GET {url} failed: HTTP {exc.code}") from None
    except urllib.error.URLError as exc:
        raise GitHubError(f"GET {url} failed: {exc.reason}") from None


def fetch_pulls(sha, token, repo=UPSTREAM_REPO):
    """The PRs GitHub associates with a commit (both a merge commit and a PR's own commits resolve)."""
    return _get_json(f"{GITHUB_API}/repos/{repo}/commits/{sha}/pulls", token)


def fetch_merged_children(branch, token, repo=UPSTREAM_REPO):
    """Every closed PR whose base is `branch`, across all pages; callers check `merged_at`."""
    base = urllib.parse.quote(branch, safe="")
    pulls = []
    page = 1
    while True:
        url = (f"{GITHUB_API}/repos/{repo}/pulls"
               f"?state=closed&base={base}&per_page={PAGE_SIZE}&page={page}")
        batch = _get_json(url, token)
        pulls.extend(batch)
        if len(batch) < PAGE_SIZE:
            return pulls
        page += 1


def fetch_label_events(number, token, repo=UPSTREAM_REPO):
    """Every issue event of a PR, oldest first, across all pages; callers read the label ones."""
    events = []
    page = 1
    while True:
        url = f"{GITHUB_API}/repos/{repo}/issues/{number}/events?per_page={PAGE_SIZE}&page={page}"
        batch = _get_json(url, token)
        events.extend(batch)
        if len(batch) < PAGE_SIZE:
            return events
        page += 1


def labels_at(current, events, merged_at):
    """The label names a PR carried at `merged_at`, undoing label events made after it.

    A label added after the merge is dropped, one removed after it is restored, so a
    later relabel never triggers or suppresses a Taiga effect the merge did not.
    """
    cutoff = _merged_time(merged_at)
    labels = list(current)
    for event in reversed(events):
        kind = event.get("event")
        name = (event.get("label") or {}).get("name")
        if kind not in ("labeled", "unlabeled") or not name:
            continue
        if _merged_time(event["created_at"]) <= cutoff:
            continue
        if kind == "labeled" and name in labels:
            labels.remove(name)
        elif kind == "unlabeled" and name not in labels:
            labels.append(name)
    return labels


def _selected(pr):
    """The fields sync_pr and the sub-PR walk need, in one shape for parents and sub-PRs."""
    head = pr.get("head") or {}
    return {
        "number": pr["number"],
        "title": pr.get("title") or "",
        "body": pr.get("body") or "",
        "branch": head.get("ref") or "",
        "labels": [label["name"] for label in pr.get("labels") or []],
        "url": pr["html_url"],
        "merged_at": pr["merged_at"],
        # A fork PR's head ref names a branch in the fork (or a deleted fork: None).
        "head_repo": (head.get("repo") or {}).get("full_name") or "",
    }


def upstream_prs_for_commits(shas, fetch, min_pr, base="main", log=print):
    """Merged PRs into `base` at or above `min_pr`, each once, in first-seen order."""
    selected = []
    seen = set()
    for sha in shas:
        pulls = fetch(sha)
        if not pulls:
            log(f"commit {sha} has no upstream PR, skipped")
            continue
        for pr in pulls:
            number = pr["number"]
            if number in seen:
                continue
            seen.add(number)
            if not pr.get("merged_at"):
                log(f"PR #{number} is not merged, skipped")
            elif pr["base"]["ref"] != base:
                # A stacked sub-PR is synced by with_merged_sub_prs when its parent reaches base.
                log(f"PR #{number} targets {pr['base']['ref']}, not {base}; "
                    f"synced through its parent once that reaches {base}")
            elif number < min_pr:
                log(f"PR #{number} is below {MIN_PR_ENV}={min_pr}, skipped")
            else:
                selected.append(_selected(pr))
    return selected


def _merged_time(value):
    # GitHub writes UTC with a trailing Z; the self-hosted runner's python3 may predate 3.11's support for it.
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def with_merged_sub_prs(prs, fetch_children, min_pr, repo=UPSTREAM_REPO, log=print,
                        fetch_events=None):
    """The given PRs, each followed depth-first by the PRs merged into its branch before it merged.

    A sub-PR (a stacked bug or story PR merged into another PR's branch) is synced
    with its own claims and labels when its parent reaches main, directly or through
    further parents. The match is by branch name, not commit ancestry, because
    /merge-train rebases and squash-merges parents, which drops a sub-PR's commits
    from main. Accepted residual risk: if a branch name is reused after its PR closed
    unmerged, a sub-PR merged into the old branch is synced with the new parent.
    Only branches of `repo` are followed: a fork PR's head ref names a fork branch.
    A merged sub-PR below `min_pr` is not synced, but its own sub-PRs are followed.
    A sub-PR's labels are rebuilt as of its merge from `fetch_events` (its issue events),
    because it may be relabeled before its parent reaches main; without it the current
    labels are used. A root PR below `min_pr` is not walked: the floor drops pre-floor
    history, whose sub-PRs would otherwise be replayed with it.
    """
    seen = {pr["number"] for pr in prs}
    result = []

    def walk(parent):
        if not parent["branch"]:
            return
        if parent["head_repo"] != repo:
            log(f"PR #{parent['number']} comes from fork {parent['head_repo'] or '(deleted)'}; "
                f"its sub-PRs are not looked up")
            return
        parent_merged = _merged_time(parent["merged_at"])
        for child in fetch_children(parent["branch"]):
            number = child["number"]
            if number in seen:
                continue
            seen.add(number)
            where = f"sub-PR of #{parent['number']}"
            if not child.get("merged_at"):
                log(f"PR #{number} ({where}) is not merged, skipped")
            elif _merged_time(child["merged_at"]) > parent_merged:
                log(f"PR #{number} ({where}) merged after #{parent['number']}, skipped")
            elif number < min_pr:
                log(f"PR #{number} ({where}) is below {MIN_PR_ENV}={min_pr}, skipped; "
                    f"its sub-PRs are still followed")
                walk(_selected(child))
            else:
                log(f"PR #{number} merged into {parent['branch']}, "
                    f"reaches main through #{parent['number']}")
                sub = _selected(child)
                if fetch_events is not None:
                    sub["labels"] = labels_at(sub["labels"], fetch_events(number), sub["merged_at"])
                result.append(sub)
                walk(sub)

    for pr in prs:
        result.append(pr)
        walk(pr)
    return result


def default_run_update(argv, env_extra):
    # TAIGA_* come from the inherited environment; no secret is ever on argv.
    return subprocess.run(argv, env={**os.environ, **env_extra}).returncode


def sync_pr(pr, run_update, dry_run=False, log=print):
    """Run the update script for every ref the PR claims. True when every call succeeded."""
    refs = extract_closing_refs(pr["branch"], pr["title"], pr["body"])
    if not refs:
        log(f"PR #{pr['number']} claims no Taiga item")
        return True
    flags = ["--dry-run"] if dry_run else []
    env_extra = {"PR_LABELS": " ".join(pr["labels"])}
    ok = True
    for ref in refs:
        log(f"PR #{pr['number']}: syncing Taiga #{ref} (labels: {env_extra['PR_LABELS'] or 'none'})")
        argv = [UPDATE_SCRIPT, *flags, "--skip-if-synced", str(ref), str(pr["number"]), pr["url"]]
        if run_update(argv, env_extra) != 0:
            log(f"PR #{pr['number']}: update for Taiga #{ref} failed")
            ok = False
    return ok


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Sync Taiga for the upstream PRs merged in a push to the fork's main.")
    parser.add_argument("--before", default=os.environ.get("PUSH_BEFORE", ""),
                        help="SHA before the push (default: $PUSH_BEFORE)")
    parser.add_argument("--after", default=os.environ.get("PUSH_AFTER", ""),
                        help="SHA after the push (default: $PUSH_AFTER)")
    parser.add_argument("--dry-run", action="store_true",
                        help="pass --dry-run to taiga-update-on-merge.sh")
    return parser.parse_args(argv)


def main(argv=None, run_git=default_run_git, fetch=fetch_pulls,
         fetch_children=fetch_merged_children, run_update=default_run_update,
         fetch_events=fetch_label_events):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print("ERROR: GITHUB_TOKEN is required", file=sys.stderr)
        return 2
    if not args.after:
        print("ERROR: --after (or PUSH_AFTER) is required", file=sys.stderr)
        return 2
    try:
        min_pr = min_pr_from_env(os.environ)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    try:
        shas = commits_in_push(args.before or ZERO_SHA, args.after, run_git)
        print(f"{len(shas)} commit(s) in push; {MIN_PR_ENV}={min_pr}")
        prs = upstream_prs_for_commits(shas, lambda sha: fetch(sha, token), min_pr)
        prs = with_merged_sub_prs(prs, lambda branch: fetch_children(branch, token), min_pr,
                                  fetch_events=lambda number: fetch_events(number, token))
    except (GitHubError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    failed = [pr["number"] for pr in prs if not sync_pr(pr, run_update, dry_run=args.dry_run)]
    if failed:
        print(f"ERROR: Taiga update failed for PR(s) {', '.join(f'#{n}' for n in failed)}",
              file=sys.stderr)
        return 1
    print(f"Synced {len(prs)} upstream PR(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
