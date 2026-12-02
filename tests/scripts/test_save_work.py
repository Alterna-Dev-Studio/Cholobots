# ABOUTME: Pytest tests for scripts/devcontainer/save_work.py against real git repos in tmp_path.
# ABOUTME: Proves a container clone's unpushed commits, detached HEAD and uncommitted files reach host refs.
import os
import subprocess
import sys

from conftest import make_host_repo

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts", "devcontainer"))

from save_work import save_clone_work  # noqa: E402

_IDENTITY = ["-c", "user.name=Sandbox", "-c", "user.email=sandbox@example.invalid"]


def git(cwd, *args):
    return subprocess.run(
        ["git", *_IDENTITY, *args], cwd=cwd, check=True, capture_output=True, text=True,
    ).stdout.strip()


def make_clone(tmp_path):
    """A host repo with an `upstream` bare remote, and a shallow clone of the
    host with `upstream` added and fetched, the way launch.sh and a worker
    leave it. Returns (host, clone)."""
    host = make_host_repo(tmp_path / "repos", remote="upstream")
    (host / "a.txt").write_text("a\n")
    git(host, "add", "a.txt")
    git(host, "commit", "-q", "-m", "base")
    git(host, "push", "-q", "upstream", "main")
    clone = tmp_path / "parallel-fix-bugs" / "bug-101"
    clone.parent.mkdir(parents=True)
    git(tmp_path, "clone", "-q", "--depth", "1", "--branch", "main", f"file://{host}", str(clone))
    upstream_url = git(host, "remote", "get-url", "upstream")
    git(clone, "remote", "add", "upstream", upstream_url)
    git(clone, "fetch", "-q", "upstream")
    (clone / ".gitignore").write_text(".env\n")
    git(clone, "add", ".gitignore")
    git(clone, "commit", "-q", "-m", "ignore .env")
    git(clone, "push", "-q", "upstream", "HEAD:main")
    git(clone, "fetch", "-q", "upstream")
    return host, clone


def commit_fix(clone, branch="fix/101-thing"):
    git(clone, "switch", "-q", "-c", branch, "upstream/main")
    (clone / "a.txt").write_text("fixed\n")
    git(clone, "commit", "-q", "-am", "fix(#101): thing")
    return git(clone, "rev-parse", "HEAD")


def saved_refs(host):
    out = git(host, "for-each-ref", "--format=%(refname)", "refs/saved")
    return out.splitlines() if out else []


class TestSavesUnpushedWork:
    def test_unpushed_branch_lands_in_host_refs(self, tmp_path):
        """#309: the worker committed, the push failed, and teardown deleted
        the only copy. The commit must survive in the host repo."""
        host, clone = make_clone(tmp_path)
        sha = commit_fix(clone)

        result = save_clone_work(host, clone, "bug-101")

        assert result.ok, result.error
        [ref] = result.refs
        assert ref.startswith("refs/saved/bug-101/") and ref.endswith("/fix/101-thing")
        assert git(host, "rev-parse", ref) == sha
        assert git(host, "show", f"{ref}:a.txt") == "fixed"
        assert not (host / ".git" / "shallow").exists()

    def test_a_pushed_branch_is_not_saved(self, tmp_path):
        """`git push -u upstream <branch>` updates refs/remotes/upstream/<branch>,
        so a successful worker's branch counts as pushed (Codex P2 on PR #50)."""
        host, clone = make_clone(tmp_path)
        commit_fix(clone)
        git(clone, "push", "-q", "-u", "upstream", "fix/101-thing")

        result = save_clone_work(host, clone, "bug-101")

        assert result.ok and result.refs == []
        assert saved_refs(host) == []

    def test_a_clean_clone_saves_nothing(self, tmp_path):
        host, clone = make_clone(tmp_path)

        result = save_clone_work(host, clone, "bug-101")

        assert result.ok and result.refs == []

    def test_uncommitted_and_untracked_files_are_saved_but_ignored_ones_are_not(self, tmp_path):
        host, clone = make_clone(tmp_path)
        head = git(clone, "rev-parse", "HEAD")
        (clone / "a.txt").write_text("half done\n")
        (clone / "new_test.py").write_text("def test_x(): pass\n")
        (clone / ".env").write_text("SECRET=1\n")

        result = save_clone_work(host, clone, "bug-101")

        assert result.ok, result.error
        [ref] = result.refs
        assert ref.endswith("/wip")
        assert git(host, "rev-parse", f"{ref}^") == head
        assert git(host, "show", f"{ref}:a.txt") == "half done"
        assert git(host, "show", f"{ref}:new_test.py") == "def test_x(): pass"
        files = git(host, "ls-tree", "-r", "--name-only", ref).splitlines()
        assert ".env" not in files
        # The clone's own index and branch are untouched.
        assert git(clone, "rev-parse", "HEAD") == head
        assert "a.txt" in git(clone, "status", "--porcelain")

    def test_a_detached_head_with_unpushed_commits_is_saved(self, tmp_path):
        host, clone = make_clone(tmp_path)
        git(clone, "switch", "-q", "--detach", "upstream/main")
        (clone / "a.txt").write_text("detached work\n")
        git(clone, "commit", "-q", "-am", "detached commit")
        sha = git(clone, "rev-parse", "HEAD")

        result = save_clone_work(host, clone, "bug-101")

        assert result.ok, result.error
        [ref] = result.refs
        assert ref.endswith("/HEAD")
        assert git(host, "rev-parse", ref) == sha

    def test_saving_twice_does_not_duplicate_refs(self, tmp_path):
        host, clone = make_clone(tmp_path)
        commit_fix(clone)
        (clone / "b.txt").write_text("untracked\n")

        first = save_clone_work(host, clone, "bug-101")
        second = save_clone_work(host, clone, "bug-101")

        assert first.ok and len(first.refs) == 2
        assert second.ok and second.refs == []
        assert sorted(saved_refs(host)) == sorted(first.refs)


class TestNothingToSave:
    def test_a_missing_clone_is_ok(self, tmp_path):
        host = make_host_repo(tmp_path / "repos", remote="upstream")

        result = save_clone_work(host, tmp_path / "gone", "bug-101")

        assert result.ok and result.refs == []


class TestFailuresAreReported:
    def test_an_unwritable_host_repo_fails(self, tmp_path):
        _, clone = make_clone(tmp_path)
        commit_fix(clone)
        not_a_repo = tmp_path / "not-a-repo"
        not_a_repo.mkdir()

        result = save_clone_work(not_a_repo, clone, "bug-101")

        assert not result.ok and result.error

    def test_an_exhausted_time_budget_fails(self, tmp_path):
        host, clone = make_clone(tmp_path)
        commit_fix(clone)

        result = save_clone_work(host, clone, "bug-101", timeout=0)

        assert not result.ok and "time" in result.error
        assert saved_refs(host) == []

    def test_a_corrupt_clone_fails(self, tmp_path):
        host, _ = make_clone(tmp_path)
        broken = tmp_path / "broken"
        (broken / ".git").mkdir(parents=True)

        result = save_clone_work(host, broken, "bug-101")

        assert not result.ok and result.error
        assert saved_refs(host) == []
