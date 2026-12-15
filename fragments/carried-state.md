## Carried state

A run that fails or is abandoned must not take its predecessor's state with it, so the step carries that state forward in its own JSON output, named `<output>` below. The step says what the object holds, how a run updates it and what an empty start is.

- **Read it** as soon as you have claimed, before judging anything. Walk the earlier items as set out in "Reading an earlier run's output" below, for the output `<output>`. An item that failed or was abandoned has no `<output>` and is passed over. With `none`, no `previous:` line, or no `<output>` in those items, the step says what to start from.
- **Update it** while judging, as the step says, from what this run read.
- **Prune** before you attach. An entry for something this run judged and the step's rule no longer supports is dropped, and the digest names each dropped key in one line. An entry for something this run could not judge (a repo not readable, a material not audited) is kept as it is: not seeing it is not the same as it being gone.
- **Attach** on every run, whatever outcome it closes with, before `lc done`: write the object to a file outside any repository and run `lc attach STEP <output> --file <path>`. Never pass `--internal`: an internal output is hidden from `lc show <item>`, which is how the next run reads it.

@include earlier-output

If an `lc show` here fails, or an `<output>` value is not the object the step describes, do not start from empty: run `lc set STEP --state waiting --needs "the carried <output> could not be read from <item>" --reason "<the error or the value>"` and EXIT.
