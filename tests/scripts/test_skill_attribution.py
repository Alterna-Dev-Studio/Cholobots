# ABOUTME: Pytest test that keeps provider attribution strings out of every skill and agent file.
# ABOUTME: Only skills/shared/commit-attribution.md may name a provider's trailer address or PR line.
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CLAUDE_DIR = REPO_ROOT / ".claude"
ALLOWED = CLAUDE_DIR / "skills" / "shared" / "commit-attribution.md"
FORBIDDEN = ("noreply@anthropic.com", "noreply@openai.com", "Generated with [")


def instruction_files() -> list[Path]:
    worktrees = CLAUDE_DIR / "worktrees"
    return sorted(
        path
        for path in CLAUDE_DIR.rglob("*.md")
        if worktrees not in path.parents and path != ALLOWED
    )


def test_attribution_include_defines_both_providers_and_placeholders():
    text = ALLOWED.read_text(encoding="utf-8")
    for needle in (*FORBIDDEN, "<your attribution trailer>", "<your PR attribution line>"):
        assert needle in text


def test_no_skill_hardcodes_a_provider_attribution():
    offenders = [
        f"{path.relative_to(REPO_ROOT)}: {needle}"
        for path in instruction_files()
        for needle in FORBIDDEN
        if needle in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
