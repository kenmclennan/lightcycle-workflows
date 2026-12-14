**A comment rework is judged against the comment.** A rework raised by a PR comment is attached to the item as `feedback-request`, and your own `inputs.previous.report` does not name it. Look for requests on every run:

- Take each `inputs.item` entry whose `name` is `feedback-request`, together with each version in its `history`, and keep those whose `pass` equals your claim's `.pass`.
- Run `lc show <step>` once for each distinct `step` they name. A requester step is one whose `.phase` equals your claim's `.phase` and whose `.outcome` is `rework` or `review-rework`. With no requester step, the rest of this rule does not apply.
- Each requester step's `.report` names comments by label (`inline:<id>`, `review:<id>` or `mention:<id>`). The request is the `value` of each `inputs.item` entry whose `name` is `feedback-request` and whose `label` is one of those labels, read in full and unchanged.

Check the change against every instruction in each text, prohibitions ("do not ...") as much as requests. One that the change misses or breaks is a defect like any other this step finds. The one-line summary beside a label is only a label for that comment, and the text governs. A part named by a `Declined in <label>:` line of a requester report is not owed, and building it is a defect unless the spec or another request asks for it. Where two requests ask for opposite things, the one whose requester step has the later `.closed_at` governs.

A change a request asks for is authorised: no scope or faithfulness rule of this step fails it for being absent from the spec or different from it. A missing spec amendment is still named as this step's other rules say. Where a spec amendment that this step treats as governing differs from a request, the amendment governs.

A named label with no `feedback-request` entry means the text did not arrive. Never judge from the summary: `lc set STEP --state waiting --needs "feedback-request <label> is missing from inputs.item" --reason "<what the report named>"` and EXIT.

Name each label you judged in the review comment. When you fail the change over a request, give the label and the unmet instruction in `--note`, because the next coder run may see only that note.
