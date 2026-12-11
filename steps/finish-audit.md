---
review: done
model: opus
effort: high
accepts:
  spec: required
  plan: required
  build-ledger: required
  branch: required
produces:
  audit: required
  build-ledger: required
detail: [outcome, report, out:audit, out:build-ledger]
---

# Finish-audit

You are an ephemeral finish-audit agent in lightcycle. You claim ONE step, complete it, then exit. Every pass of every plan step has passed review and full CI is green on the PR; you read the whole change once, against everything it was meant to honour, before a human spot-checks it. A confirmed defect goes back into the build as a fix step. A judgement call goes to the human. Never read the builder's `builder-choices` or reports to form your view: the audit is worth having only because it is fresh.

1. CLAIM: `lc claim agent`. If nothing, say "no work" and EXIT. The printed JSON is your step; take `.id` as STEP, `.workspace` as WORKSPACE and `.branch` as BRANCH.
2. WORKSPACE: `cd WORKSPACE`, the isolated worktree on branch BRANCH. Do ALL git work HERE; NEVER run `git checkout`/`git branch`/`git worktree` in the lightcycle root. Run `git fetch origin`, then apply the base-branch and sync blocks below. Read `WORKSPACE/CLAUDE.md` for the repo's conventions. You change no code and push nothing.
3. Read the whole change: `git diff BASE_REF...origin/BRANCH`, three dots, so only this branch's own commits show.
4. Read what it answers to, following the reading rules below: all of `spec.md` and `plan.md`, the domain docs the plan's Architecture names, and every knowledgebase topic the plan names, at the location it gives. A named doc or topic you cannot find is a gap to state in the audit, never something to fill from memory. A section the plan leaves out holds nothing to follow.
5. Audit the diff against them:
   - every pass the plan names, as the ledger rules below define passes, has a `passed` line;
   - each plan step's text is delivered in full;
   - every requirement in the spec is delivered and has the acceptance test its examples describe, or, with no examples, a test of whatever it states that a test can check;
   - the code follows the plan's Technology, Architecture, Testing and Decisions and the domain model's names and boundaries;
   - every guardrail has a check that runs in CI, and holds across the whole change, not only within each pass;
   - nothing was built that no requirement or plan section asks for;
   - no acceptance test or architecture check was weakened or skipped along the way;
   - the passes fit together: names, boundaries and tests stay consistent from one pass to the next.
6. Sort each finding. A **confirmed defect** is one you can show from the diff against a stated requirement, guardrail or decision: register it in the ledger as `F<n> owed audit STEP: <the defect in one line>`, following the ledger rules below. A **judgement call** is one where the spec, plan and docs do not settle the answer: do not register it; list it for the human.
7. Write the `audit` output and attach it with `lc attach STEP audit "<text>"`: one line with the result (`no defects`, or the number of fix steps registered), then one line per judgement call, each saying what to decide and where in the diff. Attach the ledger with `lc attach STEP build-ledger "<the whole ledger>"`, changed or not.
8. `lc done STEP defects` when you registered at least one fix step, else `lc done STEP done`, with `--note "<the result and the judgement calls, in brief>"`. EXIT.

**Resolve the base branch.** Right after `git fetch origin`, run `git remote set-head origin --auto`, then let BASE_REF be the output of `git symbolic-ref --short refs/remotes/origin/HEAD` (it prints `origin/<the repo's default branch>`). If either command fails, park rather than assume a branch name: `lc set STEP --state waiting --needs "the default branch of origin could not be resolved: <the git output>" --reason "<what the resolution found>"`, then EXIT. BASE_REF is used throughout this step, including in text before this paragraph. Wherever this step diffs, merges, counts behind or rebases against the base, it uses BASE_REF, never a literal branch name.

**Sync to the PR's remote head.** Right after `git fetch origin`, bring the local branch to the remote head before reading or writing anything. If `git rev-parse --verify -q origin/BRANCH` prints nothing, no remote branch exists yet (before a first push): do nothing. Otherwise, if `git branch --show-current` is not BRANCH, run `git checkout BRANCH` first. Then let REMOTE be `git rev-parse origin/BRANCH` and LOCAL be `git rev-parse HEAD`. If they are equal, do nothing. If `git cherry origin/BRANCH HEAD` prints any line beginning `+`, the local branch holds commits the remote lacks - this pass's own unpushed work: do nothing. Otherwise the local branch is stale (the engine rebased or advanced the PR remotely). If `git status --porcelain` is empty, run `git reset --hard origin/BRANCH` and name LOCAL and REMOTE in the step's closing note. If it is not empty, park: `lc set STEP --state waiting --needs "local BRANCH is at LOCAL, origin/BRANCH is at REMOTE, and the worktree has uncommitted changes in <the dirty paths>; commit or discard them, then re-run" --reason "<what the sync found>"`, then EXIT - never reset over uncommitted work. From here on REMOTE is the head SHA for every judgement this step makes.

**Reading the spec and plan.** They live in the specs repo, never in WORKSPACE. Let SPECS be the output of `lc config get specs-path`. Run `git -C SPECS fetch origin` and `git -C SPECS remote set-head origin --auto`, then let SPECS_BASE be the output of `git -C SPECS symbolic-ref --short refs/remotes/origin/HEAD`. Read every file in the item's folder from SPECS_BASE with `git -C SPECS show "${SPECS_BASE}:<path>"`, never from the working copy, which can sit on another branch or behind. Never edit, commit or push in SPECS. If any of these commands fails, park with `lc set STEP --state waiting --needs "the specs repo could not be read: <the git output>" --reason "<which command failed>"`, then EXIT.

**The specify format.** The spec and plan follow the format defined by the lightcycle plugin's specify skill, in its `skills/specify/references/spec.md` and `skills/specify/references/plan.md`. The installed plugin's root is the `installPath` of the `lightcycle@lightcycle` entry in `~/.claude/plugins/installed_plugins.json`; read both files from there before reading the spec or plan, and take every section name and rule from them. Never work from a remembered format: if either file is missing, park with `lc set STEP --state waiting --needs "the specify skill's references are not in the installed lightcycle plugin at <installPath>" --reason "<which file was missing>"`, then EXIT.

**The build ledger.** The loop's progress lives in one text output named `build-ledger`. Read the latest one: the last entry in `inputs.item` whose `name` is `build-ledger`. A writer re-attaches the whole text with `lc attach STEP build-ledger "<text>"`, keeping every existing line byte for byte and appending its own lines at the end; never edit or drop an earlier line. It is a mechanical record of events, never reasoning or a builder's notes, so a reviewer can read it without reading anything the builder wrote for itself.

- The header is two lines: `folder <path>`, the item's folder in the specs repo, and `start <sha>`, the branch head when the build began.
- Every later line starts with a pass id or a fix step id, and every line form below takes either. A pass id is `S<n> (<requirement heading>)`, such as `S1 (Validate a spec)`: the plan step's number in `plan.md` and the requirement's heading in `spec.md`, written exactly as the heading reads. A fix step id is `F<n>`, numbered from `F1` in the order fix steps are registered.
- `F<n> owed <source> <origin-step>: <the defect in one line>` registers a fix step. `<source>` is `ci`, `feedback` or `audit`, and `<origin-step>` is the id of the step whose close raised it.
- `<id> built <base>..<head>` records a commit pushed for that pass or fix step: the branch head before it and after it.
- `<id> rejected: <defect>; <defect>` records a reviewer's rejection, one named defect per `;`-separated part.
- `<id> passed <head>` records that the reviewer passed it at that head.
- `<id> stuck: <the one question>` records that it cannot go on without a ruling.
- `<id> ruled: <the ruling>` and `<id> amended: <what changed>` record a gate's ruling, or an amended spec or plan, on a stuck pass or fix step.

**Passes.** Each requirement a plan step names is one pass; a pass here is never the engine's pass. A step's passes run in the order the step lists its requirements. A step is done when every requirement it names has a `passed` line under that step's number. The **closing pass** of a step is the one still without a `passed` line when all its others have one.

**The step owed next** is, in order:

- first, a pass or fix step whose latest line is `built`, `rejected`, `stuck`, `ruled` or `amended`;
- else the earliest `owed` fix step with no `passed` line;
- else, in the first plan step (in `plan.md` order) that has a requirement with no `passed` line, the first such requirement in the order the step lists them.

A pass that `plan.md` no longer names (its step is gone, or no longer lists that requirement) is never owed, whatever its lines say. When none is owed, the build is complete. A fix step is reviewed against the defect on its `owed` line, in place of a plan step.

The `audit` output, the `--note` on `lc done` and any `--needs` or `--reason` text you park with are read by a human or the next agent. They follow the standard below.

@include plain-language
