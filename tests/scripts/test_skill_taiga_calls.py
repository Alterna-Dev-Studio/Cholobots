# ABOUTME: Pytest tests that pin the Taiga MCP calls written into the agent skill text.
# ABOUTME: Guards against calls the pinned pytaiga-mcp is known to get wrong (bug #230).
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# create_epic(..., story_refs=[...]) posts the ids to related_userstories/bulk_create, which
# creates one new story titled with them and links nothing (bug #230).
CREATE_EPIC_WITH_STORY_REFS = re.compile(r"create_epic\([^)]*story_refs")


def agent_instruction_files(root: Path = REPO_ROOT) -> list[Path]:
    # .claude/worktrees/ holds git-ignored checkouts of other branches; their stale
    # copies of the skills are not this tree's instructions.
    worktrees = root / ".claude" / "worktrees"
    files = sorted(p for p in (root / ".claude").rglob("*.md") if worktrees not in p.parents)
    files += sorted((root / "docs").rglob("*.md"))
    files.append(root / "CLAUDE.md")
    return files


def create_epic_story_refs_calls(text: str) -> list[str]:
    return [m.group(0) for m in CREATE_EPIC_WITH_STORY_REFS.finditer(text)]


def test_instruction_files_skip_local_worktrees(tmp_path):
    skill = tmp_path / ".claude" / "skills" / "a" / "SKILL.md"
    stale = tmp_path / ".claude" / "worktrees" / "old" / ".claude" / "skills" / "a" / "SKILL.md"
    for path in (skill, stale):
        path.parent.mkdir(parents=True)
        path.write_text("x", encoding="utf-8")

    files = agent_instruction_files(tmp_path)

    assert skill in files
    assert stale not in files


class TestCreateEpicStoryRefs:
    def test_pattern_matches_the_call_bug_230_found(self):
        text = "suggest `create_epic(project=39, subject=..., description=..., story_refs=[<ref>])`."

        assert create_epic_story_refs_calls(text)

    def test_pattern_allows_create_epic_without_story_refs(self):
        text = (
            "`create_epic(project=39, subject=, description=)`, then link each story with "
            "`update_story(epic=)`. Never pass `story_refs`."
        )

        assert create_epic_story_refs_calls(text) == []

    def test_no_instruction_file_passes_story_refs_to_create_epic(self):
        offenders = {
            str(path.relative_to(REPO_ROOT)): calls
            for path in agent_instruction_files()
            if (calls := create_epic_story_refs_calls(path.read_text(encoding="utf-8")))
        }

        assert offenders == {}
