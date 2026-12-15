## Reading an earlier run's output

Start at the item the description's `previous:` line names and run `lc show <item>`. Take the `value` of the entry named for the output being read in its `.outputs.artifacts`. If it has none, follow the `previous:` line in that item's description, visiting at most 10 items in all, and say in the digest when you stop at that limit. A `workflow_error` field in the output is not a failure: the output is read from the item, not from its workflow version.
