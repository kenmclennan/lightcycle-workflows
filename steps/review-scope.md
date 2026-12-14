---
escalation: true
presents: in:report
detail: [in:report, outcome]
---

# Review-scope (you + driver)

`scope-and-code` found that this change needs a design decision the brief does not settle. A human reads the note it left (the `in:report` row in the Detail tab, the previous step's closing report) and decides where this goes next.

`review-scope` only routes onward on `rescoped` - closing it any other way, or leaving it as the item's only open step, ends the item outright rather than sending it back for another attempt.

1. Read the claim's `inputs.previous.report` - the `too-big` note names the unsettled design decision.
2. Decide:
   - **Rescope and try again** - rewrite the item's own brief (or open a fresh spec/design conversation for the part that needs one) so a future `scope-and-code` pass has a workable brief, then `lc done STEP rescoped` - routes back into `scope-and-code` for another attempt on the same item, keeping its history.
   - **Abandon** - the work should not be built as scoped - `lc done ITEM abandoned`, the item-level close, which also closes this step; do not additionally run the `rescoped` outcome above.
