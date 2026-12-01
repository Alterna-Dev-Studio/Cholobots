# Early Draft PR

Every pipeline flow that creates a branch opens a **draft** PR right away, pushes every commit as it is made, and marks the PR ready only when the work is verified. This file is the single source for that procedure; skills cite a section by name instead of restating it. Every `gh` call here is `env -u GH_TOKEN gh ... --repo MrsBohemian/Cholobots` (the shell's `GH_TOKEN` cannot see that repo), and branches live on `upstream`.

`prNumber` in the pipeline state files (`/tmp/fix-and-remediate-<ref>.json`, `/tmp/fully-implement-<ref>.json`) means "reviewable PR": `_classify_phase` in `scripts/devcontainer/orchestrate_{bugs,epic}.py` turns a non-terminal phase with a valid `prNumber` into `escalated`. A draft is therefore recorded as `draftPrNumber`, and `prNumber` stays null until section 3.

## 1. Open or resume the draft

Inputs: `<ref>`, the branch prefix (`fix` or `feature`), `<base>`, the final PR `<title>`, and optionally labels.

**Resume first.**

1. `git ls-remote --heads upstream '<prefix>/<ref>-*'`. If a branch exists and the checkout is not on it, fetch and switch to it instead of cutting a new one: `git fetch upstream +<b>:refs/remotes/upstream/<b>`, then `git switch --track -c <b> upstream/<b>`. Worktree callers keep their own worktree rules (never switch a worktree that is on another branch).
   Callers cut their local `fix/<ref>-<slug>` branch from the base *before* this procedure, so the checkout is often already on a new local branch that has no commits beyond `<base>` while the draft's branch exists on `upstream` (a resumed run, possibly under a different slug). Reconcile instead of opening a second branch: when `git rev-list --count upstream/<base>..HEAD` is `0`, `git switch -C <b> upstream/<b>` (after the fetch above) moves to the remote branch and drops the empty local one. When the local branch carries commits (unpushed work), keep them: if the current branch already *is* `<b>` (a retry in the same clone or worktree after the start commit was pushed), reconcile it in place: `git fetch upstream +<b>:refs/remotes/upstream/<b>`, then `git rebase upstream/<b>` (a no-op when it already contains the remote tip; resolve or escalate on a conflict), so only the unpushed commits remain on top. Otherwise (the local branch has another name) `git switch -c <b> upstream/<b>` (or `git switch <b>` followed by the same rebase when a local `<b>` already exists) and `git cherry-pick upstream/<base>..<local>` onto it (resolve or escalate on a conflict). Then push as in section 2. `git switch -c <b>` is never run when `<b>` exists locally. A non-fast-forward push is never the answer; it means this reconcile was skipped.
2. `env -u GH_TOKEN gh pr list --repo MrsBohemian/Cholobots --head <b> --state open --json number,isDraft --jq '.[0] // empty'`. Reuse an open PR (draft or not); never open a second one. Record its number as `draftPrNumber` when it is a draft.

**New branch.**

1. Make one empty start commit: `git commit --allow-empty -m "chore(#<ref>): start <fix|story> branch"` with the trailer from [`commit-attribution.md`](commit-attribution.md). GitHub refuses a PR whose head has no commits ahead of its base, so a draft right after branch creation needs it. `git rebase` keeps initially-empty commits by default and a squash merge drops it.
2. `git push -u upstream <b>`.
3. `env -u GH_TOKEN gh pr create --repo MrsBohemian/Cholobots --draft --base <base> --head <b> --title "<final title>" --body-file <placeholder>`. Always pass `--head` (a `launch.sh` clone may record no tracking ref). The placeholder body is the item link line the final body starts with (`Fixes bug [#<ref>](...)` or `**[#<ref>](...)**`) followed by `Work in progress: opened as a draft when the branch was created. The full description is filled in when the work is verified.` Labels the caller already knows (a bug plan's `**Closes on merge:** eligible` giving `mark-done-on-merge`) are added here with `--label`.
4. Record the PR number in the caller's state as `draftPrNumber`; leave `prNumber` null.

**Failure.** A push or `gh pr create` failure here is fatal at once: escalate (section 4) with the command's stderr, before any fix or implementation work. Flows with the push-access preflight added by bug #309 (`fix-and-remediate-bug` Step 1b, `fully-implement-story` Step 0c: the `gh api ... .permissions.push` check and `git push --dry-run`) run it first, before the worktree and its Supabase stack exist; the draft push here is the real check that follows it, and the preflight stays.

## 2. Push after every commit

Right after each `git commit`, verify `git branch --show-current` is `<b>`, then `git push upstream HEAD` (`git push --force-with-lease upstream <b>` only after a rebase). On failure retry once; if it still fails, escalate (section 4) with the stderr text. Never batch commits for a later push.

## 3. Mark ready

1. Write the final PR body to a file and apply it: `env -u GH_TOKEN gh pr edit <n> --repo MrsBohemian/Cholobots --body-file <file>`, plus `--add-label <name>` for each label the caller's rule decides.
2. `env -u GH_TOKEN gh pr ready <n> --repo MrsBohemian/Cholobots`.
3. Confirm `env -u GH_TOKEN gh pr view <n> --repo MrsBohemian/Cholobots --json isDraft -q .isDraft` prints `false`.
4. Only now set `prNumber` (equal to `draftPrNumber`), run Codex review pass 1 ([`codex-review.md`](codex-review.md)) and start remediation. A draft is never reviewed or remediated.

## 4. Escalate with the draft open

Never close the draft or delete the branch. Post `env -u GH_TOKEN gh pr comment <n> --repo MrsBohemian/Cholobots --body "Escalating to @bigjonroberts: <reason>. Partial work is on this draft."` and mirror the reason on the Taiga item. Leave `prNumber` null so the orchestrators see an unfinished run, not a reviewable PR.

## 5. CI on drafts

`checks` and `integration` run on every push to a draft; the workflows are unchanged. This is accepted: the repo is public, `concurrency: cancel-in-progress` per ref collapses a burst of pushes into one run, early CI is useful signal, and `scripts/remediate_pr.py` counts only failures it observes after `gh pr ready`, so a red TDD commit on the draft never counts toward escalation.

## 6. Non-draft fallback

A skill run on a branch that already has commits and no PR (a manual run, a branch older than this change) creates the PR non-draft at the end exactly as before, then follows the post-ready actions of section 3 (Codex review, remediation).
