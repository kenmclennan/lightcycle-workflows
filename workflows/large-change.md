---
summary: agreed spec and plan to merged - an agent loop builds each plan step one pass at a time, then one PR, one full CI run, an audit and a human spot-check
when-to-use: a large, complex change whose specify spec and plan are already agreed, built as one PR with full CI only once
---

# Large-change

One item, one id, one phase, one PR. The item's spec and plan were written and agreed with the
specify skill and merged to the specs repo before the item was activated; `load-plan` checks they
are agreed and starts the build. An agent loop builds each plan step one pass at a time, a pass
being one requirement the step names: `build-step` writes that requirement's acceptance test and
makes it pass, verified with targeted tests only, then commits and pushes it at once;
`review-step`, a fresh agent that reads only that pass's diff against the whole plan step, passes
it or rejects it back. Progress lives in the `build-ledger` output. A pass the plan cannot answer,
or one rejected again with nothing new, parks at `stuck-review`, where the driver rules or the
human amends the spec or plan and the build resumes. No PR exists until the last pass of the last
step passes, so no CI runs between passes. Then one PR opens and full CI runs once; a failure
becomes a fix step in the same loop. `finish-audit` reads the whole change against the spec, plan
and domain docs, and `finish-review` is the human's spot-check from a driver-written digest before
the merge.

entry: load-plan

requires: repo
provides: spec plan build-ledger

workspace: project

workspace:
  build-open-pr  project
  cleanup        project

phase:
  load-plan               code
  build-step              code
  review-step             code
  stuck-review            code
  build-open-pr           code
  poll-ci                 code
  watch-ci                code
  review-ci               code
  finish-audit            code
  finish-review           code
  finish-handle-feedback  code
  resolve-conflict        code
  review-conflict         code
  cleanup                 code

display:
  load-plan               Checking spec and plan
  build-step              Building a plan step
  review-step             Reviewing a plan step
  stuck-review            Build is stuck
  build-open-pr           Opening PR
  poll-ci                 Watching CI
  watch-ci                Reviewing CI result
  review-ci               CI needs a call
  finish-audit            Auditing the change
  finish-review           Spot-check the change
  finish-handle-feedback  Reading feedback
  resolve-conflict        Resolving conflict
  review-conflict         Resolve conflict
  cleanup                 Tidying up

nodes:
  build-open-pr           open-pr
  finish-handle-feedback  handle-feedback

edges:
  load-plan               done           build-step     primary
  build-step              done           review-step    primary
  build-step              stuck          stuck-review
  review-step             next           build-step
  review-step             rejected       build-step
  review-step             stuck          stuck-review
  review-step             complete       build-open-pr  primary
  stuck-review            ruled          build-step
  stuck-review            amended        load-plan
  stuck-review            abandoned
  build-open-pr           done           poll-ci        primary
  build-open-pr           conflicted     resolve-conflict
  poll-ci                 conflicted     resolve-conflict
  watch-ci                conflicted     resolve-conflict
  poll-ci                 succeeded      watch-ci
  poll-ci                 failed         watch-ci
  watch-ci                done           finish-audit   primary
  watch-ci                deferred       finish-audit
  watch-ci                retried        poll-ci
  watch-ci                ci-failed      build-step
  watch-ci                review-rework  build-step
  finish-audit            done           finish-review  primary
  finish-audit            defects        build-step
  finish-review           merged         cleanup
  cleanup                 done
  finish-review           changes        build-step
  finish-review           conflicted     resolve-conflict
  finish-review           gave-up        review-conflict
  finish-review           head-moved     poll-ci
  resolve-conflict        resolved       build-open-pr  primary
  resolve-conflict        escalate       review-conflict
  review-ci               reviewed
  finish-handle-feedback  done
  finish-handle-feedback  rework
  review-conflict         resolved       build-open-pr  primary

hooks:
  pr_merge              finish-review           merged
  pr_close              finish-review           abandoned
  pr_feedback           finish-review           finish-handle-feedback
  pr_feedback_route     finish-handle-feedback  rework  changes
  pr_conflict           finish-review           conflicted
  pr_conflict_cap       finish-review           3
  pr_conflict_escalate  finish-review           gave-up
  pr_head_moved         finish-review           head-moved
  pr_conflict           poll-ci                 conflicted
  pr_conflict           watch-ci                conflicted
  ci_success            poll-ci                 succeeded
  ci_failure            poll-ci                 failed
  ci_failed_cap         watch-ci                ci-failed      3  review-ci
  review_rounds_cap     watch-ci                review-rework  review-ci
  review_rounds_cap     review-step             rejected       stuck-review
  review_rounds_cap     finish-audit            defects        stuck-review
  mention_token         finish-review           /lc

signals:
  review-step       review_rounds     rejected
  review-step       resets            rejected
  build-open-pr     conflicts         ~conflict
  poll-ci           conflicts         ~conflict
  watch-ci          conflicts         ~conflict
  finish-review     conflicts         ~conflict
  watch-ci          review_rounds     review-rework
  watch-ci          resets            ci-failed
  watch-ci          resets            review-rework
  finish-audit      review_rounds     defects
  finish-review     resets            changes
  resolve-conflict  resolve_attempts  escalate

disposition:
  merged     completed
  abandoned  abandoned
  done       completed
  reviewed   completed
  rework     completed
