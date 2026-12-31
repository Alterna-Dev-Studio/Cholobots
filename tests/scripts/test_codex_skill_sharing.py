# ABOUTME: Pytest tests that pin how Codex discovers the Claude skills through one relative symlink.
# ABOUTME: Also checks that the human-only skills are explicit-only in both Claude and Codex.
import os
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

EXPLICIT_ONLY_SKILLS = {
    "product-planning",
    "triage-bugs",
    "reset-epic-stories",
    "parallel-fix-bugs",
    "fully-fix-bugs",
}

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
DISABLE_MODEL_INVOCATION = re.compile(r"^disable-model-invocation:\s*true\b", re.MULTILINE)
NAME_LINE = re.compile(r"^name:\s*(\S+)\s*$", re.MULTILINE)
IMPLICIT_FALSE = re.compile(r"^policy:\s*\n\s+allow_implicit_invocation:\s*false\s*$", re.MULTILINE)


def discover_skills(root: Path) -> set[str]:
    """Names of the skill directories Codex finds through root/.agents/skills."""
    return {path.parent.name for path in (root / ".agents" / "skills").glob("*/SKILL.md")}


def frontmatter(skill_md: Path) -> str:
    match = FRONTMATTER.match(skill_md.read_text(encoding="utf-8"))
    assert match, f"{skill_md} has no frontmatter"
    return match.group(1)


def claude_explicit_only(root: Path) -> set[str]:
    skills = root / ".claude" / "skills"
    return {
        skill_md.parent.name
        for skill_md in skills.glob("*/SKILL.md")
        if DISABLE_MODEL_INVOCATION.search(frontmatter(skill_md))
    }


def codex_explicit_only(root: Path) -> set[str]:
    skills = root / ".claude" / "skills"
    return {
        policy.parent.parent.name
        for policy in skills.glob("*/agents/openai.yaml")
        if IMPLICIT_FALSE.search(policy.read_text(encoding="utf-8"))
    }


class TestSymlink:
    def test_agents_skills_is_relative_symlink_to_claude_skills(self):
        link = REPO_ROOT / ".agents" / "skills"

        assert link.is_symlink()
        assert os.readlink(link) == "../.claude/skills"
        assert link.resolve() == (REPO_ROOT / ".claude" / "skills").resolve()


class TestDiscovery:
    def test_every_source_skill_is_reachable_through_the_link(self):
        source = {p.parent.name for p in (REPO_ROOT / ".claude" / "skills").glob("*/SKILL.md")}

        assert discover_skills(REPO_ROOT) == source
        assert EXPLICIT_ONLY_SKILLS < source

    def test_each_skill_name_matches_its_directory(self):
        for skill_md in (REPO_ROOT / ".agents" / "skills").glob("*/SKILL.md"):
            match = NAME_LINE.search(frontmatter(skill_md))
            assert match, f"{skill_md} has no name"
            assert match.group(1) == skill_md.parent.name

    def test_new_source_skill_needs_no_second_registration(self, tmp_path):
        (tmp_path / ".claude" / "skills" / "existing").mkdir(parents=True)
        (tmp_path / ".claude" / "skills" / "existing" / "SKILL.md").write_text("---\nname: existing\n---\n")
        (tmp_path / ".agents").mkdir()
        (tmp_path / ".agents" / "skills").symlink_to(os.readlink(REPO_ROOT / ".agents" / "skills"))
        assert discover_skills(tmp_path) == {"existing"}

        (tmp_path / ".claude" / "skills" / "new-probe").mkdir()
        (tmp_path / ".claude" / "skills" / "new-probe" / "SKILL.md").write_text("---\nname: new-probe\n---\n")

        assert discover_skills(tmp_path) == {"existing", "new-probe"}


class TestExplicitInvocationPolicy:
    def test_explicit_only_skills_match_in_both_clients(self):
        assert claude_explicit_only(REPO_ROOT) == EXPLICIT_ONLY_SKILLS
        assert codex_explicit_only(REPO_ROOT) == EXPLICIT_ONLY_SKILLS

    def test_no_other_skill_ships_an_openai_yaml(self):
        shipped = {p.parent.parent.name for p in (REPO_ROOT / ".claude" / "skills").glob("*/agents/openai.yaml")}

        assert shipped == EXPLICIT_ONLY_SKILLS

    def test_policy_check_rejects_a_policy_that_allows_implicit_invocation(self):
        assert IMPLICIT_FALSE.search("policy:\n  allow_implicit_invocation: false\n")
        assert not IMPLICIT_FALSE.search("policy:\n  allow_implicit_invocation: true\n")
