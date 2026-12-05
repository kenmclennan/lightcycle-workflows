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
