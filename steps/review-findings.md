---
presents: in:findings
detail: [in:findings, report]
---

# Review-findings (you + driver)

An audit step found things worth a human's attention and attached its digest as the `findings` artifact. The audit files nothing and edits nothing; this gate is where a human decides what, if anything, becomes work.

`review-findings` declares three outgoing outcomes, `done`, `filed` and `reviewed`, each a terminal declaration with no edge target. Closing this step while it is the item's only open one ends the item, which is what you want once the findings are dealt with.

1. Read the claim's `inputs.previous.report`, which summarises the findings, and `inputs.previous.outputs.findings`, the full digest. Read the digest, not only the summary.
2. Go through each finding with the human. For one that warrants work, file it yourself (`lc new item`) with the finding's own brief; the audit never does. A finding the human declines needs no action.
3. Close with the outcome that says what happened: `lc done STEP filed` when at least one follow-up item was filed from the findings; `lc done STEP reviewed` when the findings were read and none warranted action; `lc done STEP done` when a finding was handled some other way. All three end the item. The `--note` on `lc done` names each finding the human declined, by its number in the digest, with the reason; findings that share a reason share a sentence. Each decline stands in every later material audit, ratchet sweep or review-yield analysis until it is withdrawn (the retro audit does not read declines, since its batches have no previous item). To withdraw one, write `withdraw <id>` in this note, taking `<id>` from a digest's "declined at" line or the `declines` output. With no gate open, attach the newest `declines` output of that audit again without the entry, while no audit of that kind is running: `lc attach <that audit step> declines --file <path> --replace`.

The `--note` on `lc done` and any `--needs` or `--reason` text you park with are read by a human or the next agent. They follow the standard below.

@include plain-language
