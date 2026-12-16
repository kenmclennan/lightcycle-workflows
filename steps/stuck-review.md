---
escalation: true
accepts:
  build-ledger: required
presents: in:build-ledger
detail: [in:build-ledger, report, outcome]
---

# Stuck-review (you + driver)

The build loop stopped on one pass or fix step and cannot go on without a ruling. It got here one of three ways: the builder found the plan or spec could not be built as written, the reviewer saw the same rejection come back with nothing new, or the engine's review-rounds cap fired on repeated rejections or repeated audit defects. A PR may already be open, because a build or review step also reaches here while reworking CI, comment or spot-check findings; check the item's run for one (`pr` in the `runs` of `lc show ITEM`). The driver triages first; only a real design or outcome question reaches the human.

1. `lc show STEP`, and read the latest `build-ledger` (the Detail tab shows it as `in:build-ledger`). Find what is stuck, by its ledger id: a pass (`S1`, the plan step's number) or a fix step (`F2`). It is the one the ledger's latest `stuck` line names, or, after a cap, the one with the repeated `rejected` lines or the latest `owed audit` lines. Read every line for that id: each `built` attempt, each rejection and the one question. `lc trace ITEM` shows each attempt's note in order.
2. Triage against the item's spec and plan, read from the specs repo's default branch (the `spec` and `plan` artifacts are their paths there), and the domain docs the plan's Architecture names.
   - **Already answered.** When the plan, the spec or the domain docs answer the question, rule: `lc done STEP ruled --note "<the ruling, and the file and section that answer it>"`. The build resumes on the same pass or fix step with the ruling as its input.
   - **A real design or outcome question.** Put it to the human. Their ruling lands as an amendment through the specify skill: the spec for a question about outcomes, in the skill's phase 1, or the plan for a question about design, in its phase 2. The amended file is agreed again and merged to the specs repo's default branch. Then `lc done STEP amended --note "<what the amendment changed>"`. The build re-checks the plan and resumes from there on the same branch, keeping every pass already passed. An amendment never renumbers a plan step whose pass has passed, because the ledger names a pass by its step's number alone.
   - **Rework of an earlier, already passed pass** is a new plan step, naming the requirement again, added by amendment, never a rewrite of committed history. Add it after every step whose pass has passed.
   - **Stop the build** with `lc done STEP abandoned`, which ends the item.
3. To leave it for a later look, `lc set STEP --state waiting --needs "<what a human must decide>" --reason "<what happened that led here>"`. The step stays open.

The `--note` on `lc done` and any `--needs` or `--reason` text you park with are read by a human or the next agent. They follow the standard below.

@include plain-language
