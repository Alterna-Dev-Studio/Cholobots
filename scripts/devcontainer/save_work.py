# ABOUTME: Copies a devcontainer clone's unpushed work into the host repo as refs/saved/<name>/<stamp>/*.
# ABOUTME: Local git only (no network, no credentials); the container orchestrators run it before deleting a clone.
"""Save what a launch.sh clone holds that no remote has, before it is deleted.

The clone lives under /tmp (often tmpfs), so its work is copied into the host
repo, which survives a reboot:

- every local branch with a commit no remote-tracking ref contains becomes
  `refs/saved/<name>/<stamp>/<branch>`;
- a detached HEAD with such a commit becomes `.../HEAD`;
- uncommitted changes to tracked files plus untracked files (never ignored
  ones such as `.env`) become a commit on top of HEAD, `.../wip`, built with a
  throwaway index so the clone's own index and branches are untouched.

A pushed branch is not saved: `git push -u upstream <branch>` updates
`refs/remotes/upstream/<branch>`, so it is excluded by `--not --remotes`.
The objects are fetched, so a saved ref is self-contained in the host repo.
A commit already saved under `refs/saved/<name>/` is not saved again.

Never raises: the orchestrators call it from signal cleanup too, so every git
call is bounded by what is left of `timeout`.
"""

import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SAVED_REF_ROOT = "refs/saved"
# Scratch refs written inside the clone so the host can fetch a detached HEAD
# and the WIP commit by name.
_CLONE_SCRATCH = "refs/cholobots-saved"
_WIP_IDENTITY = {
    "GIT_AUTHOR_NAME": "Cholobots orchestrator",
    "GIT_AUTHOR_EMAIL": "orchestrator@cholobots.invalid",
    "GIT_COMMITTER_NAME": "Cholobots orchestrator",
    "GIT_COMMITTER_EMAIL": "orchestrator@cholobots.invalid",
}


@dataclass
class SaveResult:
    ok: bool
    refs: list[str] = field(default_factory=list)
    error: str | None = None


class _SaveError(Exception):
    pass


class _Git:
    """git runner bounded by one deadline for the whole save."""

    def __init__(self, deadline):
        self.deadline = deadline

    def __call__(self, repo, *args, env=None, check=True):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise _SaveError("time budget for saving the clone's work ran out")
        # The clone was written by the container user, so trust it explicitly;
        # -c reaches the upload-pack a local fetch spawns too.
        argv = ["git", "-c", f"safe.directory={repo}", "-C", str(repo), *args]
        try:
            result = subprocess.run(
                argv, capture_output=True, text=True, timeout=remaining,
                env={**os.environ, **(env or {})},
            )
        except subprocess.TimeoutExpired:
            raise _SaveError(f"git {args[0]} timed out") from None
        except OSError as e:
            raise _SaveError(f"git {args[0]} could not run: {e}") from None
        if check and result.returncode != 0:
            first = (result.stderr or "").strip().splitlines()[:1]
            raise _SaveError(f"git {args[0]} failed (exit {result.returncode})"
                             + (f": {first[0]}" if first else ""))
        return result


def _has_unpushed(git, clone, rev):
    return bool(git(clone, "rev-list", "-n", "1", rev, "--not", "--remotes").stdout.strip())


def _wip_commit(git, clone):
    """Commit tracked changes and untracked files on top of HEAD, or None."""
    status = git(clone, "status", "--porcelain", "--untracked-files=all").stdout
    if not status.strip():
        return None
    has_head = git(clone, "rev-parse", "--verify", "-q", "HEAD", check=False).returncode == 0
    scratch = tempfile.mkdtemp(prefix="cholobots-save-")
    try:
        env = {"GIT_INDEX_FILE": os.path.join(scratch, "index")}
        if has_head:
            git(clone, "read-tree", "HEAD", env=env)
        git(clone, "add", "-A", env=env)
        tree = git(clone, "write-tree", env=env).stdout.strip()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    # Dates from HEAD keep the commit id stable for the same tree, so a second
    # save of the same work is recognised as a duplicate.
    dates = dict(_WIP_IDENTITY)
    args = ["commit-tree", tree, "-m", "WIP: uncommitted work saved before the clone was deleted"]
    if has_head:
        stamp = git(clone, "log", "-1", "--format=%ct", "HEAD").stdout.strip()
        dates["GIT_AUTHOR_DATE"] = dates["GIT_COMMITTER_DATE"] = f"{stamp} +0000"
        args += ["-p", "HEAD"]
    return git(clone, *args, env=dates).stdout.strip()


def _already_saved(git, repo_root, name):
    out = git(repo_root, "for-each-ref", "--format=%(objectname)",
              f"{SAVED_REF_ROOT}/{name}/").stdout
    return set(out.split())


def save_clone_work(repo_root, clone_path, name, timeout=60):
    """Copy the clone's unpushed work into `repo_root` under refs/saved/<name>/.

    Returns SaveResult(ok, refs, error): `refs` are the host refs written by
    this call. ok is False when the work could not be saved, in which case the
    caller must keep the clone.
    """
    clone = Path(clone_path)
    if not (clone / ".git").is_dir():
        # No clone (already removed), or a worktree whose commits are already
        # in the host repo.
        return SaveResult(ok=True)
    git = _Git(time.monotonic() + timeout)
    try:
        sources = {}  # clone ref -> name under refs/saved/<name>/<stamp>/
        heads = git(clone, "for-each-ref", "--format=%(refname)", "refs/heads").stdout.split()
        for head in heads:
            if _has_unpushed(git, clone, head):
                sources[head] = head.removeprefix("refs/heads/")
        detached = git(clone, "symbolic-ref", "-q", "HEAD", check=False).returncode != 0
        if detached and _has_unpushed(git, clone, "HEAD"):
            git(clone, "update-ref", f"{_CLONE_SCRATCH}/HEAD", "HEAD")
            sources[f"{_CLONE_SCRATCH}/HEAD"] = "HEAD"
        wip = _wip_commit(git, clone)
        if wip:
            git(clone, "update-ref", f"{_CLONE_SCRATCH}/wip", wip)
            sources[f"{_CLONE_SCRATCH}/wip"] = "wip"

        saved = _already_saved(git, repo_root, name)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        refspecs, written = [], []
        for src, leaf in sources.items():
            if git(clone, "rev-parse", src).stdout.strip() in saved:
                continue
            dst = f"{SAVED_REF_ROOT}/{name}/{stamp}/{leaf}"
            refspecs.append(f"+{src}:{dst}")
            written.append(dst)
        if refspecs:
            git(repo_root, "fetch", "--quiet", "--no-tags", str(clone), *refspecs)
        return SaveResult(ok=True, refs=written)
    except _SaveError as e:
        return SaveResult(ok=False, error=str(e))
