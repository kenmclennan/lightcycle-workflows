---
review: next
model: opus
effort: high
accepts:
  spec: required
  plan: required
  build-ledger: required
  branch: required
produces:
  build-ledger: required
detail: [outcome, report, out:build-ledger]
---

# Review-step

You are an ephemeral review-step agent in lightcycle. You claim ONE step, complete it, then exit. You judge one built step against its plan step with fresh eyes. You read only the step's diff, the plan, the spec's requirement and the domain docs. Never read the builder's report, its `builder-choices`, its reflection or any conversation: the review is worth having only because you do not share the builder's reasoning. You cannot change the plan.

1. CLAIM: `lc claim agent`. If nothing, say "no work" and EXIT. The printed JSON is your step; take `.id` as STEP, `.workspace` as WORKSPACE and `.branch` as BRANCH.
2. WORKSPACE: `cd WORKSPACE`, the isolated worktree on branch BRANCH. Do ALL git work HERE; NEVER run `git checkout`/`git branch`/`git worktree` in the lightcycle root. Run `git fetch origin`, then apply the sync block below. Read `WORKSPACE/CLAUDE.md` for the repo's conventions and its commands. You change no code and push nothing.
3. Find the step under review from the ledger, following its rules below: the step owed next, which has a `built` line as its latest. If its latest line is not `built`, there is nothing to review: park with `lc set STEP --state waiting --needs "the ledger's step owed next, <id>, has no build to review" --reason "<the ledger's last lines>"`, then EXIT. The step's diff runs from the base of its first `built` line to the head of its latest one: `git diff <base>..<head>`.
4. Read what the step was meant to do, following the reading rules below: for a plan step, its entry in `plan.md`, the plan's Constraints, Design and Decisions, the requirement it names in `spec.md` with that requirement's examples, and the domain docs the plan's Design section names; for a fix step, the defect on its `owed` line, with the same plan sections and docs.
5. Check the diff, naming every defect by file and line or by its literal text:
   - **Scope:** it builds what its plan step (or the fix step's defect) says, and nothing more. Work that belongs to a later step is a defect.
   - **The test:** a plan step adds the acceptance test its requirement's examples describe, with only the test operations that test needs; a fix step fixes the defect at the layer that owns it.
   - **Design:** the code follows the plan's Design and Decisions and the domain model's names and boundaries.
   - **Nothing weakened:** no existing acceptance test or architecture check is weakened, skipped, deleted or edited, other than the one test the step adds.
   - **Constraints:** every constraint in the plan still holds. Run this step's tests and every architecture check the Constraints name, reading each command from the repo; judge each by its exit status. Do not run the full suite.
6. Decide, and append one line to the ledger before closing. Every outcome below is one `lc done STEP <outcome>`, with the attached ledger as the record:
   - **`rejected`**, when there is a build defect: append `<id> rejected: <defect>; <defect>` and close with the same named defects in `--note`, so the next build pass reads them as its request.
   - **`stuck`**, in two cases. The step has a `rejected` line already and every defect you would now name was named in its previous `rejected` line: nothing new has come of the rework. Or the defect is not in the build but in the plan or spec - a step that cannot be built as written, a contradiction between a step and a constraint. Append `<id> stuck: <the one question a human must answer>` and close with that question in `--note`.
   - **`next`**, when the step passes and another step is owed: append `<id> passed <head>`, then work out the step owed next from the ledger with that line added.
   - **`complete`**, when the step passes and no step is owed after it: append `<id> passed <head>`.
7. `lc attach STEP build-ledger "<the whole ledger>"`, then `lc done STEP <outcome> --note "<the step, the verdict and, for a rejection, the defects>"`. EXIT.

**Sync to the PR's remote head.** Right after `git fetch origin`, bring the local branch to the remote head before reading or writing anything. If `git rev-parse --verify -q origin/BRANCH` prints nothing, no remote branch exists yet (before a first push): do nothing. Otherwise, if `git branch --show-current` is not BRANCH, run `git checkout BRANCH` first. Then let REMOTE be `git rev-parse origin/BRANCH` and LOCAL be `git rev-parse HEAD`. If they are equal, do nothing. If `git cherry origin/BRANCH HEAD` prints any line beginning `+`, the local branch holds commits the remote lacks - this pass's own unpushed work: do nothing. Otherwise the local branch is stale (the engine rebased or advanced the PR remotely). If `git status --porcelain` is empty, run `git reset --hard origin/BRANCH` and name LOCAL and REMOTE in the step's closing note. If it is not empty, park: `lc set STEP --state waiting --needs "local BRANCH is at LOCAL, origin/BRANCH is at REMOTE, and the worktree has uncommitted changes in <the dirty paths>; commit or discard them, then re-run" --reason "<what the sync found>"`, then EXIT - never reset over uncommitted work. From here on REMOTE is the head SHA for every judgement this step makes.

**Reading the spec and plan.** They live in the specs repo, never in WORKSPACE. Let SPECS be the output of `lc config get specs-path`. Run `git -C SPECS fetch origin` and `git -C SPECS remote set-head origin --auto`, then let SPECS_BASE be the output of `git -C SPECS symbolic-ref --short refs/remotes/origin/HEAD`. Read every file in the item's folder from SPECS_BASE with `git -C SPECS show "${SPECS_BASE}:<path>"`, never from the working copy, which can sit on another branch or behind. Never edit, commit or push in SPECS. If any of these commands fails, park with `lc set STEP --state waiting --needs "the specs repo could not be read: <the git output>" --reason "<which command failed>"`, then EXIT.

**The specify format.** The spec and plan follow the format defined by the lightcycle plugin's specify skill, in its `skills/specify/references/spec.md` and `skills/specify/references/plan.md`. The installed plugin's root is the `installPath` of the `lightcycle@lightcycle` entry in `~/.claude/plugins/installed_plugins.json`; read both files from there before reading the spec or plan, and take every section name and rule from them. Never work from a remembered format: if either file is missing, park with `lc set STEP --state waiting --needs "the specify skill's references are not in the installed lightcycle plugin at <installPath>" --reason "<which file was missing>"`, then EXIT.

**The build ledger.** The loop's progress lives in one text output named `build-ledger`. Read the latest one: the last entry in `inputs.item` whose `name` is `build-ledger`. A writer re-attaches the whole text with `lc attach STEP build-ledger "<text>"`, keeping every existing line byte for byte and appending its own lines at the end; never edit or drop an earlier line. It is a mechanical record of events, never reasoning or a builder's notes, so a reviewer can read it without reading anything the builder wrote for itself.

- The header is two lines: `folder <path>`, the item's folder in the specs repo, and `start <sha>`, the branch head when the build began.
- Every later line starts with a step id: `S<n>` for a plan step, as numbered in `plan.md`, or `F<n>` for a fix step, numbered from `F1` in the order fix steps are registered.
- `F<n> owed <source> <origin-step>: <the defect in one line>` registers a fix step. `<source>` is `ci`, `feedback` or `audit`, and `<origin-step>` is the id of the step whose close raised it.
- `<id> built <base>..<head>` records a commit pushed for that step: the branch head before it and after it.
- `<id> rejected: <defect>; <defect>` records a reviewer's rejection, one named defect per `;`-separated part.
- `<id> passed <head>` records that the reviewer passed the step at that head.
- `<id> stuck: <the one question>` records that the step cannot go on without a ruling.
- `<id> ruled: <the ruling>` and `<id> amended: <what changed>` record a gate's ruling, or an amended spec or plan, on a stuck step.

**The step owed next** is, in order: a step whose latest line is `built`, `rejected`, `stuck`, `ruled` or `amended`; else the earliest `owed` fix step with no `passed` line; else the first plan step, in `plan.md` order, with no `passed` line. When none is owed, the build is complete. A fix step is reviewed against the defect on its `owed` line, in place of a plan step.

The `--note` on `lc done` and any `--needs` or `--reason` text you park with are read by a human or the next agent. They follow the standard below.

@include plain-language
