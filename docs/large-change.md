# large-change

**One item, one id, one phase, one PR, built from an agreed spec and plan.** The item's spec and plan are written and agreed with the specify skill and merged to the specs repo before the item is activated. An agent loop then builds the plan's steps one at a time: each step's acceptance test is written and made to pass with targeted tests only, committed and pushed at once, then checked by a fresh reviewer against the plan. When the last step passes, one PR opens and full CI runs once; a fresh audit reads the whole change, and the human spot-checks it from a driver-written digest before the merge.

**Use it when** a change is large and complex enough to need a written plan, and its spec and plan are already agreed. The human reviews three times: the target, agreed before activation; the build when it is stuck; and the finished change.

**Phases:** `code` (the item's own repo) only. The loop runs before any PR exists, so no CI runs between steps. The whole item is one engine pass: the loop's back-edges are rounds within it, and the bundle declares no `pass-end:`.

The graph is `workflows/large-change.md`; the step prompts are in `steps/*.md`. The spec and plan format is defined only in the lightcycle plugin's specify skill (`skills/specify/references/spec.md` and `plan.md`); the steps read it from the installed plugin and never restate it. The loop's progress is a mechanical record in the `build-ledger` output: one line per step built, rejected, passed, stuck or ruled, and per fix step owed.

## Flow

Node shape shows who runs each stage: `[ agent-step ]` an ephemeral agent claims and completes it; `{{ human-gate }}` a human decides (the driver assists); `([ start / terminal ])` the item's inputs or where the flow ends. Edge labels are outcomes; edges back to an earlier stage are rework loops. Merge, CI-failure, cap and conflict transitions are driven by engine hooks - folded into the labelled edges here; exact wiring is in the graph file.

```mermaid
flowchart TD
    agreed(["agreed spec + plan"]) --> LP["load-plan"]
    subgraph C ["code phase (the item's repo)"]
        LP --> BS["build-step"] --> RS["review-step"]
        RS -->|next| BS
        RS -->|rejected| BS
        BS -->|stuck| SR{{"stuck-review"}}
        RS -->|stuck| SR
        RS -.->|"rejections capped"| SR
        SR -->|ruled| BS
        SR -->|amended| LP
        RS -->|complete| BOP["build-open-pr"] --> WCI["watch-ci"]
        WCI -->|ci-failed| BS
        WCI -->|review-rework| BS
        WCI -.->|"capped"| RCI{{"review-ci"}}
        WCI -->|done| FA["finish-audit"]
        FA -->|defects| BS
        FA -.->|"defects capped"| SR
        FA -->|done| FR{{"finish-review"}}
        FR -->|changes| BS
        BOP -->|conflicted| RCF["resolve-conflict"]
        FR -->|conflicted| RCF
        RCF -->|resolved| BOP
        FR -->|merged| CU(["cleanup"])
    end
    RCF -->|escalate| RCON{{"review-conflict"}}
    FR -->|gave-up| RCON
    RCON -->|resolved| BOP
    SR -->|abandoned| AB(["abandoned"])
```

## Steps

| Step | Who | Does |
| --- | --- | --- |
| `load-plan` | agent | Finds the item's folder on the specs repo's default branch, checks `spec.md` and `plan.md` are both agreed with no open questions (parking with the reason if not), pushes the branch and starts the build ledger. On re-entry after an amendment it keeps every passed step. |
| `build-step` | agent (opus, high effort) | Builds the step owed next: a plan step's acceptance test made to pass, or a fix step's defect fixed. Verifies with that step's tests and the architecture checks the plan's constraints name, never the full suite. Commits and pushes at once, never rewriting history, and records choices the plan did not settle. Closes `stuck` when the plan or spec cannot be built as written. |
| `review-step` | agent (opus, high effort) | A fresh reviewer reads only the step's diff, the plan, the requirement and the domain docs. Checks scope, design, constraints and that no test or check was weakened. Closes `next` or `complete` on a pass, `rejected` with named defects, or `stuck` when a rework brings nothing new or the plan itself is at fault. |
| `stuck-review` | human | The driver triages against the plan, spec and domain docs and rules (`ruled`); a real design or outcome question goes to the human, and the ruling lands as a specify amendment (`amended`). `abandoned` ends the item. |
| `build-open-pr` | script | Rebases on the base branch, pushes, opens the one PR (or resyncs it on a later round). |
| `poll-ci` / `watch-ci` | script / agent | Full CI, once on the finished branch. A failure or a correct review comment goes back to `build-step` as a fix step (each capped, then `review-ci`). |
| `finish-audit` | agent (opus, high effort) | A fresh audit of the whole branch diff against the spec, plan, domain docs and knowledgebase topics the constraints name. A confirmed defect becomes a fix step; a judgement call is listed for the human. |
| `finish-review` | human | The driver writes a digest - which requirement each part delivers with its tests, the audit and its judgement calls, the builder's unsettled choices, and two or three areas to read - and files deferred findings. A no goes on the PR as an `@lc` comment and becomes a fix step; on a yes the driver re-checks comments and CI and merges. |
| `finish-handle-feedback` | agent | Routes a PR comment at `finish-review` back to `build-step`, or answers it. |
| `resolve-conflict` / `review-conflict` | agent / human | Handle a PR that hits a merge conflict, escalating to a human past the cap. |
| `cleanup` | script, terminal | The item is merged and done. |
