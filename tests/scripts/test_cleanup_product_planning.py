"""Only the current planning run's private files are disposable."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.cleanup_product_planning import main


@pytest.fixture
def run_dir():
    path = Path(
        subprocess.check_output(
            ["mktemp", "-d", "/tmp/product-planning.XXXXXXXXXX"], text=True
        ).strip()
    )
    try:
        yield path
    finally:
        if path.is_symlink():
            path.unlink()
        elif path.exists():
            shutil.rmtree(path)


@pytest.mark.parametrize(
    "files", [(), ("source.md",), ("source.md", "latest.md", "home.md", "message.txt")]
)
def test_removes_empty_partial_and_complete_run(run_dir, files):
    for name in files:
        (run_dir / name).touch()
    assert main([str(run_dir)]) == 0
    assert not run_dir.exists()


def test_rejects_extra_arguments_and_traversal(run_dir):
    assert main([str(run_dir), "extra"]) == 1
    assert main([f"{run_dir}/../{run_dir.name}"]) == 1
    assert run_dir.exists()


def test_rejects_symlink_to_another_directory(run_dir, tmp_path):
    source = tmp_path / "source.md"
    source.touch()
    run_dir.rmdir()
    run_dir.symlink_to(tmp_path, target_is_directory=True)
    assert main([str(run_dir)]) == 1
    assert source.exists()


def test_requires_private_directory_owned_by_caller(run_dir, monkeypatch):
    source = run_dir / "source.md"
    source.touch()
    run_dir.chmod(0o755)
    assert main([str(run_dir)]) == 1
    run_dir.chmod(0o700)
    other_uid = os.getuid() + 1
    monkeypatch.setattr(os, "getuid", lambda: other_uid)
    assert main([str(run_dir)]) == 1
    assert source.exists()


def test_never_follows_file_links_or_removes_unexpected_files(run_dir, tmp_path):
    target = tmp_path / "keep"
    target.touch()
    (run_dir / "source.md").symlink_to(target)
    unexpected = run_dir / "other.md"
    unexpected.touch()
    assert main([str(run_dir)]) == 1
    assert target.exists()
    assert unexpected.exists()
    assert not (run_dir / "source.md").is_symlink()
