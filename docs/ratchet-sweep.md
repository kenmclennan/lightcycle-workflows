# ratchet-sweep

**Scheduled, not filed by hand.** The engine fires this workflow on a schedule; the bundle only declares it and enables nothing. Each firing is one item, one pass, no PR.

A scheduled sweep of the active repos against the catalog of ratchet guards. It reports which guards a repo lacks, which baselines have stopped shrinking, and what the catalog should gain. With no catalog entry for a stack, it recommends guards the repo already has and any promotion candidates instead. It files nothing and edits nothing.

The graph is `workflows/ratchet-sweep.md`; the step prompts are in `steps/*.md`.

## Declines

A finding the operator declines at `review-findings` stays declined while that finding stands. The `declines` output carries it from run to run, and a run drops a decline once its finding no longer appears. To withdraw one, write `withdraw <key>` in a later gate note, or attach the newest `declines` again without the entry.

## State between runs

The `baselines` output carries the audit's own state (baseline sizes) from run to run. A run that failed or was abandoned attaches nothing and is passed over, so nothing is lost. The output is read from the newest of the 10 most recent items that holds it.

## Flow

Node shape shows who runs each stage: `[ agent-step ]` an ephemeral agent claims and completes it; `{{ human-gate }}` a human decides (the driver assists); `([ terminal ])` where the flow ends. Edge labels are outcomes.

```mermaid
flowchart TD
    A["ratchet-sweep"] -->|findings| RF{{"review-findings"}}
    A -->|clean| DONE(["item closes"])
    RF -->|"done / filed / reviewed"| DONE
```

## Steps

| Step | Who | Does |
| --- | --- | --- |
| `ratchet-sweep` | agent | Finds active repos, checks each against the ratchet entries, attaches a `findings` digest on every run, ends `findings` or `clean`. |
| `review-findings` | human | Reads the digest with the driver and files follow-up work if warranted: `filed`, `reviewed` or `done`. |
