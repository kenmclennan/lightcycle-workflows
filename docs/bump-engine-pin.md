# bump-engine-pin

**One item, one id, one phase, one PR.** `audit-engine-pin` compares the repo's deployed engine pin against the engine repo's own `main`; where the pin, the threshold and the engine repo live is stated in the repo's `CLAUDE.md` `## Engine pin` section. At or below the configured threshold there is nothing to do and the item closes unattended, no PR opened. Above threshold it bumps the pin to the engine's current `main` sha and the rest of the flow is the same generic PR/CI machinery every other bundle here already has.

**Use it when** the repo's staleness report, or the gate's own hard failure past threshold, tells you the engine pin is behind - file it with `lc new item "bump engine pin (<n> commits behind)" --workflow lightcycle/bump-engine-pin --repo <this repo>`, or enable the bundle's suggested daily schedule (`0 8 * * *`, name `engine-pin`, guard `scripts/pin-stale.py`), which files it once when the pin is past threshold and no earlier item is open. Set `repo: owner/name` on the `schedule-<id>` block so the guard knows which repo's `CLAUDE.md` to read. To move a pin past a commit you need even while it is not stale, add a `Required engine commit: <full 40-character sha>` line to the item's description: if the pin does not contain that commit, the item bumps to the engine's `main` whatever the threshold says. If `main` does not contain the commit either, the item parks and nothing is committed.

**Phases:** `bump` (this repo) only - no spec phase; the check and the fix are the same deterministic, non-creative act.

The graph is `workflows/bump-engine-pin.md`; the step prompts are in `steps/*.md`.

## Flow

Node shape shows who runs each stage: `[ agent-step ]` an ephemeral agent claims and completes it; `{{ human-gate }}` a human decides (the driver assists); `([ start / terminal ])` the item's inputs or where the flow ends. Edge labels are outcomes; edges back to an earlier stage are rework loops. Merge, CI-failure, and conflict transitions are driven by engine hooks watching the PR - folded into the labelled edges here; exact wiring is in the graph file.

```mermaid
flowchart TD
    repo(["repo"]) --> AEP["audit-engine-pin"]
    AEP -->|clean| DONE(["item closes, no PR"])
    subgraph P ["bump phase (this repo)"]
        AEP --> OP["open-pr"] --> WCI["watch-ci"] --> AM{{"await-merge"}}
        WCI -->|ci-failed| AEP
        WCI -->|review-rework| AEP
        WCI -.->|"ci_failed_cap: ci-failed"| RCI{{"review-ci"}}
        WCI -.->|"review_rounds_cap: review-rework"| RCI
        AM -->|changes| AEP
        OP -->|conflicted| RCF["resolve-conflict"]
        AM -->|conflicted| RCF
        RCF -->|resolved| OP
        AM -->|merged| CU(["cleanup"])
    end
    RCF -->|escalate| RCON{{"review-conflict"}}
    AM -->|gave-up| RCON
    RCON -->|resolved| OP
```

## Steps

| Step | Who | Does |
| --- | --- | --- |
| `audit-engine-pin` | agent | Reads the pin and the staleness threshold off the base branch as the repo's `## Engine pin` section directs, computes how many commits behind the engine's `main` it is. At or below threshold, closes the item itself (`clean`) - no PR. Above threshold, bumps the pin to the engine's current `main` sha and commits. It never changes anything but the pin line: a rework that needs more parks for a human. |
| `open-pr` | script | Rebases on the base branch, pushes, opens the PR. |
| `watch-ci` | agent | Watches the `simulate` CI job - the bump PR validates itself against the new pin end to end; routes failing CI and correct review comments back to `audit-engine-pin` (each capped, then `review-ci`). |
| `await-merge` | human | Merges the PR, or routes changes/feedback back. |
| `resolve-conflict` / `review-conflict` | agent / human | Handle a PR that hits a merge conflict (escalating to a human past the cap), who resolves it by hand and re-enters the PR/CI cycle, or abandons the item. |
| `cleanup` | script, terminal | The item is merged and done. |
