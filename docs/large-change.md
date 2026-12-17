# large-change

**One item, one id and one code PR, plus a spec PR when the build changed the spec, built from an agreed spec and plan by a planner that owns delivery.** The item's spec and plan are written and agreed with the specify skill and merged to the specs repo. The driver attaches `spec` and `plan` (their paths in the specs repo) to the item before activating it, and activation refuses an item without them.

**Use it when** a change is large and complex enough to need a written plan, its spec and plan are agreed, and the delivery should adjust to what the code turns up.

**The loop.** The planner reads the spec, the plan and the branch, then writes a scope for the next pass, declares the work complete, or parks with a question. It may change the number of passes, their order, what each covers, and add work to unblock one. It never changes the plan without the human's word. The coder builds to the scope and commits locally. The checkpoint reviewer reads that pass's diff for bugs and drift. From the second pass on, the item's Current work row shows the planner's pass (`2nd pass`, `3rd pass` and so on), counted as the passes the planner has scoped, so a planning step shows the last one scoped.

**Gaps in the scenarios.** The build's feature files are the live scenarios from the start of the build, and the planner owns them. It closes a gap itself by adding a scenario for a case a requirement already covers, or by changing one in a minor way. It parks and asks you before resolving an ambiguity, removing a scenario, changing one significantly or changing a requirement's text. The coder closes `test-gap` when the scenarios miss a case, are wrong or are ambiguous. The planner keeps a record of every change and why.

**The spec PR.** Once CI passes, `spec-amender` writes the recorded changes into the item's `spec.md` and a spec PR opens in the specs repo, with the record as its description. A record entry is a scenario or requirement change, or a `spec text` change to the rest of `spec.md` (prose, glossary, placement) that an operator's `/lc` comment asked for. With no record there is no spec PR. Merge it to start the final review, or comment `/lc` to send it back to the planner; every such comment gets a completion reply on the spec PR, whether or not `spec.md` changed. Closing it unmerged abandons the item. Its merge does not close the code PR, which you merge at the code gate after the final review.

**You are asked** to agree the spec and plan before activation, to answer the planner when it parks, to review the spec PR when the build changed the spec, and to decide the merge.

**Phases:** `code` (the item's own repo), and `spec` (the specs repo), entered only between CI and the final review. The code PR stays open while the spec PR is reviewed, and its comments, conflicts and head moves are picked up when a code gate is next active. Nothing is pushed and no CI runs until the planner declares the work complete. The loop is rework within one engine pass, so the bundle declares no `pass-end:`.

The graph is `workflows/large-change.md`; the step prompts are in `steps/*.md`. The spec and plan format is defined only in the lightcycle plugin's specify skill.

## Flow

`[ agent ]` is an agent step, `{{ human }}` a human gate and `([ terminal ])` the item's inputs or where the flow ends. Hook transitions are folded into the labelled edges; the exact wiring is in the graph file.

```mermaid
flowchart TD
    agreed(["agreed spec + plan"]) --> PL["planner"]
    subgraph C ["code phase (the item's repo)"]
        PL -->|scoped| CO["coder"]
        CO -->|done| CR["checkpoint-reviewer"]
        CO -->|stuck or test-gap| PL
        CR -->|rejected| CO
        CR -->|accepted or stuck| PL
        CR -.->|"rejections capped"| PL
        PL -->|complete| OP["code-open-pr"] --> WCI["watch-ci"]
        WCI -->|ci-failed or review-rework| PL
        WCI -.->|"capped"| RCI{{"review-ci"}}
        FR["final-reviewer"]
        FR -->|rejected| PL
        FR -->|done| AM{{"code-await-merge"}}
        AM -->|changes| PL
        OP -->|conflicted| RCF["resolve-conflict"]
        AM -->|conflicted| RCF
        RCF -->|resolved| OP
        AM -->|merged| CU(["cleanup"])
    end
    subgraph S ["spec phase (the specs repo)"]
        SA["spec-amender"] -->|amended| SOP["spec-open-pr"] --> SM{{"spec-await-merge"}}
    end
    WCI -->|done| SA
    SA -->|unchanged| FR
    SM -->|merged| FR
    SM -->|changes| PL
    SM -->|closed unmerged| AB
    RCF -->|escalate| RCON{{"review-conflict"}}
    AM -->|gave-up| RCON
    RCON -->|resolved| OP
    AM -->|closed unmerged| AB(["abandoned"])
```

## Steps

| Step | Who | Does |
| --- | --- | --- |
| `planner` | agent (opus) | Decides what comes next: `scoped` with a scope (objective, done when, out of this pass, adjustments, start commit), `complete` with the PR description, or a park when going on needs your word: a change to the plan, or a spec gap it may not close itself. |
| `coder` | agent (sonnet) | Builds to the latest scope and commits locally, never rewriting history or pushing. Closes `test-gap` (to `planner`) when the scenarios miss a case, are wrong or are ambiguous, and `stuck` for any other problem it cannot settle within the scope. |
| `checkpoint-reviewer` | agent (sonnet) | A fresh reviewer of the pass's diff against the scope, spec and plan. Closes `accepted`, `rejected` (back to `coder`) or `stuck`. |
| `code-open-pr` | script | Pushes the branch and opens the one PR, or resyncs it on a later round. |
| `poll-ci` / `watch-ci` | script / agent | CI on the PR. A failure or a correct review comment goes to `planner`; each is capped, then `review-ci`. |
| `spec-amender` | agent (sonnet) | After green CI, writes the recorded spec changes into `spec.md`. Closes `unchanged` (to `final-reviewer`) or `amended` (to the spec PR). |
| `spec-open-pr` | script | Pushes the specs branch and opens the spec PR, or resyncs it. |
| `spec-await-merge` | human | Reviews what changed and why. Merging starts the final review; a `/lc` change request goes to `planner`. |
| `spec-handle-feedback` | agent | Answers a comment on the spec PR, or queues it as a change for `planner`. |
| `final-reviewer` | agent (opus) | Reviews the whole change against the merged spec and plan, reading the record. Closes `done` or `rejected` (to `planner`). |
| `code-await-merge` | human | Decides to merge or ask for changes, which go to `planner`. |
| `code-handle-feedback` | agent | Answers a PR comment, or queues it as a change for `planner`. A request that contradicts the spec or plan makes `planner` park. |
| `resolve-conflict` / `review-conflict` | agent / human | Handle a PR that hits a merge conflict, escalating to a human past the cap. |
| `review-ci` | human | Decides what to do after a CI cap. A re-arm targets `planner`, not `coder`, which reads no re-arm instruction. |
| `cleanup` | script, terminal | The item is merged and done. |
