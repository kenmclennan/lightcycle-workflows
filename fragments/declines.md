## Standing declines

A finding the operator declines stays declined in every later run until it is withdrawn. The `declines` output carries this as one JSON object: `{"open": ["<item id>"], "declines": [{"id": "<item id>#<finding number>", "subject": "...", "reason": "...", "evidence": "..."}]}`. `open` lists earlier items whose gate note has not been read yet.

**Build it** as soon as you have claimed, before judging anything.

- **Carried state.** Start at the item the description's `previous:` line names and run `lc show <item>`. If its outputs hold `declines`, that is the carried state. Otherwise follow the `previous:` line in that item's description, visiting at most 10 items in all, and say in the digest when you stop at that limit. With `none`, no `previous:` line, or no `declines` in those items, start from `{"open": [], "declines": []}`.
- **Items to read.** Every item visited above and every id in the carried `open`, each once, lowest item number first.
- **Read each.** Run `lc show <item>`. If it has a `review-findings` step that is done, run `lc show <that step>`, apply its `.report` (the gate's closing note) and drop the id from `open`. Otherwise keep the id in `open` while the item's state is not `done`, and drop it once it is.
- **Apply a note.** For each finding the note declines, add an entry: the id is the item and the finding's number in that item's `findings` output, the subject and evidence come from that output, and the reason comes from the note. It replaces any entry with the same subject. For each finding the note records as filed or otherwise handled, remove any entry with the same subject. For `withdraw <id>`, remove that entry, and name an id no entry has in your closing note.
- **Attach it** on every run, whatever the outcome: write the object to a file outside any repository and run `lc attach STEP declines --file <path>`.

If an `lc show` here fails, or a `declines` value is not that object, do not start from empty: run `lc set STEP --state waiting --needs "the standing declines could not be read from <item>" --reason "<the error or the value>"` and EXIT.

**Use it** while judging. A finding whose subject matches an entry is not raised: where this run would have raised it, the digest carries one line, "declined at `<id>`, reason unchanged". Raise it only when its evidence has changed from the entry's `evidence` in a way the digest names, or a condition the entry's `reason` sets for raising it again is met; the finding then names the `<id>`.
