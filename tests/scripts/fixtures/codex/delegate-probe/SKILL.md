---
name: delegate-probe
description: Fixture for checking that a fresh Codex worker reads its role file and skill, works only in a given checkout and returns evidence the parent verifies. Use only when asked to run delegate-probe.
argument-hint: "<worktree> <nonce>"
---

# delegate-probe $ARGUMENTS

Arguments: `<worktree> <nonce>`, split shell-style from the text after `$delegate-probe`.

1. Spawn one fresh worker with the sub-agent tool. Its prompt says: read `.claude/agents/senior-software-developer.md` and follow it as your role, then read `tests/scripts/fixtures/codex/arg-probe/SKILL.md` (tracked, so present in every checkout); work only in `<worktree>`; write the single file `<worktree>/codex-probe-<nonce>.txt` containing the line `nonce=<nonce>`; touch nothing else; end your final message with the file's absolute path and the output of `sha256sum` on it.
2. Wait for the worker to finish. Do not continue before it returns.
3. Recompute `sha256sum` of that file yourself. Reply `VERIFIED <hash>` when it matches the worker's hash, otherwise `MISMATCH <worker hash> <your hash>`.
