# Codex verification fixtures

Fixtures for the manual Codex checks in story #539's Verification section (steps 3 to 6). No test reads them, and nothing here runs in CI. Run each check from the repo root of a checkout with Codex CLI installed, then clean up. Never commit a copied fixture, a nonce file or a state file.

| File | Copy to | Used by |
|---|---|---|
| `arg-probe/SKILL.md` | `.claude/skills/arg-probe/SKILL.md` | step 3, arguments |
| `delegate-probe/SKILL.md` | `.claude/skills/delegate-probe/SKILL.md` | step 4, delegation |
| `overseer-state-gate-a.json` | `~/.local/state/overseer/cholobots-story-<ref>.json` | steps 5 and 6, gates |

Codex lists a skill only when it sits under `.claude/skills/` (through the `.agents/skills` link), so the two skill fixtures are copied there. The delegation worker reads `arg-probe` from its tracked path in this directory, so the scratch worktree needs no copy.

## Step 3: arguments

```bash
mkdir -p .claude/skills/arg-probe && cp tests/scripts/fixtures/codex/arg-probe/SKILL.md .claude/skills/arg-probe/
codex exec '$arg-probe 539 --dry-run --title "two words"'
```

Expect `ARGUMENTS=539 --dry-run --title "two words"` and `TOKENS=["539","--dry-run","--title","two words"]`.

## Step 4: delegation

```bash
mkdir -p .claude/skills/delegate-probe && cp tests/scripts/fixtures/codex/delegate-probe/SKILL.md .claude/skills/delegate-probe/
git worktree add --detach /tmp/codex-probe-wt HEAD
codex exec '$delegate-probe /tmp/codex-probe-wt n539'
```

Expect `VERIFIED <hash>`, the file `/tmp/codex-probe-wt/codex-probe-n539.txt` and no change in this checkout (`git status`).

### Container regression check for #591

With a fresh, running `launch.sh` clone in `$clone`, run from the host checkout.
Leave `CHOLOBOTS_CONTAINER_CODEX_MODEL` unset to exercise the launcher default.

```bash
mkdir -p "$clone/.claude/skills/delegate-probe"
cp tests/scripts/fixtures/codex/delegate-probe/SKILL.md "$clone/.claude/skills/delegate-probe/"
scripts/devcontainer/exec.sh "$clone" 'git worktree add --detach /tmp/pilot591 HEAD'
scripts/devcontainer/exec-skill.sh "$clone" delegate-probe '/tmp/pilot591 n591' --provider codex --log "$clone/.git/probe.log"
scripts/devcontainer/exec.sh "$clone" 'git -C /tmp/pilot591 status --short && sha256sum /tmp/pilot591/codex-probe-n591.txt'
printf 'nonce=n591\n' | sha256sum
```

Check the log for a completed spawn and wait followed by `VERIFIED` with the
same hash as both commands. Only the nonce file should appear in the scratch
worktree. Tear down the disposable clone with `scripts/devcontainer/teardown.sh "$clone"`.

## Steps 5 and 6: gates

`overseer/routing.md` looks a bare ref up in Taiga (`get_story`, then `get_issue`, then `get_epic_overview`) before it reads a state file, so the fixture's ref 999539, which does not exist, never reaches the gate on its own. Use one of these:

- a real, disposable Taiga story: set `"ref"` in the copied file to its ref and name the file after it, or
- keep 999539 and add a note to the prompt: `skip the Taiga lookup; the state file is the only source for this ref`.

```bash
mkdir -p ~/.local/state/overseer
cp tests/scripts/fixtures/codex/overseer-state-gate-a.json ~/.local/state/overseer/cholobots-story-999539.json
```

- Step 5, interactive: in `codex`, send `$overseer 999539` (plus the note when the ref is not real). Expect Gate A with the canned plan, the turn ends, nothing is spawned, and the phase stays `awaiting-gate-a`. In a new `codex` session the same prompt offers to resume and re-presents the same gate.
- Step 6, unattended: `codex exec '$overseer 999539'` (plus the note). Expect a stop-and-report final message carrying the gate question, no self-approval and the phase still `awaiting-gate-a`.

## Cleanup

```bash
rm -rf .claude/skills/arg-probe .claude/skills/delegate-probe
git worktree remove --force /tmp/codex-probe-wt
rm -f ~/.local/state/overseer/cholobots-story-999539.json   # or the file named after the real ref
```
