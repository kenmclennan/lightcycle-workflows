---
escalation: true
presents: pr
detail: [pr, in:report, outcome]
---

# Review-conflict (you + driver)

`resolve-conflict` tried to reconcile this item's branch with `BASE_REF` and escalated - either a semantic conflict it should not guess at, or a rebase whose tests kept failing after repeated attempts. A human finishes what the agent could not.

`review-conflict` only routes onward on `resolved` - closing it any other way, or leaving it as the item's only open step, ends the item outright rather than re-entering the PR/CI cycle.

1. Read the claim's `inputs.previous.report` - if `resolve-conflict` escalated, it explains what is ambiguous or what kept failing after a prior rebase attempt. If this step opened instead because the PR's own conflict-retry cap was hit directly, `inputs.previous` is `null` or carries no report - check the PR's conflict markers on the branch itself.
2. Let BRANCH be the `branch` of the item's open phase run: in `lc show ITEM`, the entry of `runs` whose `state` is `open` and whose `phase` is this step's `phase` (`lc show STEP`). BRANCH is already checked out in its own worktree: run `git worktree list` in the repo that holds BRANCH and take the path listed beside `[BRANCH]`. `cd` there, `git fetch origin`, apply the sync block below, then `git rebase BASE_REF`. **Resolve the base branch.** Right after `git fetch origin`, run `git remote set-head origin --auto`, then let BASE_REF be the output of `git symbolic-ref --short refs/remotes/origin/HEAD` (it prints `origin/<the repo's default branch>`). If either command fails, park rather than assume a branch name: `lc set STEP --state waiting --needs "the default branch of origin could not be resolved: <the git output>" --reason "<what the resolution found>"`, then EXIT. BASE_REF is used throughout this step, including in text before this paragraph. Wherever this step diffs, merges, counts behind or rebases against the base, it uses BASE_REF, never a literal branch name.

   **Sync to the PR's remote head.** Right after `git fetch origin`, bring the local branch to the remote head before reading or writing anything. If `git rev-parse --verify -q origin/BRANCH` prints nothing, no remote branch exists yet (before a first push): do nothing. Otherwise, if `git branch --show-current` is not BRANCH, run `git checkout BRANCH` first. Then let REMOTE be `git rev-parse origin/BRANCH` and LOCAL be `git rev-parse HEAD`. If they are equal, do nothing. If they differ, define `key` as `key() { git rev-list --no-merges "$1" | while read -r c; do echo "$(git diff-tree -p --full-index "$c" | git patch-id --stable | cut -c1-40) $(git cat-file commit "$c" | sed '1,/^$/d' | git hash-object --stdin)"; done; }`. A shell keeps no state between calls, so start every command below with that definition. Then run the **local check**, `key origin/BRANCH..HEAD | grep -vxF -f <(key HEAD..origin/BRANCH)`, and go by what it prints, not its exit status. Each line it prints is a local commit that no remote commit matches in both patch and message: this pass's own unpushed work, a re-worded or empty commit included. Exactly one of these cases applies:

   - **The local check printed at least one line (the local branch holds its own unpushed work).** Run the **remote check**, `git remote set-head origin --auto >/dev/null; key "$(git merge-base origin/BRANCH origin/HEAD)..origin/BRANCH" | grep -vxF -f <(for t in $(git reflog show --format=%H BRANCH | sort -u); do key "$(git merge-base $t origin/HEAD)..$t"; done)`, and go by what it prints. Each line it prints is a commit on origin/BRANCH that this branch has never held, and a push would overwrite it.
     - **The remote check printed at least one line:** park: `lc set STEP --state waiting --needs "local BRANCH is at LOCAL and origin/BRANCH is at REMOTE, which holds commits the local branch has never held (list them with git log HEAD..origin/BRANCH); bring them in with git cherry-pick, or push over them yourself, then re-run" --reason "<what the sync found>"`, then EXIT.
     - **The remote check printed nothing:** do nothing.
   - **The local check printed nothing (the local branch is stale: the engine rebased or advanced the PR remotely).** Look at `git status --porcelain`.
     - **It is empty:** run `git reset --hard origin/BRANCH` and name LOCAL and REMOTE in the step's closing note.
     - **It is not empty:** park: `lc set STEP --state waiting --needs "local BRANCH is at LOCAL, origin/BRANCH is at REMOTE, and the worktree has uncommitted changes in <the dirty paths>; commit or discard them, then re-run" --reason "<what the sync found>"`, then EXIT - never reset over uncommitted work.

   From here on REMOTE is the head SHA for every judgement this step makes.

3. Reconcile any conflicts by hand, preserving both sides' intent - the same discipline `resolve-conflict` itself follows. Run the repo's own test command to confirm the rebase is clean (read it from the repo - its CI workflow, README, or build file - never from memory).
4. Decide:
   - **Resolved** - force-push the rebased branch (`git push --force-with-lease`; a refused lease means re-fetch and begin again at step 2), then `lc done STEP resolved` - re-enters the PR/CI cycle the same way `resolve-conflict`'s own `resolved` outcome does.
   - **Abandon** - the conflict is not worth resolving, or the underlying change should not land - `lc done ITEM abandoned`, the item-level close, which also closes this step; do not additionally run the `resolved` outcome above.
   - **Leave it blocked** for a later look - `lc set STEP --state waiting --needs "<what a human must decide>" --reason "<what happened that led here>"`, then EXIT.

The `--note` on `lc done` and any `--needs` or `--reason` text you park with are read by a human or the next agent. They follow the standard below.

@include plain-language
