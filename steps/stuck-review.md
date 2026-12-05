---
escalation: true
accepts:
  build-ledger: required
presents: in:build-ledger
detail: [in:build-ledger, report, outcome]
---

# Stuck-review (you + driver)

The build loop stopped on one step and cannot go on without a ruling. It got here one of three ways: the builder found the plan or spec could not be built as written, the reviewer saw the same rejection come back with nothing new, or the engine's review-rounds cap fired on repeated rejections or repeated audit defects. No PR exists yet unless the audit sent it here. The driver triages first; only a real design or outcome question reaches the human.

1. `lc show STEP`, and read the latest `build-ledger` (the Detail tab shows it as `in:build-ledger`). Find the stuck step: the one the ledger's latest `stuck` line names, or, after a cap, the step with the repeated `rejected` lines or the latest `owed audit` lines. Read every line for that step: each `built` attempt, each rejection and the one question. `lc trace ITEM` shows each attempt's note in order.
2. Triage against the item's spec and plan, read from the specs repo's default branch (the `spec` and `plan` artifacts are their paths there), and the domain docs the plan's Design section names.
   - **Already answered.** When the plan, the spec or the domain docs answer the question, rule: `lc done STEP ruled --note "<the ruling, and the file and section that answer it>"`. The build resumes on the same step with the ruling as its input.
   - **A real design or outcome question.** Put it to the human. Their ruling lands as an amendment through the specify skill: the spec for a question about outcomes, in the skill's phase 1, or the plan for a question about design, in its phase 2. The amended file is agreed again and merged to the specs repo's default branch. Then `lc done STEP amended --note "<what the amendment changed>"`. The build re-checks the plan and resumes from the stuck step on the same branch, keeping every step already passed.
   - **Rework of an earlier, already passed step** is a new plan step added by amendment, never a rewrite of committed history.
   - **Stop the build** with `lc done STEP abandoned`, which ends the item.
3. To leave it for a later look, `lc set STEP --state waiting --needs "<what a human must decide>" --reason "<what happened that led here>"`. The step stays open.

The `--note` on `lc done` and any `--needs` or `--reason` text you park with are read by a human or the next agent. They follow the standard below.

@include plain-language
