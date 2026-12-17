#!/usr/bin/env python3
import json
import os
import re
import sys
import tempfile
from datetime import datetime

import gitproc

BODY_OPEN = "<!-- lc:body -->"
BODY_CLOSE = "<!-- /lc:body -->"
INTRO_OPEN = "<!-- lc:intro -->"
INTRO_CLOSE = "<!-- /lc:intro -->"
STATUS_OPEN = "<!-- lc:status -->"
STATUS_CLOSE = "<!-- /lc:status -->"
CODE_PHASES = ("code", "change")
MANAGED_MARKERS = (INTRO_OPEN, INTRO_CLOSE, BODY_OPEN, BODY_CLOSE, STATUS_OPEN, STATUS_CLOSE)
DESCRIPTION_RECOVERY = (
    "attach one to the step that built the change with lc attach <that step> pr-description "
    "--file <path> --replace, not to the item (an item record overrides every later rework), "
    "then set this step ready"
)
ROBOT = "\U0001F916"
CLOSING_REFERENCE = re.compile(
    r"\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)(?::\s*|\s+)"
    r"(?P<reference>(?:[\w.-]+/[\w.-]+)?#\d+|https?://github\.com/[\w.-]+/[\w.-]+/issues/\d+)(?!\w)",
    re.IGNORECASE,
)
ERE_ESCAPE_GREP = re.compile(r"grep[ \t][^`\n]*-[a-zA-Z]*E[^`\n]*\\+[bBwWsS]")
HUNK_HEADER = re.compile(r"^@@ -\S+ \+(\d+)")


class Fail(Exception):
    pass


def run(args, check=True, retry=True, stdin=None):
    try:
        proc = gitproc.run(args, retry=retry, stdin=stdin)
    except gitproc.GitTimeout as error:
        raise Fail(f"{error.cmd} timed out after {error.limit}s ({error.attempts} attempts)")
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise Fail(f"{' '.join(args)} failed ({proc.returncode}): {detail}")
    return proc


def git(*args, check=True):
    return run(["git", *args], check=check).stdout.strip()


def gh_json(path, *flags):
    out = run(["gh", "api", *flags, path]).stdout
    decoder = json.JSONDecoder()
    merged, pos = [], 0
    text = out.strip()
    if not text:
        return []
    while pos < len(text):
        value, end = decoder.raw_decode(text, pos)
        merged.extend(value) if isinstance(value, list) else merged.append(value)
        pos = end
        while pos < len(text) and text[pos].isspace():
            pos += 1
    return merged


def gh_write(path, fields, method=None):
    args = ["gh", "api"]
    if method:
        args += ["-X", method]
    args.append(path)
    tmp = []
    try:
        for key, value in fields.items():
            if key == "body":
                with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as handle:
                    handle.write(value)
                tmp.append(handle.name)
                args += ["-F", f"body=@{handle.name}"]
            else:
                args += ["-f", f"{key}={value}"]
        return json.loads(run(args, retry=False).stdout or "{}")
    finally:
        for name in tmp:
            os.unlink(name)


def gh_graphql(query, **variables):
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        if isinstance(value, int):
            args += ["-F", f"{key}={value}"]
        else:
            args += ["-f", f"{key}={value}"]
    return json.loads(run(args, retry=False).stdout or "{}")


def owner_repo():
    url = git("remote", "get-url", "origin")
    match = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?/?$", url)
    if not match:
        raise Fail(f"cannot read owner and repo from remote {url}")
    return match.group(1), match.group(2)


def find_pr(owner, repo, branch):
    pulls = gh_json(f"repos/{owner}/{repo}/pulls?head={owner}:{branch}&state=open")
    return pulls[0] if pulls else None


def dirty_paths():
    dirty = run(["git", "status", "--porcelain"]).stdout
    return ", ".join(line[3:] for line in dirty.splitlines())


def fold_digest(item):
    paths = [line[3:] for line in run(["git", "status", "--porcelain"]).stdout.splitlines()]
    if len(paths) != 1 or os.path.basename(paths[0]) != f"{item}-digest.md":
        return ""
    run(["git", "add", "--", paths[0]])
    run(["git", "commit", "--amend", "--no-edit"])
    return f"amended the uncommitted digest {paths[0]} into the spec commit"


def commit_key(commit):
    diff = run(["git", "diff-tree", "-p", "--full-index", commit]).stdout
    patch = run(["git", "patch-id", "--stable"], stdin=diff).stdout[:40]
    message = run(["git", "cat-file", "commit", commit]).stdout.partition("\n\n")[2]
    return (patch, message)


def commit_keys(revisions):
    return {commit_key(commit) for commit in git("rev-list", "--no-merges", revisions).split()}


def foreign_remote_commits(branch):
    if not git("rev-parse", "--verify", "-q", f"origin/{branch}", check=False):
        return []
    held = set()
    for tip in sorted(set(git("reflog", "show", "--format=%H", branch, check=False).split())):
        fork = git("merge-base", tip, "origin/HEAD", check=False)
        if fork:
            held |= commit_keys(f"{fork}..{tip}")
    fork = git("merge-base", f"origin/{branch}", "origin/HEAD", check=False)
    if not fork:
        return []
    commits = git("rev-list", "--no-merges", f"{fork}..origin/{branch}").split()
    return [commit for commit in commits if commit_key(commit) not in held]


def refuse_foreign_remote_commits(branch):
    foreign = foreign_remote_commits(branch)
    if not foreign:
        return
    listed = "; ".join(f"{commit[:7]} {git('log', '-1', '--format=%s', commit)}" for commit in foreign)
    raise Fail(
        f"local {branch} is at {git('rev-parse', 'HEAD')}, origin/{branch} is at "
        f"{git('rev-parse', f'origin/{branch}')}, which holds commits the local branch has never held "
        f"({listed}); bring them in with git cherry-pick, or push over them yourself, then re-run"
    )


def sync_to_remote(branch):
    remote = git("rev-parse", "--verify", "-q", f"origin/{branch}", check=False)
    if not remote:
        return ""
    local = git("rev-parse", "HEAD")
    if remote == local:
        return ""
    if commit_keys(f"origin/{branch}..HEAD") - commit_keys(f"HEAD..origin/{branch}"):
        return ""
    paths = dirty_paths()
    if paths:
        raise Fail(
            f"local {branch} is at {local}, origin/{branch} is at {remote}, "
            f"and the worktree has uncommitted changes in {paths}; commit or discard them, then re-run"
        )
    git("reset", "--hard", f"origin/{branch}")
    return f"reset local {local} to remote {remote}"


def quote_block(quote, stage):
    if not quote:
        return ""
    quote = CLOSING_REFERENCE.sub(r"Addresses \g<reference>", quote)
    return f"\n\n## Closing note from {stage}\n\n{quote}"


def managed_block(quote, stage, description=None, tickets=""):
    if description:
        body = description[1]
        if tickets:
            body = f"{body}\n\n{tickets}"
        return f"\n{body}\n"
    message = git("log", "-1", "--format=%B").rstrip()
    return f"\n{escape_markers(message + quote_block(quote, stage))}\n"


class Context:
    def __init__(self, quote, stage, code, description=None):
        self.description = description
        self.tickets = ""
        self.quote = quote
        self.stage = stage
        self.code = code


def render_body_block(inner, ctx):
    return managed_block(ctx.quote, ctx.stage, ctx.description, ctx.tickets)


def one_line(value):
    return " ".join(value.split())


def render_retired_block(inner, ctx):
    return None


def always(ctx):
    return True


def on_code_phase(ctx):
    return ctx.code


BLOCKS = (
    ("intro", INTRO_OPEN, INTRO_CLOSE, render_retired_block, None, on_code_phase),
    ("body", BODY_OPEN, BODY_CLOSE, render_body_block, None, always),
    ("status", STATUS_OPEN, STATUS_CLOSE, render_retired_block, (BODY_OPEN, BODY_CLOSE), always),
)


def escape_title(title):
    return title.replace("[", "\\[").replace("]", "\\]")


def parse_jira(value):
    parts = one_line(value or "").split(" ", 1)
    url = parts[0]
    title = parts[1].strip() if len(parts) > 1 else ""
    if not (url.startswith("http://") or url.startswith("https://")) or not title:
        return None
    return url, title


def last_entries(step, name):
    latest = {}
    for entry in (step.get("inputs") or {}).get("item") or []:
        if entry.get("name") == name:
            latest[entry.get("label") or ""] = entry.get("value") or ""
    return latest


def ticket_lines(step, owner, repo, notes):
    lines = []
    for label, field in (("", "Ticket"), ("parent", "Parent")):
        entries = last_entries(step, "jira")
        if label not in entries:
            continue
        parsed = parse_jira(entries[label])
        if parsed is None:
            notes.append(f"jira artifact{' (' + label + ')' if label else ''} ignored: expected '<url> <title>'")
            continue
        lines.append((field, parsed))
    if lines:
        try:
            setting = (gh_json(f"repos/{owner}/{repo}") or [{}])[0].get("squash_merge_commit_message")
        except (Fail, ValueError, LookupError, AttributeError):
            setting = None
        if setting is None:
            notes.append("ticket link left out: the repo's squash commit message setting could not be read")
        elif setting == "PR_BODY":
            notes.append(
                "ticket link left out: this repo builds its squash commit message from the PR description"
            )
        else:
            return "\n".join(f"{field}: [{escape_title(title)}]({url})" for field, (url, title) in lines)
    return ""


def marker_line(marker):
    return re.compile(r"^[ \t\r]*(" + re.escape(marker) + r")[ \t\r]*$", re.MULTILINE)


def escape_markers(text):
    for marker in (BODY_OPEN, BODY_CLOSE):
        text = marker_line(marker).sub(lambda m: m.group(0).replace(marker, "\\" + marker), text)
    return text


def find_marker(body, marker, start=0):
    match = marker_line(marker).search(body, start)
    return match.start(1) if match else -1


def read_description(step):
    value = last_entries(step, "pr-description").get("", "").strip()
    title, _, body = value.partition("\n")
    title, body = title.strip(), body.strip()
    if not title or not body:
        raise Fail(f"no usable pr-description (a title line, then a body): {DESCRIPTION_RECOVERY}")
    for marker in MANAGED_MARKERS:
        if find_marker(body, marker) != -1:
            raise Fail(f"pr-description holds the marker line {marker}: {DESCRIPTION_RECOVERY}")
    return title, body


def block_span(body, open_marker, close_marker, search_from=0):
    start = find_marker(body, open_marker, search_from)
    if start == -1:
        return None, find_marker(body, close_marker, search_from) != -1
    end = find_marker(body, close_marker, start + len(open_marker))
    if end == -1:
        return None, True
    return (start, end), False


def apply_blocks(body, ctx):
    skipped = []
    for name, open_marker, close_marker, render, after, enabled in BLOCKS:
        if not enabled(ctx):
            continue
        search_from = block_span(body, *after)[0][1] if after else 0
        span, broken = block_span(body, open_marker, close_marker, search_from)
        if broken:
            skipped.append(name)
            continue
        if not span:
            continue
        start, end = span
        new_inner = render(body[start + len(open_marker):end], ctx)
        if new_inner is None:
            stop = end + len(close_marker)
            if body[stop:stop + 1] == "\n":
                stop += 1
            body = body[:start] + body[stop:]
        else:
            body = body[:start] + open_marker + new_inner + body[end:]
    return body, skipped


def new_body(item, ctx):
    return f"<!-- lc:item={item} -->\n{BODY_OPEN}{render_body_block(None, ctx)}{BODY_CLOSE}"


def resync_body(body, item, ctx):
    span, broken = block_span(body, BODY_OPEN, BODY_CLOSE)
    if broken:
        return None, ["body"]
    if span is None:
        return None, []
    if find_marker(body, f"<!-- lc:item={item} -->") == -1:
        start = span[0]
        intro, _ = block_span(body, INTRO_OPEN, INTRO_CLOSE)
        if intro and intro[0] < start:
            start = intro[0]
        body = body[:start] + f"<!-- lc:item={item} -->\n" + body[start:]
    return apply_blocks(body, ctx)


def pr_title(ctx):
    if ctx.description:
        return ctx.description[0]
    return git("log", "-1", "--format=%s")


def resync_existing(pr, owner, repo, item, ctx):
    num = pr["number"]
    path = f"repos/{owner}/{repo}/pulls/{num}"
    current = gh_json(path)[0]
    fields = {}
    current_body = current.get("body") or ""
    updated, skipped = resync_body(current_body, item, ctx)
    if updated is not None and updated != current_body:
        fields["body"] = updated
    title = pr_title(ctx)
    if title != current.get("title"):
        fields["title"] = title
    if fields:
        gh_write(path, fields, method="PATCH")
    return skipped


def base_ref():
    git("remote", "set-head", "origin", "--auto", check=False)
    proc = run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], check=False)
    ref = proc.stdout.strip()
    if proc.returncode != 0 or not ref:
        detail = (proc.stderr or proc.stdout).strip()
        raise Fail(f"cannot resolve the default branch of origin: {detail}")
    return ref


def base_branch():
    return base_ref().split("/", 1)[1]


def create_pr(owner, repo, branch, item, ctx):
    title = pr_title(ctx)
    fields = {
        "title": title,
        "body": new_body(item, ctx),
        "head": branch,
        "base": base_branch(),
    }
    try:
        created = gh_write(f"repos/{owner}/{repo}/pulls", fields)
        return created["html_url"]
    except (Fail, KeyError) as error:
        again = find_pr(owner, repo, branch)
        if again:
            return again["html_url"]
        raise Fail(f"creating the PR failed and no PR exists for {branch}: {error}")


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def authenticated_login():
    try:
        login = gh_json("user")[0]["login"]
    except (Fail, ValueError, LookupError):
        return None
    return (login or "").casefold() or None


def thread_is_ours(comment, review_comments, login):
    if not login:
        return False
    root = comment
    if comment.get("in_reply_to_id"):
        root = next((c for c in review_comments if c.get("id") == comment["in_reply_to_id"]), None)
    if root is None:
        return False
    author = (root.get("user") or {}).get("login") or ""
    return author.casefold() == login


REACTIONS = {"+1": "THUMBS_UP", "eyes": "EYES"}
REACTION_MUTATION = (
    "mutation($subject: ID!, $content: ReactionContent!) "
    "{ addReaction(input: {subjectId: $subject, content: $content}) { reaction { content } } }"
)
THREADS_QUERY = (
    "query($owner: String!, $repo: String!, $num: Int!) { repository(owner: $owner, name: $repo) "
    "{ pullRequest(number: $num) { reviewThreads(first: 100) { pageInfo { hasNextPage } "
    "nodes { id comments(first: 100) { nodes { databaseId } } } } } } }"
)
RESOLVE_MUTATION = (
    "mutation($thread: ID!) { resolveReviewThread(input: {threadId: $thread}) "
    "{ thread { id isResolved } } }"
)


def react(owner, repo, kind, cid, content, node_id=None):
    base = f"repos/{owner}/{repo}"
    if kind == "mention":
        gh_write(f"{base}/issues/comments/{cid}/reactions", {"content": content})
    elif kind == "inline":
        gh_write(f"{base}/pulls/comments/{cid}/reactions", {"content": content})
    else:
        if not node_id:
            raise Fail(f"review {cid} has no node_id to react on")
        gh_graphql(REACTION_MUTATION, subject=node_id, content=REACTIONS[content])


def resolve_thread(owner, repo, num, comment_id):
    data = gh_graphql(THREADS_QUERY, owner=owner, repo=repo, num=num)
    pull = ((data.get("data") or {}).get("repository") or {}).get("pullRequest") or {}
    threads = pull.get("reviewThreads") or {}
    for thread in threads.get("nodes") or []:
        ids = [c.get("databaseId") for c in (thread.get("comments") or {}).get("nodes") or []]
        if comment_id in ids:
            gh_graphql(RESOLVE_MUTATION, thread=thread["id"])
            return None
    if (threads.get("pageInfo") or {}).get("hasNextPage"):
        return f"thread for comment {comment_id} not resolved: the PR has more than 100 threads"
    return f"thread for comment {comment_id} not found, so it was not resolved"


def latest_records(step, name):
    latest = {}
    for entry in (step.get("inputs") or {}).get("item") or []:
        if entry.get("name") == name and entry.get("label"):
            latest[entry["label"]] = entry.get("value") or ""
    return latest


def parse_decision(value):
    try:
        parsed = json.loads(value)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def attempt(issues, label, call, *args):
    try:
        return call(*args)
    except (Fail, ValueError, KeyError) as error:
        issues.append(f"{label} failed: {error}")
        return None


def split_by_delivery(eligible, step):
    requests = [
        entry
        for entry in (step.get("inputs") or {}).get("item", [])
        if entry.get("name") == "feedback-request"
    ]
    shown = {}

    def show(step_id):
        if step_id not in shown:
            shown[step_id] = json.loads(run(["lc", "show", step_id]).stdout)
        return shown[step_id]

    delivered, undelivered = [], []
    for key, kind, cid in eligible:
        holders = [
            version.get("step")
            for entry in requests
            if entry.get("label") == key
            for version in (entry, *(entry.get("history") or []))
        ]
        reworked = [show(holder) for holder in holders if holder and show(holder).get("outcome") == "rework"]
        if any(holder.get("phase") == step.get("phase") for holder in reworked):
            delivered.append((key, kind, cid))
        elif not reworked:
            undelivered.append(key)
    return delivered, undelivered


def close_rework_loop(owner, repo, num, item, step):
    base = f"repos/{owner}/{repo}"
    decisions = latest_records(step, "feedback-decision")
    completed = latest_records(step, "feedback-completed")
    sha = git("rev-parse", "HEAD")
    short = sha[:7]
    subject = git("log", "-1", "--format=%s")
    eligible = []
    for key, value in decisions.items():
        decision = parse_decision(value)
        if decision.get("decision") != "rework" or key in completed:
            continue
        if decision.get("sha") == sha:
            continue
        kind, _, cid = key.partition(":")
        if kind not in ("inline", "review", "mention") or not cid.isdigit():
            continue
        eligible.append((key, kind, int(cid)))
    done, reacted, issues = 0, 0, []
    eligible, undelivered = split_by_delivery(eligible, step)
    if not eligible:
        if undelivered:
            issues.append(undelivered_note(undelivered))
        return done, reacted, issues
    lists = {}

    def listing(name):
        if name not in lists:
            lists[name] = gh_json(f"{base}/{name}", "--paginate")
        return lists[name]

    login = None
    login_read = False
    for key, kind, cid in eligible:
        if kind == "inline":
            if not login_read:
                login, login_read = authenticated_login(), True
            comments = listing(f"pulls/{num}/comments")
            comment = next((c for c in comments if c.get("id") == cid), None)
            in_thread = comment is not None and thread_is_ours(comment, comments, login)
            link = ""
            if not in_thread and comment is not None and comment.get("html_url"):
                link = f"In reply to {comment['html_url']}\n"
            if in_thread:
                root_id = comment.get("in_reply_to_id") or cid
                pool = [c for c in comments if c.get("id") == root_id or c.get("in_reply_to_id") == root_id]
            else:
                pool = listing(f"issues/{num}/comments")
            already = bool(login) and any(
                ((c.get("user") or {}).get("login") or "").casefold() == login
                and f"Done in {short}" in (c.get("body") or "")
                and (not link or link.strip() in (c.get("body") or ""))
                for c in pool
            )
            if not already:
                reply = f"{ROBOT} <!-- lc -->\n{link}Done in {short}: {subject}."
                if in_thread:
                    gh_write(f"{base}/pulls/{num}/comments/{cid}/replies", {"body": reply})
                else:
                    gh_write(f"{base}/issues/{num}/comments", {"body": reply})
            if in_thread:
                problem = attempt(issues, f"resolving {key}", resolve_thread, owner, repo, num, cid)
                if problem:
                    issues.append(problem)
        node_id = None
        if kind == "review":
            review = next((r for r in listing(f"pulls/{num}/reviews") if r.get("id") == cid), {})
            node_id = review.get("node_id")
        before = len(issues)
        attempt(issues, f"reaction on {key}", react, owner, repo, kind, cid, "+1", node_id)
        if len(issues) == before:
            reacted += 1
        run(["lc", "attach", item, "feedback-completed", "--label", key, sha])
        done += 1
    if undelivered:
        issues.append(undelivered_note(undelivered))
    return done, reacted, issues


def undelivered_note(keys):
    return f"no completion reply for {', '.join(keys)}: no feedback step delivered the request"


def refuse_merge_commits(base):
    merges = git("rev-list", "--merges", f"{base}..HEAD", check=False).split()
    if merges:
        raise Fail(
            f"HEAD holds merge commit(s) {', '.join(merges)} ahead of {base}; a rebase would drop "
            "them and leave nothing to open a PR from. The squash most likely amended an upstream "
            "commit. Find the pre-amend commit with `git reflog`, run `git reset --keep <sha>` to "
            "it, then re-run."
        )


def refuse_base_subject_repeat(base):
    commits = git("rev-list", f"{base}..HEAD", check=False).split()
    if len(commits) != 1:
        return
    subject = git("log", "-1", "--format=%s", commits[0])
    lines = git("log", base, "--fixed-strings", f"--grep={subject}", "--format=%H %s").splitlines()
    parent = git("rev-parse", f"{commits[0]}^", check=False)
    twins = [
        line.split(" ", 1)[0]
        for line in lines
        if line.split(" ", 1)[1:] == [subject]
        and git("rev-parse", f"{line.split(' ', 1)[0]}^", check=False) == parent
    ]
    if twins:
        raise Fail(
            f"the branch's one commit {commits[0]} has the subject {subject!r}, which commit "
            f"{twins[0]} already has on {base}; the squash most likely amended an upstream commit "
            "and carries its old message. Find the pre-amend commit with `git reflog`, run "
            "`git reset --keep <sha>` to it, then re-run."
        )


def refuse_closing_keywords(base):
    found = []
    for record in git("log", "-z", "--format=%H%n%B", f"{base}..HEAD").split("\0"):
        sha, _, message = record.partition("\n")
        found += [f"{sha} has {one_line(m.group(0))!r}" for m in CLOSING_REFERENCE.finditer(message)]
    if found:
        raise Fail(
            f"commit message(s) ahead of {base} hold a GitHub closing keyword, which would close "
            f"the issue on merge: {'; '.join(found)}. Reword each as `Addresses owner/repo#N`, "
            "then re-run."
        )


def refuse_ere_escapes_in_markdown(base):
    found = []
    path, line = None, 0
    for row in git("diff", "-U0", "--no-color", f"{base}...HEAD", "--", "*.md").splitlines():
        if row.startswith("+++ "):
            path = row[6:] if row.startswith("+++ b/") else None
        elif row.startswith("@@"):
            m = HUNK_HEADER.match(row)
            line = int(m.group(1)) if m else 0
        elif row.startswith("+") and path:
            if ERE_ESCAPE_GREP.search(row[1:]):
                found.append(f"{path}:{line}")
            line += 1
    if found:
        raise Fail(
            "added Markdown lines pass \\b, \\w or \\s to `grep -E` or `git grep -E`, which macOS "
            f"treats as literal letters so the check matches nothing: {'; '.join(found)}. Use `-w` "
            "for a whole word, or a POSIX class such as `[[:space:]]` or `[[:alnum:]_]`, then re-run."
        )


def refuse_closing_text(ctx):
    if not ctx.description:
        return
    title, body = ctx.description
    places = (("title", title), ("body", f"{body}\n\n{ctx.tickets}"))
    found = [
        f"{where} has {one_line(m.group(0))!r}"
        for where, text in places
        for m in CLOSING_REFERENCE.finditer(text)
    ]
    if found:
        raise Fail(
            "the PR text holds a GitHub closing keyword, which would close the issue on merge: "
            f"{'; '.join(found)}. Reword each as `Addresses owner/repo#N` in a new pr-description: "
            f"{DESCRIPTION_RECOVERY}"
        )


def rebase_onto_base(valid_outcomes):
    git("fetch", "origin")
    base = base_ref()
    refuse_merge_commits(base)
    proc = run(["git", "rebase", base], check=False)
    if proc.returncode == 0:
        return None
    paths = git("diff", "--name-only", "--diff-filter=U", check=False).split()
    run(["git", "rebase", "--abort"], check=False)
    if not paths:
        detail = (proc.stderr or proc.stdout).strip()
        raise Fail(f"git rebase {base} failed with no conflicted paths: {detail}")
    if "conflicted" in valid_outcomes:
        return {"outcome": "conflicted", "note": f"rebase conflicts in {', '.join(paths)}"}
    raise Fail(
        f"rebase onto {base} conflicts in {', '.join(paths)}; this stage has no conflicted outcome"
    )


def abort_stale_rebase():
    for name in ("rebase-merge", "rebase-apply"):
        if os.path.exists(git("rev-parse", "--git-path", name)):
            run(["git", "rebase", "--abort"], check=False)
            return


def main():
    step_id = os.environ["LC_STEP"]
    step = json.loads(run(["lc", "show", step_id]).stdout)
    item = step["item"]
    previous = (step.get("inputs") or {}).get("previous") or {}
    quote = previous.get("report") or ""
    stage = previous.get("stage") or ""
    code = step.get("phase") in CODE_PHASES
    valid = step.get("valid_outcomes") or []
    recorded = next(
        (
            r.get("pr")
            for r in reversed(step.get("runs", []))
            if r.get("pass") == step.get("pass") and r.get("phase") == step.get("phase")
        ),
        None,
    )

    ctx = Context(quote, stage, code, read_description(step) if code else None)

    notes = []
    abort_stale_rebase()
    branch = git("branch", "--show-current")
    if not branch:
        raise Fail("the worktree is not on a branch")
    owner, repo = owner_repo()
    git("fetch", "origin")
    notes.append(sync_to_remote(branch))
    folded = fold_digest(item)
    if folded:
        print(folded, file=sys.stderr)
        notes.append(folded)
    paths = dirty_paths()
    if paths:
        raise Fail(
            f"the worktree has uncommitted changes in {paths}; commit or discard them, then re-run"
        )

    base = base_ref()
    refuse_base_subject_repeat(base)
    refuse_closing_keywords(base)
    refuse_ere_escapes_in_markdown(base)

    if code:
        ctx.tickets = ticket_lines(step, owner, repo, notes)
    refuse_closing_text(ctx)

    existing = find_pr(owner, repo, branch)
    if existing:
        refuse_foreign_remote_commits(branch)
        git("push", "--force-with-lease", "-u", "origin", branch)
        skipped = resync_existing(existing, owner, repo, item, ctx)
        notes.extend(f"managed block {name} skipped: its markers are unpaired" for name in skipped)
        url, num = existing["html_url"], existing["number"]
        if recorded != url:
            run(["lc", "attach", item, "pr", url])
    else:
        if recorded:
            raise Fail(
                f"this phase run's recorded PR {recorded} does not match its worktree's branch "
                f"{branch} (the pulls lookup for {branch} found nothing); resolve the divergence "
                "before opening or reusing a PR for this phase"
            )
        conflict = rebase_onto_base(valid)
        if conflict:
            return conflict
        refuse_foreign_remote_commits(branch)
        git("push", "--force-with-lease", "-u", "origin", branch)
        url = create_pr(owner, repo, branch, item, ctx)
        num = int(url.rstrip("/").rsplit("/", 1)[-1])
        run(["lc", "attach", item, "pr", url])

    completed, reacted, issues = close_rework_loop(owner, repo, num, item, step)
    notes.append(f"PR {url}")
    if completed:
        notes.append(f"posted {completed} completion repl{'y' if completed == 1 else 'ies'}")
        notes.append(f"reacted {reacted}")
    notes.extend(issues)
    return {"outcome": "done", "note": "; ".join(n for n in notes if n)}


if __name__ == "__main__":
    try:
        result = main()
    except Fail as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(result))
