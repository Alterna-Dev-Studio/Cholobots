# ABOUTME: Checks that each Taiga orchestrator can read and run the shared preflight.
# ABOUTME: Keeps the setup commands out of caller procedures so the policy lives in one place.
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / ".claude/skills"
AGENTS = ROOT / ".claude/agents"
SHARED = SKILLS / "shared/taiga-project.md"
CONDUCTOR = AGENTS / "overseer-conductor.md"
CALLERS = [
    SKILLS / name / "SKILL.md"
    for name in (
        "fully-analyze-bugs", "fully-analyze-stories", "fully-design-stories",
        "fix-bugs", "fully-fix-bugs", "parallel-fix-bugs", "triage-bugs",
        "fully-implement-story", "merge-train", "implement-epic", "overseer",
    )
] + [CONDUCTOR]
CHECK = "Bash(python3 scripts/taiga_project_setup.py --check)"
WILDCARD = "Bash(python3 scripts/taiga_project_setup.py --check*)"
caller = pytest.mark.parametrize("path", CALLERS, ids=lambda path: str(path.relative_to(ROOT)))


def instructions(path: Path) -> tuple[list[str], str]:
    _, header, body = path.read_text().split("---\n", 2)
    key = "tools" if path.parent == AGENTS else "allowed-tools"
    return yaml.safe_load(header).get(key, []), body


def test_preflight_callers():
    granted = set()
    for path in [*SKILLS.glob("*/SKILL.md"), *AGENTS.glob("*.md")]:
        tools, _ = instructions(path)
        if any("taiga_project_setup.py --check" in tool for tool in tools):
            granted.add(path)
    assert granted == set(CALLERS)
    for path in CALLERS:
        tools, _ = instructions(path)
        assert "Read" in tools, path
        wildcard = path in (CONDUCTOR, SKILLS / "fully-implement-story/SKILL.md")
        assert (WILDCARD if wildcard else CHECK) in tools, path


@caller
def test_preflight_target(path):
    _, body = instructions(path)
    links = list(re.finditer(r"\[[^\]\n]+\]\(([^)\n]+)#taiga-project-preflight\)", body))
    assert len(links) == 1
    link = links[0]
    assert re.search(r"\bfollow (?:the )?$", body[:link.start()], re.I)
    assert (path.parent / link[1]).resolve() == SHARED
    assert "### Taiga project preflight" in SHARED.read_text().splitlines()


@caller
def test_no_inline_preflight(path):
    _, body = instructions(path)
    assert not re.search(r"scripts/taiga_project_setup\.py\s+--(?:check|apply)\b", body)
