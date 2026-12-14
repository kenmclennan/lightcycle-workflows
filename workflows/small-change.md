---
summary: brief to merged in one PR - no spec, no separate review stage, for changes too small to justify either
when-to-use: a change small and low-risk enough that a written spec and an agent review round would cost more than they'd ever catch
---

# Small-change

One item, one id, one phase, one PR. `scope-and-code` reads the brief straight off the item's own
description - no spec artifact, no spec PR - decides the approach, and writes the code. `done` when
the change is built; `too-big` when the brief turns out to need more than a single-PR, no-spec lane
can carry, which lands in the human's inbox at `review-scope` rather than being decided by the
agent. From there it is the same generic PR/CI machinery every other bundle here already has: open
a PR, watch CI, human reviews and merges, cleanup closes the item. `scope-and-code` is the only
stage that carries this pipeline's own subject matter; everything after it is unmodified reuse.
There is no agent code-review stage between `watch-ci` and `await-merge`: the changes this lane is
for are small enough to review at the PR gate itself, and `too-big` keeps them that way.

entry: scope-and-code

requires: repo

workspace: project

workspace:
  open-pr  project
  cleanup  project

phase:
  scope-and-code     change
  open-pr            change
  poll-ci            change
  watch-ci           change
  review-ci          change
  await-merge        change
  cleanup            change
  resolve-conflict   change
  handle-feedback    change
  review-scope       change
  review-not-needed  change
  review-conflict    change

display:
  scope-and-code     Coding
  open-pr            Opening PR
  poll-ci            Watching CI
  watch-ci           Reviewing CI result
  review-ci          CI needs a call
  await-merge        Review PR
  cleanup            Tidying up
  resolve-conflict   Resolving conflict
  review-conflict    Resolve conflict
  handle-feedback    Reading feedback
  review-scope       Rescope change
  review-not-needed  Confirm nothing is owed

edges:
  scope-and-code     done           open-pr           primary
  scope-and-code     too-big        review-scope
  scope-and-code     not-needed     review-not-needed
  open-pr            done           poll-ci           primary
  open-pr            conflicted     resolve-conflict
  poll-ci            conflicted     resolve-conflict
  watch-ci           conflicted     resolve-conflict
  poll-ci            succeeded      watch-ci
  poll-ci            failed         watch-ci
  watch-ci           done           await-merge       primary
  watch-ci           deferred       await-merge
  watch-ci           retried        poll-ci
  watch-ci           ci-failed      scope-and-code
  watch-ci           review-rework  scope-and-code
  await-merge        merged         cleanup
  cleanup            done
  await-merge        changes        scope-and-code
  await-merge        conflicted     resolve-conflict
  await-merge        gave-up        review-conflict
  await-merge        head-moved     poll-ci
  resolve-conflict   resolved       open-pr           primary
  resolve-conflict   escalate       review-conflict
  review-scope       rescoped       scope-and-code
  review-not-needed  sent-back      scope-and-code
  review-not-needed  confirmed
  review-ci          reviewed
  handle-feedback    done
  handle-feedback    rework
  review-conflict    resolved       open-pr           primary

hooks:
  pr_merge              await-merge  merged
  pr_close              await-merge  abandoned
  pr_feedback           await-merge  handle-feedback
  pr_feedback_route     handle-feedback  rework  changes
  pr_conflict           await-merge  conflicted
  pr_conflict_cap       await-merge  3
  pr_conflict_escalate  await-merge  gave-up
  pr_head_moved         await-merge  head-moved
  pr_conflict           poll-ci      conflicted
  pr_conflict           watch-ci     conflicted
  ci_success            poll-ci      succeeded
  ci_failure            poll-ci      failed
  ci_failed_cap         watch-ci     ci-failed  3  review-ci
  review_rounds_cap     watch-ci     review-rework  review-ci
  mention_token         await-merge  @lc

signals:
  open-pr           conflicts         ~conflict
  poll-ci           conflicts         ~conflict
  watch-ci          conflicts         ~conflict
  await-merge       conflicts         ~conflict
  watch-ci          review_rounds     review-rework
  watch-ci          resets            ci-failed
  watch-ci          resets            review-rework
  await-merge       resets            changes
  resolve-conflict  resolve_attempts  escalate

disposition:
  merged     completed
  abandoned  abandoned
  confirmed  completed
  done       completed
  reviewed   completed
  rework     completed
