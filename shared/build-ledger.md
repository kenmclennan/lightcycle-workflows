**The build ledger.** The loop's progress lives in one text output named `build-ledger`. Read the latest one: the last entry in `inputs.item` whose `name` is `build-ledger`. A writer re-attaches the whole text with `lc attach STEP build-ledger "<text>"`, keeping every existing line byte for byte and appending its own lines at the end; never edit or drop an earlier line. It is a mechanical record of events, never reasoning or a builder's notes, so a reviewer can read it without reading anything the builder wrote for itself.

- The header is two lines: `folder <path>`, the item's folder in the specs repo, and `start <sha>`, the branch head when the build began.
- Every later line starts with a pass id or a fix step id, and every line form below takes either. A pass id is `S<n>`, such as `S1`: the plan step's number in `plan.md`. A fix step id is `F<n>`, numbered from `F1` in the order fix steps are registered.
- `F<n> owed <source> <origin-step>: <the defect in one line>` registers a fix step. `<source>` is `ci`, `feedback` or `audit`, and `<origin-step>` is the id of the step whose close raised it.
- `<id> built <base>..<head>` records a commit pushed for that pass or fix step: the branch head before it and after it. A pass builds its requirements one commit at a time, so it can hold several `built` lines.
- `<id> rejected: <defect>; <defect>` records a reviewer's rejection, one named defect per `;`-separated part.
- `<id> passed <head>` records that the reviewer passed it at that head.
- `<id> stuck: <the one question>` records that it cannot go on without a ruling.
- `<id> ruled: <the ruling>` and `<id> amended: <what changed>` record a gate's ruling, or an amended spec or plan, on a stuck pass or fix step.

**Passes.** Each plan step is one pass, built and reviewed whole; a pass here is never the engine's pass. A pass builds every requirement its step names, in the order the step lists them. A step is done when its pass has a `passed` line.

**The step owed next** is, in order:

- first, a pass or fix step whose latest line is `built`, `rejected`, `stuck`, `ruled` or `amended`;
- else the earliest `owed` fix step with no `passed` line;
- else the pass of the first plan step (in `plan.md` order) with no `passed` line.

A pass whose step `plan.md` no longer has is never owed, whatever its lines say. When none is owed, the build is complete. A fix step is reviewed against the defect on its `owed` line, in place of a plan step.
