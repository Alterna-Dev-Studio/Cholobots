# Running the Cholobots skills in Codex

`.claude/` is the only source. Codex reads the skills through the relative symlink `.agents/skills -> ../.claude/skills`, and `AGENTS.md` is a symlink to `CLAUDE.md`. Nothing is copied or generated. This guide maps the Claude-only mechanics the skills use to Codex; it never restates a skill's procedure.

## Invoking

Type `$<skill> <args>` or pick one with `/skills`. The four human-only skills (`triage-bugs`, `reset-epic-stories`, `parallel-fix-bugs`, `fully-fix-bugs`) are explicit-only in both clients: they never run implicitly, and no skill invokes one from inside another.

## Arguments

Codex does not substitute `$ARGUMENTS`. Wherever a skill says `$ARGUMENTS`, use the text after `$<skill>` in the invoking message, verbatim. Wherever it says `$1`, `$2` or names positional arguments, split that text shell-style: quotes keep spaces together and flags stay separate tokens.

## Tool equivalents

| Skill text | In Codex |
|---|---|
| `Read`, `Edit`, `Write`, `Grep`, `Glob`, `Bash(...)` | the shell and `apply_patch` |
| `Agent`, `subagent_type` | the sub-agent tool, with a prompt that names the role file |
| `run_in_background: false` | wait for the worker before continuing |
| `SendMessage` | send to the spawned agent |
| `Monitor`, `ScheduleWakeup` | a foreground polling loop with a timeout |
| `AskUserQuestion` | ask in a plain message and end the turn (see Gates) |
| `mcp__taiga-py__*`, `mcp__chrome-devtools__*` | the same tool names, from the repo's `.codex/config.toml` (see Taiga access below) |

The `model:` pins in role and skill frontmatter do not apply in Codex.

## Taiga access

Codex gets the workflow-mode `taiga-py` server and `chrome-devtools` from the tracked `.codex/config.toml`, which starts each through a launcher in `scripts/mcp/` (`taiga-workflow.sh`, `chrome-devtools.sh`). The launchers read `TAIGA_API_URL`, `TAIGA_USERNAME` and `TAIGA_PASSWORD` from the environment only (the checkout's direnv `.envrc` on the host, `containerEnv` in the devcontainer), refuse to start when one is missing, and print variable names, never values. The tool names are the ones the skills already use (`get_story`, `update_story`, `set_task_status`, ...), so the workflows that make Taiga status, tag and assignee changes (`implement-story`, `fully-implement-story`, `overseer` and the rest) run in Codex like in Claude Code. The project entries override the same-named entries in `~/.codex/config.toml`, which is never edited. The project layer loads only in a trusted checkout, so a Codex run in a container passes a per-run override, `-c 'projects={"<workspace>"={trust_level="trusted"}}'`, which `scripts/devcontainer/exec-skill.sh` does; that inline-table form is the one Codex 0.180.0 honours, and the dotted form does not load the project layer. `codex mcp get` reads only the global config, so check the project servers with a `codex exec` session that lists the `taiga-py` tools. The README's troubleshooting table covers a server that fails to start or shows the wrong tool names.

The REST scripts in `skills/shared/taiga-project.md` ("Access route 2") remain a fallback when the MCP server is unavailable, but they cover only reads, comments, epic and wiki body edits and the post-merge sync; none of them can make the status, tag or assignee transitions the skills require.

## Delegating to a role

Spawn each worker with a prompt that says: read `.claude/agents/<role>.md` and follow it as your role, then follow `.claude/skills/<skill>/SKILL.md` with arguments `'<args>'`, and work only in `<path>`. Wait for the worker, then verify its evidence yourself (`git rev-parse`, a re-fetch of the Taiga item) before continuing, as `skills/shared/synchronous-worker-contract.md` requires.

## Restrictions are instructions

Codex sub-agents inherit the parent's sandbox and approval policy, so a role's `tools:` list and a skill's `allowed-tools` hold only because the text says so. Repeat the role file's tool restrictions in the spawn prompt (for example `overseer-conductor` and `escalation-orchestrator` never edit the repo).

## Gates

Without `AskUserQuestion`, interactive Codex behaves like `overseer-conductor`: persist `awaiting-gate-a` or `awaiting-gate-b`, ask, and end the turn. Approve with a plain reply in that same session after the gate is shown. Running `$overseer <ref>` again, for example in a new session, only offers to resume and then re-presents the saved gate; it approves nothing. An unattended run (`codex exec`, or any spawned worker) never answers its own gate: it records the gate and stops with a report. Approvals count only when Jon types them in the overseer's own session (`skills/overseer/run-discipline.md`).

Commit trailers and PR lines depend on the client: see `skills/shared/commit-attribution.md`.
