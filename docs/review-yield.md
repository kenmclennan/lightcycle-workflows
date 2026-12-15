# review-yield

**Scheduled, not filed by hand.** The engine fires this workflow from the `schedule:` block in its front matter once an operator enables that schedule in config; the bundle only suggests it and enables nothing. Each firing is one item, one pass, no PR.

A scheduled judgement of whether agent review is earning its cost. It reads what the engine records (`lc review-yield`), judges each review finding and each escape for severity and kind of failure, and reports per codebase and per review stage the verdicts, rejection rate, catch rate, escapes by source and severity, cost per real finding and the trend against the previous run. It also reports, apart from every stage's figures and catch rate, the unattributed verdicts (`unattributed_verdicts`: verdicts with findings that could not be tied to a review stage) and the unresolved steps (`unresolved_steps`: closed steps with no findings whose definition could not be loaded). The unresolved steps figure is a bare count with no row keys, so a step closed on the boundary day can be counted again by the next run. An escape is a defect found any time after a review step passed the PR. When the catch rate falls below the floor, or one kind of failure keeps escaping, it proposes a concrete, codebase-agnostic change to the review step and raises a human gate. It never edits a step. It also records a replay set of known-defect PR heads each run, for testing a proposed review-prompt change later; running the replay is a separate item.

**Suggested schedule:** `cron: 0 9 * * 1`, `name: audit`, `guard: script:scripts/new-review-activity.py` with `catch-rate-floor: 0.5` and `repeat-min: 3`. Both parameters are required: the guard has no default for either and fails loudly when one is missing. The guard files nothing in a week with no new review verdicts or escapes.

The graph is `workflows/review-yield.md`; the step prompts are in `steps/*.md`.

## Preconditions

The engine only reports a review stage once a step declares `review: <pass-outcome>` and its merge gate declares `sends-back: changes`. Until the bundle's review step and merge gate carry those two frontmatter lines, `lc review-yield` reports `stages: []` and a count of `undeclared_steps`, so every firing reads as no data. The analysis reports that plainly as "no declared review stages", never as a clean result. The two lines are filed separately as workflow work by the engine item that shipped the command.

## Declines

When every proposal over a threshold is a standing decline, the run ends `clean` and the gate does not open; it opens only when at least one proposal is not already declined. A proposal the operator declines at `review-findings` stays declined while its failure kind keeps escaping. The `declines` output carries it from run to run, and a run drops a decline once that kind has no real escape in its window. To withdraw one, write `withdraw <key>` in a later gate note, or attach the newest `declines` again without the entry.

## Flow

Node shape shows who runs each stage: `[ agent-step ]` an ephemeral agent claims and completes it; `{{ human-gate }}` a human decides (the driver assists); `([ terminal ])` where the flow ends. Edge labels are outcomes.

```mermaid
flowchart TD
    A["analyse-yield"] -->|findings| RF{{"review-findings"}}
    A -->|clean| DONE(["item closes"])
    RF -->|"done / filed / reviewed"| DONE
```

## Steps

| Step | Who | Does |
| --- | --- | --- |
| `analyse-yield` | agent | Reads the window, judges every finding and escape, computes the figures, attaches `metrics` and `replay-set` every run, and ends `findings` (with a digest and proposals) or `clean`. |
| `review-findings` | human | Reads the digest with the driver and files follow-up work if warranted: `filed`, `reviewed` or `done`. |

## State between runs

The `metrics`, `replay-set` and `declines` artifacts on each item are the only state. A run that failed or was abandoned attaches neither, so the next run reads each from the newest of the 10 most recent earlier items that holds it, following the `previous:` line the guard writes into the item description. Nothing is lost when a run fails.
