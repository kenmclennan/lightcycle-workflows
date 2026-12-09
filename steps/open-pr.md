---
script: scripts/open-pr.py
accepts:
  branch: optional
  feedback-decision: optional
  feedback-completed: optional
  review-status: optional
  review-status-rendered: optional
produces:
  pr: required
  branch: required
  feedback-completed: optional
  review-status-rendered: optional
detail: [outcome, report, out:pr, out:branch]
---

# Open-PR

An engine-owned script stage: no agent claims it. `scripts/open-pr.py` runs in the phase's worktree, reads the step with `lc show`, and prints one outcome. A push or `gh` failure exits non-zero, which the engine parks. Delivery is at-least-once, so every step below is safe to repeat. The numbering is cited by other steps; step 6 stays the PR-open and body step.

1. Read the step: its `phase` decides the body form (see step 6), and `inputs.previous.report` is the closing note QUOTE, used only on a phase other than `code` or `change`. The branch is the worktree's current branch, and OWNER and REPO come from the `origin` remote. The workspace decides which repo the PR opens in, not the item's `repo`.
2. `git fetch origin`, then sync to the remote head: no remote branch, equal heads, or local commits the remote lacks do nothing; otherwise a clean tree is reset to `origin/BRANCH` and the note names LOCAL and REMOTE, and a dirty tree fails naming both SHAs and the dirty paths.
3. Look up an open PR for the branch. If one exists, `git push --force-with-lease`, then resync each managed block, every one with its own marker pair and rewritten on every push: the text between `<!-- lc:body -->` and `<!-- /lc:body -->` comes from the commit message (and QUOTE on a phase other than `code` or `change`), and the `<!-- lc:status -->` block is merged from the `review-status` records, read from the entries of `inputs.item` with that name (newest per label) - a line the operator ticked, edited or left is kept as is, a key the operator deleted (it has a `review-status-rendered` record) is never added back, a new key is appended, and the block is created after the body block when absent; then `lc attach ITEM review-status-rendered --label KEY rendered` for each key now in the block without one, a failure going in the note. Add the `<!-- lc:item=ITEM -->` marker if absent, leave everything outside all managed pairs and a body without body markers alone (it gains no status block), skip a block whose markers are unpaired and name it in the note, resync the title to the commit subject, and continue at step 7. If none exists but the phase run already records a `pr`, fail naming the divergence. Otherwise continue.
4. Resolve BASE_REF: `git remote set-head origin --auto`, then `git symbolic-ref --short refs/remotes/origin/HEAD`, which prints `origin/<the repo's default branch>`; a failure to resolve it fails the stage naming git's output and never falls back to a literal branch name. Then `git rebase BASE_REF`. On conflict, abort the rebase and print `conflicted` when the stage declares that outcome, otherwise fail naming the conflicting paths.
5. `git push --force-with-lease`. A failure exits non-zero with git's message.
6. Find or open the PR, never a duplicate: look up again, and only if none exists create one against the repo's default branch (BASE_REF without its `origin/` prefix) titled with the commit subject exactly. The body is the item marker on its own first line, then the commit message, all between the sync markers. On a `code` or `change` phase the commit message is all the body carries: no closing note, a commit-body line `Also found, out of scope:` shows as `Follow-ups noticed:` (the commit itself keeps its label), a `Tested:` or `Not tested here:` block is dropped, and a `Check by hand:` line passes through. When `review-status` records exist, the status block follows the body block in the created body. Any other phase keeps the commit message followed, when there is a QUOTE, by a `## Closing note from <stage>` heading and QUOTE exactly as written. If the create call errors, look up again before failing. Then `lc attach ITEM pr URL`; re-attaching the same url on a rework pass is idempotent.
7. Close the loop on queued rework from the item's records, read from the entries of `inputs.item` named `feedback-decision` and `feedback-completed` (each has a `label` and a `value`; the newest per label counts). A `feedback-decision` whose JSON `decision` is `rework`, with no `feedback-completed` under its label and a `sha` different from the current HEAD, is complete. For an `inline` key whose thread root was written by the authenticated GitHub login, post one reply in the thread, then resolve the thread; for an `inline` key with any other, unreadable or unfound root or login, post one top-level comment linking the request and resolve nothing. A `review` or `mention` key posts no comment. A reply is `🤖 <!-- lc -->` then `Done in <7-char sha>: <commit subject>.`, and is skipped when the authenticated login already posted `Done in <sha>` there. React `+1` on the request, then last `lc attach ITEM feedback-completed --label KEY HEAD_SHA`. A failed reaction or resolve goes in the note and never fails the stage.
8. Print `{"outcome": "done", "note": ...}`.
