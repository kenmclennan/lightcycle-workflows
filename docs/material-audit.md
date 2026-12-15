# material-audit

**Scheduled, not filed by hand.** The engine fires this workflow from the `schedule:` block in its front matter once an operator enables that schedule in config; the bundle only suggests it and enables nothing. Each firing is one item, one pass, no PR.

A scheduled audit of the guidance entries and workflow bundles agents are told to follow. It runs only when the material changed since the last firing, files nothing, and edits nothing.

**Suggested schedule:** `cron: 0 9 * * 1`, `name: audit`, `guard: materials-changed`.

The graph is `workflows/material-audit.md`; the step prompts are in `steps/*.md`.

## Declines

A finding the operator declines at `review-findings` stays declined while that finding stands. The `declines` output carries it from run to run, and a run drops a decline once its finding no longer appears. To withdraw one, write `withdraw <key>` in a later gate note, or attach the newest `declines` again without the entry.

## Flow

Node shape shows who runs each stage: `[ agent-step ]` an ephemeral agent claims and completes it; `{{ human-gate }}` a human decides (the driver assists); `([ terminal ])` where the flow ends. Edge labels are outcomes.

```mermaid
flowchart TD
    A["material-audit"] -->|findings| RF{{"review-findings"}}
    A -->|clean| DONE(["item closes"])
    RF -->|"done / filed / reviewed"| DONE
```

## Steps

| Step | Who | Does |
| --- | --- | --- |
| `material-audit` | agent | Applies the guidance and workflow criteria, attaches a `findings` digest on every run, ends `findings` or `clean`. |
| `review-findings` | human | Reads the digest with the driver and files follow-up work if warranted: `filed`, `reviewed` or `done`. |
