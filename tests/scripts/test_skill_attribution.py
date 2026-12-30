# ABOUTME: Pytest test that keeps provider attribution strings out of every skill and agent file.
# ABOUTME: Only skills/shared/commit-attribution.md may name them, and every placeholder must point there.
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CLAUDE_DIR = REPO_ROOT / ".claude"
ALLOWED = CLAUDE_DIR / "skills" / "shared" / "commit-attribution.md"
FORBIDDEN = ("noreply@anthropic.com", "noreply@openai.com", "Generated with [")
PLACEHOLDERS = ("<your attribution trailer>", "<your PR attribution line>")
# A placeholder's substitution instruction must sit close enough to be read with it.
NEAR_LINES = 20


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


def test_every_placeholder_points_at_the_attribution_include():
    offenders = []
    for path in instruction_files():
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if not any(placeholder in line for placeholder in PLACEHOLDERS):
                continue
            window = lines[max(0, index - NEAR_LINES) : index + NEAR_LINES + 1]
            if not any("commit-attribution.md" in near for near in window):
                offenders.append(f"{path.relative_to(REPO_ROOT)}:{index + 1}")
    assert offenders == []
