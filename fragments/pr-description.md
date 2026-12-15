The `pr-description` output is the title and body of the code PR, written for a reviewer who knows nothing of lightcycle. It is one text: the first line is the title and everything after it is the body.

**Binding:**

```text
<title>

## Why

<one to three sentences>

## What changes

<behaviour>

## Testing

## Where to look

## Known limitations
```

- The five headings appear in this order. Leave out `Testing`, `Where to look` and `Known limitations`, heading and all, when there is nothing to say.
- The title names the specific outcome for the system or its users, not the code action. It follows the repo's prefix convention (such as `fix:`) when it has one, is plain text, and is not repeated in the body.
- `Why`: the problem, who or what it affects and the evidence, in one to three sentences.
- `What changes`: behaviour. Give one line on why this approach when there was a real alternative, and say what is deliberately left alone when a reviewer might expect it to change.
- `Testing`: only testing beyond the suite and CI, including anything to check by hand and the evidence of any live demonstration the spec requires.
- `Where to look`: where to start, what is risky and anything security-sensitive.
- `Known limitations`: only what the reviewer needs to judge the change.
- No pipeline detail: no driver, gates, specs, briefs, item ids, deferred findings, internal checks or trailers such as `Co-Authored-By`.
- Use plain language per ISO 24495-1 (relevant, findable, understandable, usable), in Markdown with no hard wrapping.
- No line of the body is a PR managed-block marker on its own, meaning an `<!-- lc:... -->` comment or its closing form.
- Never write a GitHub closing keyword (close, closes, closed, fix, fixes, fixed, resolve, resolves, resolved) before an issue or PR reference or an issue URL, in the title, the body or a commit message: `open-pr` refuses it and parks the step. Reference an issue as `Addresses owner/repo#N`, and name a superseded PR in plain words, for example "replaces the dependency bump in #N".
- Write it whole each time from `git diff BASE_REF...HEAD`, read after the last commit, so it matches the final change. Never append to an earlier description.
- Write it to a file made with `mktemp`, outside WORKSPACE (`open-pr` refuses a dirty worktree), then run `lc attach STEP pr-description --file <path> --replace` (a second plain attach on the same step is refused).
- A coder that squashes still squashes and pushes when a rework changes only the title or description, because `open-pr` replies to a PR request only once the head has moved.
