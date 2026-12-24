# CLAUDE.md - the lightcycle-workflows origin

This repo is the built-in `lightcycle` workflow **origin** - the `lc` engine pulls it into an immutable, sha-pinned bundle. It is content (workflow + step markdown), never engine code.

## The lightcycle repos

lightcycle is four coordinated repos (engine / workflows / specs / plugin); this is the built-in workflow origin - see `lightcycle/CLAUDE.md` for the full map. A change that spans them lands in tandem.

The engine _pulls_ these workflows; a change to the engine's contract, the workflow grammar, or the audit/hook model usually spans several repos.

_Cross-repo process (PR-flow, coupled changes) is a driver operation - see the `driver` skill (lightcycle-plugin)._

## Conventions

- A source is **self-contained**: `source.toml` (with a required `contract`), `workflows/*.md` (the flow graph - entry / requires / workspace / nodes / edges / hooks / signals), and `steps/*.md` (step prompts with `model` + `accepts`/`produces`). Steps are shared _within_ a bundle, copied _across_ origins.
- The engine defines the grammar and the hook catalog; the built-in bundles (`workflows/spec-driven.md` + its `steps/*.md`) are the working reference to model from. `lc workflow add` and `lc workflow check` validate a bundle - fix what they name, do not work around them. A worker's `lc` refuses `lc workflow add`, `simulate` and `describe` against its own live home. `lc workflow check --dir <dir>` is allowed: it validates a bundle directory with no pin and no store write, and a worker runs `lc workflow check --dir .` from its worktree before handing off. `add`, `simulate` and `describe --mermaid` stay CI-only: the `simulate` CI job (`.github/workflows/simulate.yml`) runs them in a throwaway CI home on every push and is the authority for those - see `build-workflow.md` / `review-workflow.md`. That gate installs the engine at a pinned SHA (`ENGINE_PIN`), so a PR's result depends only on its own diff; a nightly run installs the engine's `main` instead, so upstream drift surfaces as a scheduled failure rather than as a false `ci-failed` rework on an unrelated PR. Bump `ENGINE_PIN` deliberately, and only to a SHA you have watched pass every bundle here.
- **The authoring process is not restated here - it lives in the workflow.** Workflows in this repo are built by the `workflow-authoring` pipeline, whose `design-workflow`/`build-workflow`/`review-workflow` steps carry the authoring craft (the grammar, the hook catalog, the design mermaid, and the `lc workflow check` + `simulate` gate) inline, so a pulled bundle is self-contained. Editing a bundle by hand, model it on the existing bundles, never on the engine source: a distributed setup has the pipx binary, not `graph.py`/`cli.py`/`contracts.py`, so a bundle designed by reading engine internals cannot be reproduced. A gap is something to fix in a step, not a reason to open the source. (For shaping a new flow with a human before it's built, the `author-workflow` skill in lightcycle-plugin is the co-design guide.)
- **A step prompt is stack-agnostic.** The engine is already required to be workflow-agnostic - no hardcoded stage names, no required named artifacts. The same rule applies here, one layer up: these bundles run against whatever repo an item names, so a step must not carry a rule that is only true of one language, test framework, or toolchain. `pytest`, `useMemo`, `ktlint`, `cargo` and their kind belong in the target repo's own `CLAUDE.md`, read at the point of use, or as a guidance entry in the user's guidance repo when the rule is the user's rather than the repo's. `review-workflow` and `review-code` both enforce this on a diff to a step or workflow file. `review-code`'s convention-derivation bullet and `resolve-conflict`'s "read each command from the repo" are the established pattern for that. Two reasons this is a correctness rule rather than a tidiness one: a stack rule shipped here is dead weight in the system prompt of every spawn against every other stack, and most operators pull this origin without being able to edit it - they can neither remove what does not apply nor add what does, unless the rule is delegated.
- **A step prompt's prose names only bundles that live in this repo.** Every machine that runs `lc init` pulls this origin, so a bundle named in a step prompt here is one every operator learns about - including one from a personal origin they have no access to and no reason to know exists. Where an example needs a shape no bundle here has, describe the shape ("a looping flow whose final stage returns to its planner") rather than borrowing a name from elsewhere. The names available are `spec-driven`, `bdd-driven`, `small-change`, `workflow-authoring`, `bump-engine-pin`, `guidance-entry`, `retro-audit`, `material-audit`, `daily-summary`, `review-yield`, `ratchet-sweep` and `large-change`.
- The retro audit, the material audit and the daily summary exist as the `retro-audit`, `material-audit` and `daily-summary` workflows, which suggest a schedule and are not enabled by the bundle; until the engine's own jobs are retired, the engine still runs them.
- Hyphens not emdashes. Format markdown with `prettier --prose-wrap=never` - except `workflows/*.md`: its `entry`/`requires`/`workspace`/`phase`/`nodes`/`edges`/`hooks`/`signals` block is significant-whitespace-aligned, not prose, and prettier collapses it onto unreadable single lines. Never run prettier on a `workflows/*.md` file; hand-edit it and match the existing column alignment. A new `workflows/*.md` file goes in `.prettierignore`, listed under the permanent exclusions beside the existing `workflows/<name>.md` lines.

## Before handing off

Run every check the CI `lint` and `simulate` jobs run, from the repo root, and fix what they report. These are the commands `.github/workflows/simulate.yml` runs:

- `npx --yes prettier --check --prose-wrap=never $(git ls-files '*.md')`
- `npx --yes markdownlint-cli2 $(git ls-files '*.md')`
- `uvx ruff check .`
- `python3 scripts/check-shared-blocks.py`
- `python3 -m unittest discover -s scripts/tests -t scripts`
- `lc workflow check --dir .`

## Copies kept in sync by hand

Some blocks are carried verbatim by several steps, because these copies predate an origin's own `fragments/` (engine lightcycle#863) and have not moved onto it. Their canonical text lives in `shared/<name>.md`, `shared/manifest.txt` lists the steps that carry each, and `scripts/check-shared-blocks.py` (run by the `simulate` CI job) fails when a listed step does not contain its block word for word, ignoring each line's leading indentation (a copy is indented to fit the list it sits in, while `shared/` stays unindented). Edit the canonical file first, then every copy. A block in `shared/` never holds a numbered list: the bundle check rejects a second numbered list in a step ("list item 1 follows N"), so write its sequence as bullets. The deferred-findings rule is not one of them: its body lives once in `fragments/deferred-findings.md` and each step carries only its own trigger sentence and an `@include deferred-findings` line.

These copies are not checked and intentionally do not share text:

- The self-consistency check and the `## Sources` rules are independently written, shape-adapted copies in `spec-writer`, `design-workflow` and (the check only) `feature-writer`.

## The simulate CI job

The CI gate for a workflow change is `.github/workflows/simulate.yml`. For each workflow in the bundle it prints three log sections: `== lc workflow check ci-bundle/<name> ==`, `== lc workflow simulate ci-bundle/<name> ==` and `== lc workflow describe ci-bundle/<name> --mermaid ==`. Read a design's rendered mermaid from the describe section of the latest `push` run at the head sha, never a `schedule` run: a push run installs the engine at `ENGINE_PIN`, a schedule run installs the engine's `main` and can render slightly differently.

The repo's own tests run with `python3 -m unittest discover -s scripts/tests -t scripts`, the same command CI runs; `-t scripts` matters because a different top-level directory discovers a different set of tests.

## Stack-specific gate and review risks

- **Tests are stdlib `unittest`.** A named test unit is a `test_*` method on a `unittest.TestCase` subclass under `scripts/tests/` (most extend `harness.ScriptCase`), identified as `module.Class.test_method`, for example `test_cleanup.CleanupTest.test_clean_worktree_prints_done`. Compare test inventories by that name.
- **No parallelism lever is configured.** `unittest discover` runs the suite serially and the repo sets no worker count, so there is nothing to size from `LC_MAX_AGENTS`.
- **Run the suite with a 600000 ms Bash timeout.** Its run time varies with the pool's load and can pass the Bash tool's 120s default.

## Engine pin

`audit-engine-pin` (the `bump-engine-pin` workflow) reads these facts from here, since they are true of this repo only.

- The pin is `ENGINE_PIN` on the `env:` line of `.github/workflows/simulate.yml`: the key, a colon, a space, then the bare 40-character sha with no quotes.
- The staleness threshold is the `threshold=<N>` line inside the "Check ENGINE_PIN staleness against lightcycle main" step of that same file. The gate compares with `-gt`, so both it and `audit-engine-pin` trip at `N+1` commits behind, never at `N`.
- ENGINE_REPO, the engine repo the pin points into, is `kenmclennan/lightcycle`.
- A bump changes that one line and no other file. Its commit subject is `chore: bump ENGINE_PIN to <short-sha> (<ahead-by> commits behind main)`, where `<short-sha>` is the first 7 characters of the new pin.

## Documenting a workflow

A new workflow gets a page at `docs/<name>.md` and a row in the workflow table in `README.md`, matching the existing pages. A doc page draws its flowchart by hand for a human skim, with `[ agent ]` for an agent step, `{{ human }}` for a human gate and `([ terminal ])` for a terminal. That convention is distinct from a design spec's mermaid, which mirrors `lc workflow describe --mermaid`'s own rendering; do not mix the two in one file.
