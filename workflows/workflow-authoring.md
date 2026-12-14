---
summary: workflow design to merged bundle - a co-designed brief becomes a workflow-design spec PR, then the same item builds and gates the bundle
when-to-use: building or updating a workflow bundle in this origin - a new workflow, an adaptation of an existing one, or a fork
---

# Workflow-authoring

One item, one id, spanning the whole arc: a brief from co-design becomes a formal workflow-design spec on a spec PR - a mermaid flowchart of the intended graph plus a description of each step, gate, and trigger - and once that PR merges the same item continues into the code build: author the bundle, open a code PR, watch CI, review, human merge. There is no workflow flip: the spec phase and the code phase are two positions of one workflow. `design-workflow`, `build-workflow`, and `review-workflow` carry the workflow-authoring craft (the design mermaid convention and grammar, the full grammar and hook catalog, the QA and agnostic-rule checklist) inline, so this bundle works from being pulled alone - no plugin, no target repo `CLAUDE.md`, no engine source. `open-pr` and `await-merge` each appear twice (once per PR) and stay generic PR/CI machinery, reused unchanged; the spec-phase steps take their worktree from the specs repo, the code phase from the target workflow-origin repo. The human review gate is the spec PR itself for the design, and the code PR - gated by `lc workflow check` and `lc workflow simulate`, never a test suite - for the bundle.

entry: design-workflow

requires: repo
provides: spec

workspace:
  design-workflow           specs
  spec-open-pr              specs
  spec-await-merge          specs
  spec-handle-feedback      specs
  nochange-open-pr          specs
  nochange-await-merge      specs
  nochange-handle-feedback  specs
  code-open-pr              project
  cleanup                   project

phase:
  design-workflow           spec
  spec-open-pr              spec
  spec-await-merge          spec
  spec-handle-feedback      spec
  nochange-open-pr          spec
  nochange-await-merge      spec
  nochange-handle-feedback  spec
  build-workflow            code
  code-open-pr              code
  poll-ci                   code
  watch-ci                  code
  review-workflow           code
  code-await-merge          code
  cleanup                   code
  resolve-conflict          code
  review-ci                 code
  code-handle-feedback      code
  review-conflict           code

display:
  design-workflow           Designing workflow
  spec-open-pr              Opening spec PR
  spec-await-merge          Review spec
  spec-handle-feedback      Reading feedback
  nochange-open-pr          Opening spec PR
  nochange-await-merge      Review spec (no change)
  nochange-handle-feedback  Reading feedback
  build-workflow            Building workflow
  code-open-pr              Opening code PR
  poll-ci                   Watching CI
  watch-ci                  Reviewing CI result
  review-workflow           Checking workflow
  code-await-merge          Review PR
  cleanup                   Tidying up
  resolve-conflict          Resolving conflict
  review-conflict           Resolve conflict
  review-ci                 CI needs a call
  code-handle-feedback      Reading feedback

nodes:
  spec-open-pr              open-pr
  spec-await-merge          await-merge
  spec-handle-feedback      handle-feedback
  nochange-open-pr          open-pr
  nochange-await-merge      await-merge
  nochange-handle-feedback  handle-feedback
  code-open-pr              open-pr
  code-await-merge          await-merge
  code-handle-feedback      handle-feedback

edges:
  design-workflow           done           spec-open-pr
  design-workflow           no-change      nochange-open-pr
  spec-open-pr              done           spec-await-merge
  nochange-open-pr          done           nochange-await-merge
  spec-await-merge          changes        design-workflow
  nochange-await-merge      changes        design-workflow
  nochange-await-merge      head-moved     nochange-await-merge
  spec-await-merge          spec-merged    build-workflow
  spec-await-merge          head-moved     spec-await-merge
  build-workflow            done           code-open-pr
  code-open-pr              done           poll-ci           primary
  code-open-pr              conflicted     resolve-conflict
  poll-ci                   conflicted     resolve-conflict
  watch-ci                  conflicted     resolve-conflict
  poll-ci                   succeeded      watch-ci
  poll-ci                   failed         watch-ci
  watch-ci                  done           review-workflow
  watch-ci                  deferred       review-workflow
  watch-ci                  retried        poll-ci
  watch-ci                  ci-failed      build-workflow
  watch-ci                  review-rework  build-workflow
  review-workflow           done           code-await-merge  primary
  review-workflow           rejected       build-workflow
  code-await-merge          merged         cleanup
  cleanup                   done
  code-await-merge          changes        build-workflow
  code-await-merge          conflicted     resolve-conflict
  code-await-merge          gave-up        review-conflict
  code-await-merge          head-moved     poll-ci
  resolve-conflict          resolved       code-open-pr      primary
  resolve-conflict          escalate       review-conflict
  review-ci                 reviewed
  spec-handle-feedback      done
  spec-handle-feedback      rework
  nochange-handle-feedback  done
  nochange-handle-feedback  rework
  code-handle-feedback      done
  code-handle-feedback      rework
  review-conflict           resolved       code-open-pr      primary

hooks:
  pr_merge              spec-await-merge      spec-merged
  pr_merge              nochange-await-merge  no-change-merged
  pr_merge              code-await-merge      merged
  pr_close              spec-await-merge      abandoned
  pr_close              nochange-await-merge  abandoned
  pr_close              code-await-merge      abandoned
  pr_feedback           spec-await-merge      spec-handle-feedback
  pr_feedback_route     spec-handle-feedback  rework  changes
  pr_head_moved         spec-await-merge      head-moved
  pr_feedback           nochange-await-merge  nochange-handle-feedback
  pr_feedback_route     nochange-handle-feedback  rework  changes
  pr_head_moved         nochange-await-merge  head-moved
  pr_feedback           code-await-merge      code-handle-feedback
  pr_feedback_route     code-handle-feedback  rework  changes
  pr_conflict           code-await-merge      conflicted
  pr_conflict_cap       code-await-merge      3
  pr_conflict_escalate  code-await-merge      gave-up
  pr_head_moved         code-await-merge      head-moved
  pr_conflict           poll-ci               conflicted
  pr_conflict           watch-ci              conflicted
  ci_success            poll-ci               succeeded
  ci_failure            poll-ci               failed
  ci_failed_cap         watch-ci              ci-failed      3  review-ci
  review_rounds_cap     watch-ci              review-rework  review-ci
  mention_token         spec-await-merge      @lc
  mention_token         nochange-await-merge  @lc
  mention_token         code-await-merge      @lc

signals:
  spec-await-merge      resets            changes
  nochange-await-merge  resets            changes
  review-workflow       review_rounds     rejected
  review-workflow       resets            rejected
  code-open-pr          conflicts         ~conflict
  poll-ci               conflicts         ~conflict
  watch-ci              conflicts         ~conflict
  code-await-merge      conflicts         ~conflict
  watch-ci              review_rounds     review-rework
  watch-ci              resets            ci-failed
  watch-ci              resets            review-rework
  code-await-merge      resets            changes
  resolve-conflict      resolve_attempts  escalate

disposition:
  merged            completed
  abandoned         abandoned
  no-change-merged  completed
  done              completed
  reviewed          completed
  rework            completed
