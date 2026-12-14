---
sends-back: changes
accepts:
  audit: required
  build-ledger: required
  builder-choices: optional
  spec: required
  plan: required
  deferred-findings: optional
produces:
  pr: required
presents: pr
# prettier-ignore
detail: [pr, report, in:audit, in:builder-choices, in:build-ledger, in:deferred-findings]
---

# Finish-review (you + driver)

The build is complete: every pass of every plan step passed review, full CI ran green on the one PR, and a fresh audit read the whole change. The human spot-checks it from a digest the driver writes, rather than reading the whole diff, and answers yes or no. The driver runs this skill either way, to set it up and record the outcome.

1. `lc show STEP`. The PR is on the phase run: take the `.runs` entry whose `pass` matches the step's `.pass` and whose `phase` is `code`, and open its `pr` on GitHub. Confirm CI is green on its head and every review comment is resolved.
2. Write the digest for the human, from the spec and plan (their paths in the specs repo are the `spec` and `plan` artifacts; read them from its default branch), the PR's diff and the Detail tab:
   - which requirement each part of the change delivers, with the tests that prove it;
   - the audit's result and each judgement call it lists, from `in:audit`;
   - the choices the builder made that the plan did not settle, from `in:builder-choices`;
   - two or three areas of the diff to read for correctness, chosen for risk, with a line saying why each.
3. **If the Detail tab shows `in:deferred-findings`, file each finding as a standalone item before anything merges, and name them in the digest.** The text is blocks headed `[<stage>]`, one dash-led entry per defect an agent found and chose not to fix; workers cannot file items, so this is the only place they surface. File each entry that is not already filed, quoting the entry in the new item's description. If an entry should not be filed, say which and why in the digest.
4. The human answers.
   - **Yes.** The yes is the permission and the confirm to merge. The driver re-checks the PR's comments and CI on the current head, then merges. A merge by the human on GitHub closes this gate the same way. The pool's PR monitor closes the step once GitHub shows the merge; run `lc done STEP merged` yourself only if it has not caught up.
   - **No.** Post the human's request on the PR as a top-level comment with `/lc` at the start of a line, saying exactly what to change and why. The pool's PR monitor spawns the feedback stage, which routes the request back into the build as a fix step, reviewed like any other. Do not run `lc done STEP changes` while there is a PR to comment on; fall back to `lc done STEP changes --note "..."` only when there is no PR thread to post to.

The `--note` you leave when routing changes back, and any `--needs` or `--reason` text you park with, are read by a human or the next agent. They follow the standard below.

@include plain-language
