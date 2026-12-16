# large-change

**One item, one id, one phase, one PR, built from an agreed spec and plan by a planner that owns delivery.** The item's spec and plan are written and agreed with the specify skill and merged to the specs repo. The driver attaches `spec` and `plan` (their paths in the specs repo) to the item before activating it, and activation refuses an item without them.

**Use it when** a change is large and complex enough to need a written plan, its spec and plan are agreed, and the delivery should adjust to what the code turns up.

**The loop.** The planner reads the spec, the plan and the branch, then writes a scope for the next pass, declares the work complete, or parks with a question. It may change the number of passes, their order, what each covers, and add work to unblock one. It never changes the spec or the plan without the human's word. The coder builds to the scope and commits locally. The checkpoint reviewer reads that pass's diff for bugs and drift. From the second pass on, the item's Current work row shows the planner's pass (`2nd pass`, `3rd pass` and so on), counted as the passes the planner has scoped, so a planning step shows the last one scoped.

**You are asked** to agree the spec and plan before activation, to answer the planner when it parks, and to decide the merge.

**Phases:** `code` (the item's own repo) only. Nothing is pushed and no CI runs until the planner declares the work complete. The loop is rework within one engine pass, so the bundle declares no `pass-end:`.

The graph is `workflows/large-change.md`; the step prompts are in `steps/*.md`. The spec and plan format is defined only in the lightcycle plugin's specify skill.

## Flow

`[ agent ]` is an agent step, `{{ human }}` a human gate and `([ terminal ])` the item's inputs or where the flow ends. Hook transitions are folded into the labelled edges; the exact wiring is in the graph file.

```mermaid
flowchart TD
    agreed(["agreed spec + plan"]) --> PL["planner"]
    subgraph C ["code phase (the item's repo)"]
        PL -->|scoped| CO["coder"]
        CO -->|done| CR["checkpoint-reviewer"]
        CO -->|stuck| PL
        CR -->|rejected| CO
        CR -->|accepted or stuck| PL
        CR -.->|"rejections capped"| PL
        PL -->|complete| OP["code-open-pr"] --> WCI["watch-ci"]
        WCI -->|ci-failed or review-rework| PL
        WCI -.->|"capped"| RCI{{"review-ci"}}
        WCI -->|done| FR["final-reviewer"]
        FR -->|rejected| PL
        FR -->|done| AM{{"code-await-merge"}}
        AM -->|changes| PL
        OP -->|conflicted| RCF["resolve-conflict"]
        AM -->|conflicted| RCF
        RCF -->|resolved| OP
        AM -->|merged| CU(["cleanup"])
    end
    RCF -->|escalate| RCON{{"review-conflict"}}
    AM -->|gave-up| RCON
    RCON -->|resolved| OP
    AM -->|closed unmerged| AB(["abandoned"])
```

## Steps

| Step | Who | Does |
| --- | --- | --- |
| `planner` | agent (opus) | Decides what comes next: `scoped` with a scope (objective, done when, out of this pass, adjustments, start commit), `complete` with the PR description, or a park when going on would change the spec or plan. |
| `coder` | agent (sonnet) | Builds to the latest scope and commits locally, never rewriting history or pushing. Closes `stuck` for a problem it cannot settle within the scope. |
| `checkpoint-reviewer` | agent (sonnet) | A fresh reviewer of the pass's diff against the scope, spec and plan. Closes `accepted`, `rejected` (back to `coder`) or `stuck`. |
| `code-open-pr` | script | Pushes the branch and opens the one PR, or resyncs it on a later round. |
| `poll-ci` / `watch-ci` | script / agent | CI on the PR. A failure or a correct review comment goes to `planner`; each is capped, then `review-ci`. |
| `final-reviewer` | agent (opus) | Reviews the whole change against the spec and plan after CI is green. Closes `done` or `rejected` (to `planner`). |
| `code-await-merge` | human | Decides to merge or ask for changes, which go to `planner`. |
| `code-handle-feedback` | agent | Answers a PR comment, or queues it as a change for `planner`. A request that contradicts the spec or plan makes `planner` park. |
| `resolve-conflict` / `review-conflict` | agent / human | Handle a PR that hits a merge conflict, escalating to a human past the cap. |
| `review-ci` | human | Decides what to do after a CI cap. A re-arm targets `planner`, not `coder`, which reads no re-arm instruction. |
| `cleanup` | script, terminal | The item is merged and done. |
