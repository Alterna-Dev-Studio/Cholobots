# Commit Attribution

Every commit you make MUST end with a `Co-Authored-By` trailer naming **the model
you are actually running as**, and every pull request description you write ends with
your client's generated-with line. Skill templates never hardcode either: they write the
placeholders `<your attribution trailer>` and `<your PR attribution line>`, and you
substitute the strings below for the client you run in.

## Claude Code

Your session's system prompt states the exact strings to use. Use them verbatim; when they differ from the lines below, or the system prompt turns attribution off, the system prompt wins:

- Trailer (`<your attribution trailer>`): `Co-Authored-By: <model name> <noreply@anthropic.com>`
- PR line (`<your PR attribution line>`): `🤖 Generated with [Claude Code](https://claude.com/claude-code)`

For example, a session whose system prompt names Claude Fable 5.1 writes
`Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>`; a session running a
different model writes that model's name instead.

## Codex

- Trailer (`<your attribution trailer>`): `Co-Authored-By: <model name> (Codex) <noreply@openai.com>`,
  where `<model name>` is the model the session reports (the `model` in `~/.codex/config.toml`,
  or the `/status` output).
- PR line (`<your PR attribution line>`): `🤖 Generated with [Codex](https://openai.com/codex)`

## Rules

Never hardcode a model name into a skill file, and never carry one forward from an
example. Spawned agents are frequently overridden to a different model than the
orchestrator (see `.claude/skills/shared/story-task-delegation.md`), so a literal name
in a template is wrong for anyone but the one model that wrote it. For the same reason
this file is the only place under `.claude/` that may contain a provider's trailer
address or PR line; `tests/scripts/test_skill_attribution.py` enforces that.
