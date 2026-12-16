---
summary: agreed spec and plan to merged - a planner scopes each pass, a coder builds it and a reviewer checks it, then one code PR, full CI, a spec PR when the build changed the spec, a final review and a human merge
when-to-use: a large, complex change whose specify spec and plan are already agreed, where the delivery must adjust to what the code turns up
---

# Large-change

One item, one id, one code PR, plus a spec PR when the build changed the spec. The item's spec and plan were written and agreed with the
specify skill and merged to the specs repo, and the driver attaches both to the item before it is
activated. A planner owns delivery: each run reads the spec, the plan and the branch, then scopes
the next pass, declares the work complete, or parks with a question. The build's feature files are
the live scenarios: the planner may add one, or change one in a minor way, to close a gap, and
records each change. It asks the human before resolving an ambiguity, removing or significantly
changing a scenario, or changing a requirement's text. A coder builds to the scope and commits locally, and a checkpoint reviewer reads that
pass's diff: a rejection goes back to the coder, anything else goes to the planner. Nothing is
pushed until the planner declares the work complete. Then the code PR opens and CI runs. Once CI
passes, the recorded spec changes are written into the item's spec on a spec PR, which the human
merges first; with no record there is no spec PR. A final reviewer then reads the whole change
against the spec and a human decides the merge. A CI failure, a change request on either PR and a
rejection from the final review all go back to the planner.

entry: planner

requires: repo spec plan

workspace: project

workspace:
  code-open-pr          project
  cleanup               project
  spec-amender          specs
  spec-open-pr          specs
  spec-await-merge      specs
  spec-handle-feedback  specs

phase:
  planner               code
  coder                 code
  checkpoint-reviewer   code
  code-open-pr          code
  poll-ci               code
  watch-ci              code
  review-ci             code
  final-reviewer        code
  code-await-merge      code
  code-handle-feedback  code
  resolve-conflict      code
  review-conflict       code
  cleanup               code
  spec-amender          spec
  spec-open-pr          spec
  spec-await-merge      spec
  spec-handle-feedback  spec

display:
  planner               Planning
  coder                 Writing code
  checkpoint-reviewer   Reviewing Checkpoint
  code-open-pr          Opening code PR
  poll-ci               Watching CI
  watch-ci              Reviewing CI result
  review-ci             CI needs a call
  final-reviewer        Final review
  code-await-merge      Review PR
  code-handle-feedback  Reading feedback
  resolve-conflict      Resolving conflict
  review-conflict       Resolve conflict
  cleanup               Tidying up
  spec-amender          Amending spec
  spec-open-pr          Opening spec PR
  spec-await-merge      Review spec
  spec-handle-feedback  Reading feedback

run-count:
  planner              planner scoped
  coder                planner scoped
  checkpoint-reviewer  planner scoped

nodes:
  code-open-pr          open-pr
  code-await-merge      await-merge
  code-handle-feedback  handle-feedback
  spec-open-pr          open-pr
  spec-await-merge      await-merge
  spec-handle-feedback  handle-feedback

edges:
  planner               scoped         coder                primary
  planner               complete       code-open-pr
  coder                 done           checkpoint-reviewer  primary
  coder                 stuck          planner
  coder                 test-gap       planner
  checkpoint-reviewer   accepted       planner
  checkpoint-reviewer   rejected       coder
  checkpoint-reviewer   stuck          planner
  code-open-pr          done           poll-ci              primary
  code-open-pr          conflicted     resolve-conflict
  poll-ci               conflicted     resolve-conflict
  watch-ci              conflicted     resolve-conflict
  poll-ci               succeeded      watch-ci
  poll-ci               failed         watch-ci
  watch-ci              done           spec-amender         primary
  watch-ci              deferred       spec-amender
  watch-ci              retried        poll-ci
  watch-ci              ci-failed      planner
  watch-ci              review-rework  planner
  final-reviewer        done           code-await-merge     primary
  final-reviewer        rejected       planner
  code-await-merge      merged         cleanup
  cleanup               done
  code-await-merge      changes        planner
  code-await-merge      conflicted     resolve-conflict
  code-await-merge      gave-up        review-conflict
  code-await-merge      head-moved     poll-ci
  resolve-conflict      resolved       code-open-pr         primary
  resolve-conflict      escalate       review-conflict
  review-ci             reviewed
  code-handle-feedback  done
  code-handle-feedback  rework
  review-conflict       resolved       code-open-pr         primary
  spec-amender          unchanged      final-reviewer
  spec-amender          amended        spec-open-pr         primary
  spec-open-pr          done           spec-await-merge     primary
  spec-await-merge      changes        planner
  spec-await-merge      spec-merged    final-reviewer
  spec-await-merge      head-moved     spec-await-merge
  spec-handle-feedback  done
  spec-handle-feedback  rework

hooks:
  pr_merge              code-await-merge      merged
  pr_close              code-await-merge      abandoned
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
  review_rounds_cap     checkpoint-reviewer   rejected       planner
  mention_token         code-await-merge      /lc
  pr_merge              spec-await-merge      spec-merged
  pr_close              spec-await-merge      abandoned
  pr_feedback           spec-await-merge      spec-handle-feedback
  pr_feedback_route     spec-handle-feedback  rework  changes
  pr_head_moved         spec-await-merge      head-moved
  mention_token         spec-await-merge      /lc

signals:
  checkpoint-reviewer  review_rounds     rejected
  checkpoint-reviewer  resets            rejected
  final-reviewer       review_rounds     rejected
  final-reviewer       resets            rejected
  code-open-pr         conflicts         ~conflict
  poll-ci              conflicts         ~conflict
  watch-ci             conflicts         ~conflict
  code-await-merge     conflicts         ~conflict
  watch-ci             review_rounds     review-rework
  watch-ci             resets            ci-failed
  watch-ci             resets            review-rework
  code-await-merge     resets            changes
  spec-await-merge     resets            changes
  resolve-conflict     resolve_attempts  escalate

disposition:
  merged     completed
  abandoned  abandoned
  done       completed
  reviewed   completed
  rework     completed
