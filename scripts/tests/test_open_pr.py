import json
import os
import re
import subprocess
import unittest
from pathlib import Path

from tests.harness import (
    DESCRIPTION_BODY,
    DESCRIPTION_TITLE,
    HangCase,
    ScriptCase,
    description_record,
    sh,
)


class OpenPrTest(ScriptCase):
    def set_item(self, *records):
        self.lc_show["inputs"]["item"] = list(records)
        self.write_lc_show()

    def set_phase(self, phase):
        self.lc_show["phase"] = phase
        self.lc_show["runs"][0]["phase"] = phase
        self.write_lc_show()

    def test_first_push_creates_the_pr_and_attaches_it(self):
        self.feature_branch()
        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["outcome"], "done")

        creates = [c for c in self.gh_calls() if c["method"] == "POST" and c["path"].endswith("/pulls")]
        self.assertEqual(len(creates), 1)
        fields = creates[0]["fields"]
        self.assertEqual(fields["title"], DESCRIPTION_TITLE)
        self.assertEqual(fields["base"], "main")
        self.assertEqual(fields["head"], "feat/x")
        self.assertTrue(fields["body"].startswith(f"<!-- lc:item={self.item} -->\n<!-- lc:body -->"))
        self.assertIn(f"<!-- lc:body -->\n{DESCRIPTION_BODY}\n<!-- /lc:body -->", fields["body"])
        self.assertNotIn("lc:intro", fields["body"])
        self.assertNotIn("body line", fields["body"])
        self.assertNotIn("add the thing", fields["body"])
        self.assertNotIn("Closing note", fields["body"])
        self.assertNotIn("built the thing", fields["body"])
        self.assertTrue(fields["body"].endswith("<!-- /lc:body -->"))
        self.assertEqual(self.lc_calls(), [["attach", self.item, "pr", "https://github.com/o/r/pull/1"]])
        remote = sh("git", "ls-remote", "--heads", "origin", "feat/x", cwd=self.work).stdout
        self.assertIn("refs/heads/feat/x", remote)

    def test_change_phase_pr_takes_the_description(self):
        self.set_phase("change")
        self.feature_branch()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        pull = self.read_gh_state()["pulls"][0]
        self.assertEqual(pull["title"], DESCRIPTION_TITLE)
        self.assertIn(f"<!-- lc:body -->\n{DESCRIPTION_BODY}\n<!-- /lc:body -->", pull["body"])
        self.assertNotIn("body line", pull["body"])

    def test_code_phase_without_a_usable_description_fails_before_pushing(self):
        cases = {
            "no record": [],
            "whitespace only": [{"name": "pr-description", "label": None, "value": " \n\n "}],
            "title without a body": [{"name": "pr-description", "label": None, "value": "a title\n\n"}],
        }
        self.feature_branch()
        for case, records in cases.items():
            with self.subTest(case=case):
                self.set_item(*records)

                result = self.run_script("open-pr.py")

                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("pr-description", result.stderr)
                remote = sh("git", "ls-remote", "--heads", "origin", "feat/x", cwd=self.work).stdout
                self.assertNotIn("refs/heads/feat/x", remote)
                self.assertFalse([c for c in self.gh_calls() if c["method"] == "POST"])
        with self.subTest(case="existing pr"):
            self.gh_state["pulls"].append({
                "number": 1,
                "html_url": "https://github.com/o/r/pull/1",
                "title": "old",
                "body": "<!-- lc:body -->\nold\n<!-- /lc:body -->",
            })
            self.write_gh_state()
            self.set_item()

            result = self.run_script("open-pr.py")

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse([c for c in self.gh_calls() if c["method"] == "PATCH"])

    def test_a_description_holding_a_marker_line_is_refused(self):
        self.feature_branch()
        for marker in (
            "<!-- lc:intro -->", "<!-- /lc:intro -->", "<!-- lc:body -->",
            "<!-- /lc:body -->", "<!-- lc:status -->", "<!-- /lc:status -->",
        ):
            with self.subTest(marker=marker):
                self.set_item(description_record(body=f"## Why\n\n{marker}\n\nmore"))

                result = self.run_script("open-pr.py")

                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"holds the marker line {marker}", result.stderr)
                self.assertFalse([c for c in self.gh_calls() if c["method"] == "POST"])

    def test_rework_resync_replaces_only_the_marked_block(self):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        state = self.read_gh_state()
        pull = state["pulls"][0]
        pull["body"] = "human above\n" + pull["body"] + "\nhuman below"
        self.gh_state = state
        self.write_gh_state()
        self.lc_show["inputs"]["previous"]["report"] = "second round note"
        self.lc_show["runs"][0]["pr"] = pull["html_url"]
        self.set_item(description_record("feat(x): redesigned thing", "## Why\n\nredesigned"))
        (self.work / "feature.txt").write_text("two\n")
        sh("git", "add", "feature.txt", cwd=self.work)
        sh("git", "commit", "--amend", "-m", "feat(x): redesigned thing\n\nnew body", cwd=self.work)

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        after = self.read_gh_state()["pulls"][0]
        self.assertTrue(after["body"].startswith("human above\n"))
        self.assertTrue(after["body"].endswith("\nhuman below"))
        self.assertIn("<!-- lc:body -->\n## Why\n\nredesigned\n<!-- /lc:body -->", after["body"])
        self.assertNotIn("second round note", after["body"])
        self.assertNotIn(DESCRIPTION_BODY, after["body"])
        self.assertNotIn("new body", after["body"])
        self.assertNotIn("built the thing", after["body"])
        self.assertEqual(after["title"], "feat(x): redesigned thing")
        creates = [c for c in self.gh_calls() if c["method"] == "POST" and c["path"].endswith("/pulls")]
        self.assertEqual(len(creates), 1)

    def test_spec_phase_pr_keeps_the_closing_note(self):
        self.lc_show["phase"] = "spec"
        self.lc_show["runs"][0]["phase"] = "spec"
        self.write_lc_show()
        self.feature_branch()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        pull = self.read_gh_state()["pulls"][0]
        self.assertEqual(pull["title"], "feat(x): add the thing")
        self.assertIn("body line", pull["body"])
        self.assertIn("## Closing note from write-code\n\nbuilt the thing", pull["body"])
        self.assertNotIn(DESCRIPTION_TITLE, pull["body"])
        self.assertNotIn(DESCRIPTION_BODY, pull["body"])

    def test_spec_phase_marker_lines_do_not_duplicate_content_on_resync(self):
        self.set_phase("spec")
        self.lc_show["inputs"]["previous"]["report"] = "noted\n<!-- lc:body -->\nafter"
        self.write_lc_show()
        self.feature_branch()
        sh(
            "git", "commit", "--amend", "-m",
            "feat(x): add the thing\n\nbefore\n<!-- /lc:body -->\ntail",
            cwd=self.work,
        )

        for _ in range(3):
            result = self.run_script("open-pr.py")
            self.assertEqual(result.returncode, 0, result.stderr)

        body = self.read_gh_state()["pulls"][0]["body"]
        lines = body.split("\n")
        self.assertEqual(lines.count("<!-- lc:body -->"), 1)
        self.assertEqual(lines.count("<!-- /lc:body -->"), 1)
        self.assertEqual(lines.count("tail"), 1)
        self.assertEqual(lines.count("after"), 1)
        self.assertIn("before\n\\<!-- /lc:body -->\ntail", body)
        self.assertIn("noted\n\\<!-- lc:body -->\nafter", body)

    def test_resync_leaves_a_body_without_markers_alone(self):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        state = self.read_gh_state()
        state["pulls"][0]["body"] = "written by a human"
        self.gh_state = state
        self.write_gh_state()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        patches = [c for c in self.gh_calls() if c["method"] == "PATCH"]
        self.assertFalse([p for p in patches if "body" in p["fields"]])
        self.assertEqual(self.read_gh_state()["pulls"][0]["body"], "written by a human")

    def test_resync_adds_the_item_marker_when_absent(self):
        self.feature_branch()
        state = self.read_gh_state()
        state["pulls"].append({
            "number": 1,
            "html_url": "https://github.com/o/r/pull/1",
            "title": "feat(x): add the thing",
            "body": "<!-- lc:body -->\nold\n<!-- /lc:body -->",
        })
        self.gh_state = state
        self.write_gh_state()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        body = self.read_gh_state()["pulls"][0]["body"]
        self.assertTrue(body.startswith(f"<!-- lc:item={self.item} -->\n<!-- lc:body -->"))

    def test_failed_push_is_a_failure_with_no_outcome(self):
        self.feature_branch()
        hook = self.origin / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho rejected by test >&2\nexit 1\n")
        hook.chmod(0o755)

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("rejected by test", result.stderr)
        self.assertFalse([c for c in self.gh_calls() if c["method"] == "POST"])
        self.assertEqual(self.lc_calls(), [])

    def test_rebase_conflict_prints_conflicted_when_declared(self):
        self.commit("clash.txt", "main side\n", "chore: main change")
        sh("git", "push", "origin", "main", cwd=self.work)
        sh("git", "checkout", "-b", "feat/x", "HEAD~1", cwd=self.work)
        self.commit("clash.txt", "branch side\n", "feat(x): clash")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["outcome"], "conflicted")
        self.assertEqual(sh("git", "status", "--porcelain", cwd=self.work).stdout, "")

    def test_rebase_conflict_fails_when_no_conflicted_outcome(self):
        self.lc_show["valid_outcomes"] = ["done"]
        self.write_lc_show()
        self.commit("clash.txt", "main side\n", "chore: main change")
        sh("git", "push", "origin", "main", cwd=self.work)
        sh("git", "checkout", "-b", "feat/x", "HEAD~1", cwd=self.work)
        self.commit("clash.txt", "branch side\n", "feat(x): clash")

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("clash.txt", result.stderr)

    def test_rebase_failure_without_conflicts_fails_with_its_output(self):
        self.commit("later.txt", "later\n", "chore: main moves")
        sh("git", "push", "origin", "main", cwd=self.work)
        sh("git", "checkout", "-b", "feat/x", "HEAD~1", cwd=self.work)
        self.commit("feature.txt", "one\n", "feat(x): add the thing")
        hook = self.work / ".git" / "hooks" / "pre-rebase"
        hook.write_text("#!/bin/sh\necho refused by test >&2\nexit 1\n")
        hook.chmod(0o755)

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("conflicted", result.stdout)
        self.assertIn("no conflicted paths", result.stderr)
        self.assertIn("origin/main", result.stderr)
        self.assertIn("refused by test", result.stderr)

    def test_branch_tip_amended_from_a_base_merge_commit_is_refused(self):
        sh("git", "checkout", "-b", "side", cwd=self.work)
        self.commit("side.txt", "side\n", "chore: side work")
        sh("git", "checkout", "main", cwd=self.work)
        self.commit("main.txt", "main\n", "chore: main work")
        sh("git", "merge", "--no-ff", "side", "-m", "Merge pull request #88", cwd=self.work)
        sh("git", "push", "origin", "main", cwd=self.work)
        merge = sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip()
        sh("git", "checkout", "-b", "feat/x", cwd=self.work)
        (self.work / "feature.txt").write_text("one\n")
        sh("git", "add", "feature.txt", cwd=self.work)
        sh("git", "commit", "--amend", "-m", "feat(x): add the thing", cwd=self.work)
        amended = sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip()
        self.assertEqual(sh("git", "rev-list", "--merges", "origin/main..HEAD", cwd=self.work).stdout.split(), [amended])

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(amended, result.stderr)
        self.assertIn("git reflog", result.stderr)
        self.assertIn("git reset --keep", result.stderr)
        self.assertNotEqual(amended, merge)
        self.assertEqual(sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip(), amended)
        self.assertEqual(sh("git", "status", "--porcelain", cwd=self.work).stdout, "")
        self.assertFalse([c for c in self.gh_calls() if c["method"] == "POST"])

    def test_closing_keyword_before_each_reference_form_is_refused(self):
        self.feature_branch()
        for words in (
            "Fixes #12",
            "closes o/r#12",
            "resolves https://github.com/o/r/issues/12",
            "Close: #12",
            "CLOSED #12",
            "fix #12",
            "Fixed: o/r#12",
            "resolve #12",
            "rEsOlVeD #12",
        ):
            with self.subTest(words=words):
                self.commit("feature.txt", f"{words}\n", f"feat(x): change\n\n{words}.")
                sha = sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip()

                result = self.run_script("open-pr.py")

                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(f"{sha} has {words!r}", result.stderr)
                self.assertIn("Addresses owner/repo#N", result.stderr)
                sh("git", "reset", "--hard", "HEAD~1", cwd=self.work)
        self.assertEqual(self.gh_calls(), [])
        self.assertEqual(sh("git", "ls-remote", "--heads", "origin", "feat/x", cwd=self.work).stdout, "")

    def test_closing_keyword_in_an_earlier_commit_of_the_branch_is_refused(self):
        self.feature_branch()
        self.commit("a.txt", "a\n", "fix: #7 stop the crash")
        earlier = sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip()
        self.commit("b.txt", "b\n", "chore: tidy")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f"{earlier} has 'fix: #7'", result.stderr)

    def test_grep_with_an_ere_escape_in_an_added_markdown_line_is_refused(self):
        self.feature_branch()
        self.commit("spec.md", "Check: `git grep -n -E 'foo\\b' f`\n", "docs: add a spec")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("spec.md:1", result.stderr)
        self.assertIn("-w", result.stderr)
        self.assertIn("[[:space:]]", result.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_grep_with_a_word_flag_in_an_added_markdown_line_is_accepted(self):
        self.feature_branch()
        self.commit("spec.md", "Check: `git grep -nwE 'foo' f`\n", "docs: add a spec")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ere_escape_in_an_added_python_file_is_accepted(self):
        self.feature_branch()
        self.commit("tool.py", "PATTERN = 'grep -E foo\\b'\n", "feat: add a tool")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unchanged_old_markdown_line_with_an_ere_escape_is_accepted(self):
        sh("git", "checkout", "-b", "old", cwd=self.work)
        self.commit("old.md", "`grep -E 'a\\s'`\n", "docs: old spec")
        sh("git", "push", "origin", "old:main", cwd=self.work)
        self.feature_branch()
        (self.work / "old.md").write_text("`grep -E 'a\\s'`\nmore prose\n")
        sh("git", "add", "old.md", cwd=self.work)
        sh("git", "commit", "-m", "docs: extend", cwd=self.work)

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_keyword_without_a_reference_and_reference_without_a_keyword_pass(self):
        self.feature_branch()
        self.commit(
            "a.txt",
            "a\n",
            "fix(parser): fixes the parser\n\nAddresses o/r#12. A prefix #3 stays, as does resolve the #tag.",
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["outcome"], "done")

    def assert_refused_with_nothing_written(self, where, words):
        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(result.stdout, "")
        self.assertIn(f"{where} has {words!r}", result.stderr)
        self.assertIn("Addresses owner/repo#N", result.stderr)
        self.assertEqual(self.gh_calls(), [])
        self.assertEqual(sh("git", "ls-remote", "--heads", "origin", "feat/x", cwd=self.work).stdout, "")

    def test_closing_keyword_in_the_description_title_is_refused(self):
        self.feature_branch()
        self.set_item(description_record(title="fix: Fixes #12 in exports"))

        self.assert_refused_with_nothing_written("title", "Fixes #12")

    def test_closing_keyword_in_the_description_body_is_refused(self):
        self.feature_branch()
        self.set_item(description_record(body="## Why\n\nThis closes o/r#12."))

        self.assert_refused_with_nothing_written("body", "closes o/r#12")

    def test_closing_keyword_in_a_spec_phase_closing_note_is_quoted_as_addresses(self):
        self.set_phase("spec")
        self.lc_show["inputs"]["previous"]["report"] = (
            "Resolves #12 as agreed. Close: o/r#13, and fixed https://github.com/o/r/issues/14."
        )
        self.write_lc_show()
        self.feature_branch()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["outcome"], "done")
        self.assertIn(
            "## Closing note from write-code\n\nAddresses #12 as agreed. Addresses o/r#13, and "
            "Addresses https://github.com/o/r/issues/14.",
            self.read_gh_state()["pulls"][0]["body"],
        )

    def test_closing_keyword_in_the_description_is_refused_when_the_note_holds_one_too(self):
        self.set_phase("change")
        self.lc_show["inputs"]["previous"]["report"] = "Resolves #13 as agreed."
        self.feature_branch()
        self.set_item(description_record(body="## Why\n\nThis fixes #12."))

        self.assert_refused_with_nothing_written("body", "fixes #12")

    def test_description_naming_an_issue_without_closing_it_opens_the_pr(self):
        self.feature_branch()
        self.set_item(
            description_record("fix(parser): fixes the parser", "## Why\n\nAddresses o/r#12.")
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_gh_state()["pulls"][0]["title"], "fix(parser): fixes the parser")

    def test_single_commit_repeating_a_base_subject_is_refused(self):
        self.commit("main.txt", "main\n", "feat(y): earlier merged change\n\nold body")
        sh("git", "push", "origin", "main", cwd=self.work)
        tip = sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip()
        sh("git", "checkout", "-b", "feat/x", cwd=self.work)
        (self.work / "feature.txt").write_text("one\n")
        sh("git", "add", "feature.txt", cwd=self.work)
        sh("git", "commit", "--amend", "--no-edit", cwd=self.work)
        amended = sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip()
        self.assertNotEqual(amended, tip)

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(amended, result.stderr)
        self.assertIn(tip, result.stderr)
        self.assertIn("feat(y): earlier merged change", result.stderr)
        self.assertFalse([c for c in self.gh_calls() if c["method"] == "POST"])

    def test_new_commit_on_the_base_tip_reusing_an_earlier_base_subject_opens_the_pr(self):
        self.commit("main.txt", "main\n", "feat(y): shared subject")
        self.commit("other.txt", "other\n", "chore: later work")
        sh("git", "push", "origin", "main", cwd=self.work)
        sh("git", "checkout", "-b", "feat/x", cwd=self.work)
        self.commit("feature.txt", "one\n", "feat(y): shared subject")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue([c for c in self.gh_calls() if c["method"] == "POST"])

    def test_origin_default_moved_after_clone_is_followed(self):
        self.feature_branch()
        sh("git", "branch", "-m", "main", "trunk", cwd=self.origin)

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        creates = [c for c in self.gh_calls() if c["method"] == "POST" and c["path"].endswith("/pulls")]
        self.assertEqual(creates[0]["fields"]["base"], "trunk")
        head = sh("git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD", cwd=self.work).stdout.strip()
        self.assertEqual(head, "origin/trunk")

    def test_existing_pr_not_recorded_on_the_run_is_attached(self):
        self.feature_branch()
        state = self.read_gh_state()
        state["pulls"].append({
            "number": 1,
            "html_url": "https://github.com/o/r/pull/1",
            "title": "feat(x): add the thing",
            "body": "<!-- lc:body -->\nold\n<!-- /lc:body -->",
        })
        self.gh_state = state
        self.write_gh_state()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.lc_calls(), [["attach", self.item, "pr", "https://github.com/o/r/pull/1"]])

    def test_existing_pr_already_recorded_is_not_attached_again(self):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        self.lc_show["runs"][0]["pr"] = "https://github.com/o/r/pull/1"
        self.write_lc_show()
        (self.stub / "lc-calls.jsonl").unlink()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.lc_calls(), [])

    def test_rebase_in_progress_is_aborted_and_the_run_completes(self):
        self.feature_branch()
        sh("git", "fetch", "origin", cwd=self.work)
        env = {**os.environ, "GIT_SEQUENCE_EDITOR": "perl -pi -e 's/^pick/edit/'"}
        subprocess.run(
            ["git", "rebase", "-i", "origin/main"], cwd=self.work, env=env, check=True, capture_output=True
        )
        self.assertEqual(sh("git", "branch", "--show-current", cwd=self.work).stdout.strip(), "")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["outcome"], "done")
        self.assertEqual(sh("git", "branch", "--show-current", cwd=self.work).stdout.strip(), "feat/x")
        self.assertEqual(self.lc_calls(), [["attach", self.item, "pr", "https://github.com/o/r/pull/1"]])

    def test_recorded_pr_without_a_branch_pr_is_a_divergence(self):
        self.feature_branch()
        self.lc_show["runs"][0]["pr"] = "https://github.com/o/r/pull/9"
        self.write_lc_show()

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("pull/9", result.stderr)
        self.assertFalse([c for c in self.gh_calls() if c["method"] == "POST"])

    def test_newest_run_of_the_pass_and_phase_decides_the_recorded_pr(self):
        self.feature_branch()
        older = dict(self.lc_show["runs"][0], id="older", pr="https://github.com/o/r/pull/9")
        newer = dict(self.lc_show["runs"][0], id="newer", pr=None)
        self.lc_show["runs"] = [older, newer]
        self.write_lc_show()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["outcome"], "done")
        self.assertEqual(self.lc_calls(), [["attach", self.item, "pr", "https://github.com/o/r/pull/1"]])

    def test_create_error_that_succeeded_server_side_is_used(self):
        self.feature_branch()
        self.gh_state.update(create_error=True, create_server_side=True)
        self.write_gh_state()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.lc_calls(), [["attach", self.item, "pr", "https://github.com/o/r/pull/1"]])

    def test_create_error_with_no_pr_fails(self):
        self.feature_branch()
        self.gh_state.update(create_error=True)
        self.write_gh_state()

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.lc_calls(), [])

    def test_stale_local_branch_is_reset_to_the_remote_head(self):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        local = sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip()
        other = self.root / "other"
        sh("git", "clone", "-b", "feat/x", str(self.origin), str(other))
        sh("git", "config", "user.name", "T", cwd=other)
        sh("git", "config", "user.email", "t@example.com", cwd=other)
        (other / "more.txt").write_text("more\n")
        sh("git", "add", "more.txt", cwd=other)
        sh("git", "commit", "-m", "feat(x): remote advance", cwd=other)
        sh("git", "push", "origin", "feat/x", cwd=other)
        remote = sh("git", "rev-parse", "HEAD", cwd=other).stdout.strip()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        note = json.loads(result.stdout)["note"]
        self.assertIn(local, note)
        self.assertIn(remote, note)
        self.assertEqual(sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip(), remote)

    def test_stale_local_branch_with_dirty_tree_fails(self):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        other = self.root / "other"
        sh("git", "clone", "-b", "feat/x", str(self.origin), str(other))
        sh("git", "config", "user.name", "T", cwd=other)
        sh("git", "config", "user.email", "t@example.com", cwd=other)
        (other / "more.txt").write_text("more\n")
        sh("git", "add", "more.txt", cwd=other)
        sh("git", "commit", "-m", "feat(x): remote advance", cwd=other)
        sh("git", "push", "origin", "feat/x", cwd=other)
        (self.work / "scratch.txt").write_text("dirty\n")

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("scratch.txt", result.stderr)

    def pushed_branch(self):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)

    def rev_parse(self, ref):
        return sh("git", "rev-parse", ref, cwd=self.work).stdout.strip()

    def unpushed_by_the_step_block(self):
        block = (Path(__file__).parents[2] / "shared" / "remote-head-sync.md").read_text()
        definition = re.search(r"define `key` as `(key\(\) .+?)`\.", block).group(1)
        command = definition + "; " + re.search(r"\*\*local check\*\*, `(.+?)`, and go by", block).group(1)
        sh("git", "fetch", "origin", cwd=self.work)
        return sh("bash", "-c", command.replace("BRANCH", "feat/x"), cwd=self.work, check=False).stdout

    def assert_local_head_is_pushed(self):
        local = self.rev_parse("HEAD")
        self.assertNotEqual(self.unpushed_by_the_step_block(), "")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.rev_parse("HEAD"), local)
        self.assertEqual(self.rev_parse("origin/feat/x"), local)

    def test_reworded_local_commit_is_kept_and_pushed(self):
        self.pushed_branch()
        sh("git", "commit", "--amend", "-m", "feat(x): add the thing\n\nnew body", cwd=self.work)

        self.assert_local_head_is_pushed()

    def test_empty_local_commit_is_kept_and_pushed(self):
        self.feature_branch()
        sh("git", "commit", "--allow-empty", "-m", "chore: revert once", cwd=self.work)
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        sh("git", "commit", "--amend", "--allow-empty", "-m", "chore: revert again", cwd=self.work)

        self.assert_local_head_is_pushed()

    def test_branch_the_remote_rebased_is_reset_to_the_remote_head(self):
        self.feature_branch()
        self.commit("blob.bin", "a\0b", "feat(x): add a binary")
        sh("git", "commit", "--allow-empty", "-m", "chore: empty", cwd=self.work)
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        local = self.rev_parse("HEAD")
        other = self.root / "other"
        sh("git", "clone", "-b", "main", str(self.origin), str(other))
        sh("git", "config", "user.name", "T", cwd=other)
        sh("git", "config", "user.email", "t@example.com", cwd=other)
        (other / "later.txt").write_text("later\n")
        sh("git", "add", "later.txt", cwd=other)
        sh("git", "commit", "-m", "chore: base moves", cwd=other)
        sh("git", "push", "origin", "main", cwd=other)
        sh("git", "checkout", "feat/x", cwd=other)
        sh("git", "rebase", "main", cwd=other)
        sh("git", "push", "--force", "origin", "feat/x", cwd=other)
        remote = sh("git", "rev-parse", "HEAD", cwd=other).stdout.strip()
        self.assertNotEqual(remote, local)
        self.assertEqual(self.unpushed_by_the_step_block(), "")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.rev_parse("HEAD"), remote)

    def other_clone(self):
        other = self.root / "other"
        sh("git", "clone", "-b", "feat/x", str(self.origin), str(other))
        sh("git", "config", "user.name", "T", cwd=other)
        sh("git", "config", "user.email", "t@example.com", cwd=other)
        return other

    def push_foreign_commit(self, other, name, subject):
        (other / name).write_text(f"{name}\n")
        sh("git", "add", name, cwd=other)
        sh("git", "commit", "-m", subject, cwd=other)
        sh("git", "push", "origin", "feat/x", cwd=other)
        return sh("git", "rev-parse", "HEAD", cwd=other).stdout.strip()

    def amend_local(self):
        sh("git", "commit", "--amend", "-m", "feat(x): add the thing, amended", cwd=self.work)

    def remote_head(self):
        out = sh("git", "ls-remote", str(self.origin), "refs/heads/feat/x").stdout
        return out.split()[0]

    def writes_to_gh(self):
        return [c for c in self.gh_calls() if c["method"] != "GET"]

    def diverged_with_open_pr(self):
        self.pushed_branch()
        other = self.other_clone()
        foreign = self.push_foreign_commit(other, "foreign.txt", "feat(x): a reviewer's commit")
        self.amend_local()
        return other, foreign

    def test_remote_commit_beside_unpushed_local_work_fails_naming_both_heads(self):
        _, foreign = self.diverged_with_open_pr()
        local = self.rev_parse("HEAD")
        writes = self.writes_to_gh()

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(local, result.stderr)
        self.assertIn(foreign, result.stderr)
        self.assertIn("a reviewer's commit", result.stderr)
        self.assertEqual(self.writes_to_gh(), writes)
        self.assertEqual(self.remote_head(), foreign)

    def test_remote_commit_beside_unpushed_local_work_fails_with_no_pr_open(self):
        self.feature_branch()
        sh("git", "push", "-u", "origin", "feat/x", cwd=self.work)
        other = self.other_clone()
        foreign = self.push_foreign_commit(other, "foreign.txt", "feat(x): a reviewer's commit")
        self.amend_local()
        local = self.rev_parse("HEAD")

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(local, result.stderr)
        self.assertIn(foreign, result.stderr)
        self.assertEqual(self.writes_to_gh(), [])
        self.assertEqual(self.remote_head(), foreign)

    def test_remote_commit_already_cherry_picked_locally_is_pushed(self):
        _, foreign = self.diverged_with_open_pr()
        sh("git", "fetch", "origin", cwd=self.work)
        sh("git", "cherry-pick", foreign, cwd=self.work)
        local = self.rev_parse("HEAD")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_head(), local)

    def test_rebased_remote_with_amended_local_commit_is_pushed(self):
        self.pushed_branch()
        other = self.other_clone()
        sh("git", "checkout", "main", cwd=other)
        (other / "later.txt").write_text("later\n")
        sh("git", "add", "later.txt", cwd=other)
        sh("git", "commit", "-m", "chore: base moves", cwd=other)
        sh("git", "push", "origin", "main", cwd=other)
        sh("git", "checkout", "feat/x", cwd=other)
        sh("git", "rebase", "main", cwd=other)
        sh("git", "push", "--force", "origin", "feat/x", cwd=other)
        self.amend_local()
        self.assertEqual(self.foreign_by_the_step_block().strip(), "")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_head(), self.rev_parse("HEAD"))

    def test_only_the_unheld_remote_commit_is_named(self):
        self.pushed_branch()
        other = self.other_clone()
        held = self.push_foreign_commit(other, "held.txt", "feat(x): held commit")
        unheld = self.push_foreign_commit(other, "unheld.txt", "feat(x): unheld commit")
        self.amend_local()
        sh("git", "fetch", "origin", cwd=self.work)
        sh("git", "cherry-pick", held, cwd=self.work)

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unheld commit", result.stderr)
        self.assertIn(unheld[:7], result.stderr)
        self.assertNotIn(held[:7], result.stderr)
        self.assertEqual(self.remote_head(), unheld)

    def foreign_by_the_step_block(self):
        block = (Path(__file__).parents[2] / "shared" / "remote-head-sync.md").read_text()
        definition = re.search(r"define `key` as `(key\(\) .+?)`\.", block).group(1)
        command = definition + "; " + re.search(r"\*\*remote check\*\*, `(git remote set-head .+?)`, and go by", block).group(1)
        sh("git", "fetch", "origin", cwd=self.work)
        return sh("bash", "-c", command.replace("BRANCH", "feat/x"), cwd=self.work, check=False).stdout

    def test_block_command_names_a_commit_the_local_branch_never_held(self):
        self.diverged_with_open_pr()

        self.assertNotEqual(self.foreign_by_the_step_block().strip(), "")

    def test_block_command_prints_nothing_when_nothing_is_foreign(self):
        other, foreign = self.diverged_with_open_pr()
        self.assertNotEqual(self.foreign_by_the_step_block().strip(), "")
        sh("git", "cherry-pick", foreign, cwd=self.work)
        self.assertEqual(self.foreign_by_the_step_block().strip(), "")

    def test_block_command_prints_nothing_after_a_plain_amend(self):
        self.pushed_branch()
        self.amend_local()

        self.assertEqual(self.foreign_by_the_step_block().strip(), "")

    def test_untracked_file_refuses_to_open_a_pr(self):
        self.feature_branch()
        (self.work / "digest.md").write_text("late\n")

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("digest.md", result.stderr)
        self.assertIn("uncommitted changes", result.stderr)
        self.assertEqual(self.gh_calls(), [])
        self.assertEqual(self.lc_calls(), [])

    def test_uncommitted_digest_alone_is_amended_into_the_commit(self):
        self.feature_branch()
        (self.work / f"{self.item}-digest.md").write_text("late digest\n")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("amended the uncommitted digest", result.stderr)
        self.assertEqual(
            sh("git", "show", f"HEAD:{self.item}-digest.md", cwd=self.work).stdout, "late digest\n"
        )
        self.assertEqual(sh("git", "status", "--porcelain", cwd=self.work).stdout, "")
        self.assertEqual(sh("git", "rev-list", "--count", "origin/main..HEAD", cwd=self.work).stdout.strip(), "1")

    def test_digest_with_another_uncommitted_path_is_refused(self):
        self.feature_branch()
        (self.work / f"{self.item}-digest.md").write_text("late digest\n")
        (self.work / "scratch.txt").write_text("dirty\n")

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("uncommitted changes", result.stderr)
        self.assertEqual(self.gh_calls(), [])

    def test_uncommitted_edit_refuses_to_update_an_open_pr(self):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        (self.work / "feature.txt").write_text("edited\n")
        (self.stub / "gh-calls.jsonl").unlink()

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("feature.txt", result.stderr)
        self.assertEqual(self.gh_calls(), [])


class OpenPrNonMainBaseTest(ScriptCase):
    base_branch = "master"

    def test_pr_base_and_rebase_use_the_default_branch(self):
        self.commit("later.txt", "later\n", "chore: base moves")
        sh("git", "push", "origin", "master", cwd=self.work)
        sh("git", "checkout", "-b", "feat/x", "HEAD~1", cwd=self.work)
        self.commit("feature.txt", "one\n", "feat(x): add the thing")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        creates = [c for c in self.gh_calls() if c["method"] == "POST" and c["path"].endswith("/pulls")]
        self.assertEqual(creates[0]["fields"]["base"], "master")
        base = sh("git", "merge-base", "origin/master", "HEAD", cwd=self.work).stdout.strip()
        self.assertEqual(base, sh("git", "rev-parse", "origin/master", cwd=self.work).stdout.strip())

    def test_rebase_conflict_names_the_default_branch(self):
        self.lc_show["valid_outcomes"] = ["done"]
        self.write_lc_show()
        self.commit("clash.txt", "base side\n", "chore: base change")
        sh("git", "push", "origin", "master", cwd=self.work)
        sh("git", "checkout", "-b", "feat/x", "HEAD~1", cwd=self.work)
        self.commit("clash.txt", "branch side\n", "feat(x): clash")

        result = self.run_script("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("origin/master", result.stderr)
        self.assertIn("clash.txt", result.stderr)

    def test_rebase_conflict_prints_conflicted_when_declared(self):
        self.commit("clash.txt", "base side\n", "chore: base change")
        sh("git", "push", "origin", "master", cwd=self.work)
        sh("git", "checkout", "-b", "feat/x", "HEAD~1", cwd=self.work)
        self.commit("clash.txt", "branch side\n", "feat(x): clash")

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["outcome"], "conflicted")


class CompletionRepliesTest(ScriptCase):
    def set_phase(self, phase):
        self.lc_show["phase"] = phase
        self.lc_show["runs"][0]["phase"] = phase

    def decision(self, key, sha, decision="rework", path=None, watched="LC-1.3"):
        value = {"decision": decision, "sha": sha, "path": path, "watched": watched}
        return {"name": "feedback-decision", "label": key, "value": json.dumps(value)}

    def completed(self, key, sha="a" * 40):
        return {"name": "feedback-completed", "label": key, "value": sha}

    def inline(self, cid, login="operator", reply_to=None):
        comment = {
            "id": cid,
            "created_at": "2000-01-01T00:00:00Z",
            "user": {"login": login},
            "html_url": f"https://github.com/o/r/pull/1#discussion_r{cid}",
            "body": "bump it to 3.0.7",
        }
        if reply_to:
            comment["in_reply_to_id"] = reply_to
        return comment

    def request(self, key, step, *older):
        record = {"name": "feedback-request", "label": key, "value": "do it"}
        history = [{**record, "step": earlier} for earlier in older]
        return {**record, "step": step, "history": history}

    def feedback_step(self, step_id, outcome, phase="code"):
        value = {"outcome": outcome, "phase": phase}
        (self.stub / f"lc-show-{step_id}.json").write_text(json.dumps(value))

    def delivered(self, records):
        self.feedback_step("LC-1.2", "rework")
        return [
            self.request(record["label"], "LC-1.2")
            for record in records
            if record["name"] == "feedback-decision" and json.loads(record["value"])["decision"] == "rework"
        ]

    def seed(self, records, deliver=True, **lists):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        state = self.read_gh_state()
        state.update(lists)
        self.gh_state = state
        self.write_gh_state()
        requests = self.delivered(records) if deliver else []
        self.lc_show["inputs"]["item"] = records + requests + [description_record()]
        self.lc_show["runs"][0]["pr"] = "https://github.com/o/r/pull/1"
        self.write_lc_show()
        (self.stub / "gh-calls.jsonl").unlink()
        (self.stub / "lc-calls.jsonl").unlink(missing_ok=True)
        self.assertTrue(
            records and any(r["name"] == "feedback-decision" for r in records),
            "the seeded decision must be in the stubbed inputs.item",
        )

    def head(self):
        return sh("git", "rev-parse", "HEAD", cwd=self.work).stdout.strip()

    def posts(self, suffix):
        return [c for c in self.gh_calls() if c["method"] == "POST" and c["path"].endswith(suffix)]

    def replies(self):
        return [
            c for c in self.gh_calls()
            if c["method"] == "POST" and ("/replies" in c["path"] or c["path"].endswith("/issues/1/comments"))
        ]

    def completions(self):
        return [c for c in self.lc_calls() if "feedback-completed" in c]

    def test_mixed_case_completes_only_the_decisions_with_a_new_push(self):
        old = "b" * 40
        self.seed(
            [
                self.decision("mention:11", old),
                self.completed("mention:11"),
                self.decision("mention:12", "HEAD-PLACEHOLDER"),
                self.decision("inline:21", old, path="feature.txt"),
            ],
            issue_comments=[],
            review_comments=[self.inline(21, login="operator")],
            reviews=[],
        )
        records = self.lc_show["inputs"]["item"]
        records[2] = self.decision("mention:12", self.head())
        self.write_lc_show()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([c[4] for c in self.completions()], ["inline:21"])
        self.assertEqual(len(self.replies()), 1)
        self.assertTrue(self.replies()[0]["path"].endswith("/pulls/1/comments/21/replies"))
        reactions = [c for c in self.gh_calls() if c["path"].endswith("/reactions")]
        self.assertEqual(len(reactions), 1)
        self.assertTrue(reactions[0]["path"].endswith("/pulls/comments/21/reactions"))

    def note(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["outcome"], "done")
        return output["note"]

    def test_only_a_delivered_request_is_completed(self):
        self.feedback_step("LC-1.5", "rework")
        self.feedback_step("LC-1.6", "done")
        self.feedback_step("LC-1.7", None)
        self.seed(
            [
                self.decision("mention:11", "b" * 40),
                self.decision("mention:12", "b" * 40),
                self.decision("mention:13", "b" * 40),
                self.decision("inline:21", "b" * 40, path="feature.txt"),
                self.request("mention:11", "LC-1.5"),
                self.request("mention:12", "LC-1.6"),
                self.request("mention:13", "LC-1.7"),
            ],
            deliver=False,
            issue_comments=[],
            review_comments=[self.inline(21)],
            reviews=[],
            review_threads=[{"id": "T-21", "comments": [21]}],
        )

        note = self.note(self.run_script("open-pr.py"))

        self.assertEqual([c[4] for c in self.completions()], ["mention:11"])
        self.assertEqual(self.replies(), [])
        self.assertFalse([c for c in self.gh_calls() if "resolveReviewThread" in c["fields"].get("query", "")])
        reactions = [c["path"] for c in self.gh_calls() if c["path"].endswith("/reactions")]
        self.assertEqual(len(reactions), 1)
        self.assertTrue(reactions[0].endswith("/issues/comments/11/reactions"))
        self.assertTrue(
            note.endswith("no completion reply for mention:12, mention:13, inline:21: no feedback step delivered the request"),
            note,
        )

    def test_only_a_request_delivered_in_the_running_phase_is_completed(self):
        self.feedback_step("LC-1.5", "rework", phase="spec")
        self.feedback_step("LC-1.6", "rework")
        self.seed(
            [
                self.decision("mention:11", "b" * 40),
                self.decision("mention:12", "b" * 40),
                self.request("mention:11", "LC-1.5"),
                self.request("mention:12", "LC-1.6"),
            ],
            deliver=False,
            issue_comments=[],
            review_comments=[],
            reviews=[],
        )

        note = self.note(self.run_script("open-pr.py"))

        self.assertEqual([c[4] for c in self.completions()], ["mention:12"])
        self.assertNotIn("no completion reply", note)

        self.set_phase("spec")
        (self.stub / "lc-calls.jsonl").unlink()
        self.lc_show["inputs"]["item"] = [
            self.decision("mention:11", "b" * 40),
            self.request("mention:11", "LC-1.5"),
        ]
        self.write_lc_show()

        self.note(self.run_script("open-pr.py"))

        self.assertEqual([c[4] for c in self.completions()], ["mention:11"])

    def test_a_delivery_by_any_version_of_the_request_counts(self):
        self.feedback_step("LC-1.5", "done")
        self.feedback_step("LC-1.6", "rework")
        self.feedback_step("LC-1.7", None)
        self.seed(
            [
                self.decision("mention:15", "b" * 40),
                self.decision("mention:14", "b" * 40),
                self.request("mention:15", "LC-1.6", "LC-1.5"),
                self.request("mention:14", "LC-1.7", "LC-1.6"),
            ],
            deliver=False,
            issue_comments=[],
            review_comments=[],
            reviews=[],
        )

        note = self.note(self.run_script("open-pr.py"))

        self.assertEqual([c[4] for c in self.completions()], ["mention:15", "mention:14"])
        self.assertNotIn("no completion reply", note)

    def test_nothing_delivered_posts_nothing_and_names_the_keys(self):
        self.feedback_step("LC-1.6", "done")
        self.seed(
            [
                self.decision("mention:12", "b" * 40),
                self.decision("inline:21", "b" * 40, path="feature.txt"),
                self.request("mention:12", "LC-1.6"),
            ],
            deliver=False,
            issue_comments=[],
            review_comments=[self.inline(21)],
            reviews=[],
        )

        note = self.note(self.run_script("open-pr.py"))

        self.assertEqual([c for c in self.gh_calls() if c["method"] == "POST"], [])
        self.assertEqual(self.lc_calls(), [])
        self.assertIn("no completion reply for mention:12, inline:21: no feedback step delivered the request", note)

    def test_a_skipped_request_completes_once_its_step_closes_rework(self):
        self.feedback_step("LC-1.7", None)
        self.seed(
            [self.decision("mention:13", "b" * 40), self.request("mention:13", "LC-1.7")],
            deliver=False,
            issue_comments=[],
            review_comments=[],
            reviews=[],
        )

        self.note(self.run_script("open-pr.py"))

        self.assertEqual(self.completions(), [])

        self.feedback_step("LC-1.7", "rework")
        self.note(self.run_script("open-pr.py"))

        self.assertEqual([c[4] for c in self.completions()], ["mention:13"])

    def test_completion_reply_opens_with_the_robot_emoji(self):
        self.seed(
            [self.decision("inline:31", "b" * 40, path="feature.txt")],
            issue_comments=[],
            review_comments=[self.inline(31)],
            reviews=[],
        )

        self.run_script("open-pr.py")

        body = self.replies()[0]["fields"]["body"]
        self.assertTrue(body.startswith("\U0001F916 <!-- lc -->\n"))
        self.assertNotIn("lc:completes", body)
        self.assertNotIn("does not verify", body)
        self.assertNotIn("AUTOMATED", body)

    def test_reply_stays_in_thread_when_the_root_is_the_authenticated_login(self):
        self.seed(
            [self.decision("inline:71", "b" * 40, path="feature.txt")],
            issue_comments=[],
            review_comments=[self.inline(70, "operator"), self.inline(71, "lc-bot", reply_to=70)],
            reviews=[],
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        posted = self.replies()
        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0]["path"].endswith("/pulls/1/comments/71/replies"))

    def test_reply_goes_top_level_when_the_root_is_someone_else(self):
        self.seed(
            [self.decision("inline:81", "b" * 40, path="feature.txt")],
            issue_comments=[],
            review_comments=[self.inline(80, "reviewer"), self.inline(81, reply_to=80)],
            reviews=[],
            review_threads=[{"id": "T9", "comments": [80, 81]}],
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        posted = self.replies()
        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0]["path"].endswith("/issues/1/comments"))
        body = posted[0]["fields"]["body"]
        self.assertTrue(body.startswith("\U0001F916"))
        self.assertIn("https://github.com/o/r/pull/1#discussion_r81", body)
        self.assertFalse([c for c in self.gh_calls() if "/replies" in c["path"]])
        self.assertFalse([c for c in self.gh_calls() if "resolveReviewThread" in c["fields"].get("query", "")])

    def test_mixed_threads_reply_in_one_and_top_level_in_the_other(self):
        self.seed(
            [
                self.decision("inline:71", "b" * 40, path="feature.txt"),
                self.decision("inline:81", "b" * 40, path="feature.txt"),
            ],
            issue_comments=[],
            review_comments=[
                self.inline(70, "operator"),
                self.inline(71, reply_to=70),
                self.inline(80, "reviewer"),
                self.inline(81, reply_to=80),
            ],
            reviews=[],
            review_threads=[{"id": "T1", "comments": [70, 71]}],
        )

        self.run_script("open-pr.py")

        posted = self.replies()
        self.assertEqual(len(posted), 2)
        self.assertEqual(sum(1 for c in posted if c["path"].endswith("/replies")), 1)
        self.assertEqual(sum(1 for c in posted if c["path"].endswith("/issues/1/comments")), 1)

    def test_unreadable_root_or_login_posts_top_level(self):
        self.seed(
            [self.decision("inline:91", "b" * 40, path="feature.txt")],
            issue_comments=[],
            review_comments=[self.inline(91, reply_to=999)],
            reviews=[],
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.replies()[0]["path"].endswith("/issues/1/comments"))

        state = self.read_gh_state()
        state.update(
            review_comments=[self.inline(70, "operator"), self.inline(71, reply_to=70)],
            user_error=True,
        )
        self.gh_state = state
        self.write_gh_state()
        records = [self.decision("inline:71", "b" * 40, path="feature.txt")]
        self.lc_show["inputs"]["item"] = records + self.delivered(records) + [description_record()]
        self.write_lc_show()
        (self.stub / "gh-calls.jsonl").unlink()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.replies()[0]["path"].endswith("/issues/1/comments"))

    def test_top_level_request_gets_a_reaction_and_no_reply(self):
        self.seed(
            [self.decision("mention:31", "b" * 40)],
            issue_comments=[{"id": 31, "user": {"login": "operator"}, "body": "/lc do it"}],
            review_comments=[],
            reviews=[],
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.replies(), [])
        self.assertEqual(len(self.posts("/issues/comments/31/reactions")), 1)
        self.assertEqual(self.posts("/issues/comments/31/reactions")[0]["fields"], {"content": "+1"})
        self.assertEqual(len(self.completions()), 1)

    def test_review_request_gets_a_reaction_and_no_reply(self):
        review = {"id": 41, "node_id": "PRR_41", "body": "please change"}
        self.seed([self.decision("review:41", "b" * 40)], issue_comments=[], review_comments=[], reviews=[review])

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.replies(), [])
        mutations = [c for c in self.gh_calls() if "addReaction" in c["fields"].get("query", "")]
        self.assertEqual(len(mutations), 1)
        self.assertEqual(mutations[0]["fields"]["subject"], "PRR_41")
        self.assertEqual(mutations[0]["fields"]["content"], "THUMBS_UP")

    def test_all_completed_posts_nothing(self):
        self.seed(
            [self.decision("mention:51", "b" * 40), self.completed("mention:51")],
            issue_comments=[],
            review_comments=[],
            reviews=[],
        )

        self.run_script("open-pr.py")

        self.assertEqual(self.replies(), [])
        self.assertEqual([c for c in self.gh_calls() if c["method"] == "POST"], [])
        self.assertEqual(self.lc_calls(), [])

    def test_none_completed_completes_every_eligible(self):
        self.seed(
            [
                self.decision("mention:61", "b" * 40),
                self.decision("mention:62", "b" * 40),
                self.decision("inline:63", "b" * 40, path="feature.txt"),
            ],
            issue_comments=[],
            review_comments=[self.inline(63)],
            reviews=[],
        )

        self.run_script("open-pr.py")

        self.assertEqual(len(self.completions()), 3)

    def test_decision_without_a_new_push_is_not_completed(self):
        self.seed([self.decision("mention:71", "x")], issue_comments=[], review_comments=[], reviews=[])
        records = [self.decision("mention:71", self.head())]
        self.lc_show["inputs"]["item"] = records + self.delivered(records) + [description_record()]
        self.write_lc_show()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([c for c in self.gh_calls() if c["method"] == "POST"], [])
        self.assertEqual(self.lc_calls(), [])

    def test_decision_with_a_completion_record_is_not_completed_again(self):
        self.seed(
            [self.decision("inline:72", "b" * 40, path="feature.txt"), self.completed("inline:72")],
            issue_comments=[],
            review_comments=[self.inline(72)],
            reviews=[],
        )

        self.run_script("open-pr.py")

        self.assertEqual([c for c in self.gh_calls() if c["method"] == "POST"], [])
        self.assertEqual(self.lc_calls(), [])

    def test_answer_and_ignore_decisions_are_never_completed(self):
        self.seed(
            [
                self.decision("mention:73", "b" * 40, decision="answer", watched=None),
                self.decision("mention:74", "b" * 40, decision="ignore", watched=None),
            ],
            issue_comments=[],
            review_comments=[],
            reviews=[],
        )

        self.run_script("open-pr.py")

        self.assertEqual(self.lc_calls(), [])

    def test_completion_does_not_post_twice_after_a_partial_failure(self):
        short = None
        self.seed(
            [self.decision("inline:75", "b" * 40, path="feature.txt")],
            issue_comments=[],
            review_comments=[self.inline(74, "operator"), self.inline(75, "operator", reply_to=74)],
            reviews=[],
        )
        short = self.head()[:7]
        state = self.read_gh_state()
        state["review_comments"].append({
            "id": 76,
            "in_reply_to_id": 74,
            "user": {"login": "operator"},
            "body": f"\U0001F916 <!-- lc -->\nDone in {short}: feat(x): add the thing.",
        })
        self.gh_state = state
        self.write_gh_state()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.replies(), [])
        self.assertEqual(len(self.completions()), 1)

    def test_inline_completion_resolves_the_thread_and_records_it(self):
        self.seed(
            [self.decision("inline:77", "b" * 40, path="feature.txt")],
            issue_comments=[],
            review_comments=[self.inline(77, "operator")],
            reviews=[],
            review_threads=[{"id": "T-77", "comments": [77]}],
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.gh_calls()
        order = [
            "reply" if "/replies" in c["path"] else
            "resolve" if "resolveReviewThread" in c["fields"].get("query", "") else
            "react" if c["path"].endswith("/reactions") else None
            for c in calls if c["method"] == "POST"
        ]
        self.assertEqual([o for o in order if o], ["reply", "resolve", "react"])
        resolve = next(c for c in calls if "resolveReviewThread" in c["fields"].get("query", ""))
        self.assertEqual(resolve["fields"]["thread"], "T-77")
        self.assertEqual(self.completions(), [["attach", self.item, "feedback-completed", "--label", "inline:77", self.head()]])
        self.assertIn("posted 1 completion reply", json.loads(result.stdout)["note"])

    def test_resolve_is_skipped_when_the_thread_is_not_found(self):
        self.seed(
            [self.decision("inline:78", "b" * 40, path="feature.txt")],
            issue_comments=[],
            review_comments=[self.inline(78, "operator")],
            reviews=[],
            review_threads=[],
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not found", json.loads(result.stdout)["note"])
        self.assertFalse([c for c in self.gh_calls() if "resolveReviewThread" in c["fields"].get("query", "")])
        self.assertEqual(len(self.completions()), 1)

    def test_a_failed_reaction_does_not_fail_the_stage(self):
        self.seed(
            [self.decision("mention:79", "b" * 40)],
            issue_comments=[],
            review_comments=[],
            reviews=[],
            reaction_error=True,
        )

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("reaction on mention:79 failed", json.loads(result.stdout)["note"])
        self.assertEqual(len(self.completions()), 1)

    def test_replay_of_lightcycle_1287_one_inline_request(self):
        self.feature_branch()
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        before = self.head()
        self.commit("deps.txt", "x 3.0.7\n", "chore(deps): bump x to 3.0.7")
        state = self.read_gh_state()
        state.update(
            issue_comments=[],
            review_comments=[self.inline(1287, "operator")],
            reviews=[],
            review_threads=[{"id": "T-1287", "comments": [1287]}],
        )
        self.gh_state = state
        self.write_gh_state()
        records = [self.decision("inline:1287", before, path="feature.txt")]
        self.lc_show["inputs"]["item"] = records + self.delivered(records) + [description_record()]
        self.lc_show["runs"][0]["pr"] = "https://github.com/o/r/pull/1"
        self.write_lc_show()
        (self.stub / "gh-calls.jsonl").unlink()

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.gh_calls()
        short = self.head()[:7]
        self.assertEqual([c for c in calls if c["path"].endswith("/issues/1/comments") and c["method"] == "POST"], [])
        replies = [c for c in calls if c["path"].endswith("/pulls/1/comments/1287/replies")]
        self.assertEqual(len(replies), 1)
        text = replies[0]["fields"]["body"]
        self.assertTrue(text.startswith("\U0001F916 <!-- lc -->"))
        self.assertIn(f"Done in {short}: chore(deps): bump x to 3.0.7.", text)
        resolves = [c for c in calls if "resolveReviewThread" in c["fields"].get("query", "")]
        self.assertEqual(len(resolves), 1)
        thumbs = [c for c in calls if c["path"].endswith("/pulls/comments/1287/reactions")]
        self.assertEqual(len(thumbs), 1)
        self.assertEqual(len(self.completions()), 1)

        print("\n--- PR conversation (replay of lightcycle#1287) ---")
        print("operator (inline on feature.txt): bump it to 3.0.7")
        print("  reaction: eyes (from handle-feedback)")
        print(f"  lc reply: {text.splitlines()[0]} / {text.splitlines()[1]}")
        print("  thread resolved")
        print("  reaction: +1")
        print("---")


if __name__ == "__main__":
    unittest.main()


class StatusBlockTest(ScriptCase):
    OLD_BLOCK = (
        "<!-- lc:status -->\n"
        "**Waiting on the driver**\n"
        "- [x] <!-- lc:key=ac-1 --> ticked\n"
        "- [ ] <!-- lc:key=ac-2 --> unticked\n"
        "<!-- /lc:status -->"
    )

    def set_records(self, records):
        if not any(r["name"] == "pr-description" for r in records):
            records = records + [description_record()]
        self.lc_show["inputs"]["item"] = records
        self.write_lc_show()

    def open_pr(self, records=()):
        self.feature_branch()
        self.set_records(list(records))
        result = self.run_script("open-pr.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        return self.read_gh_state()["pulls"][0]

    def edit_body(self, body):
        state = self.read_gh_state()
        state["pulls"][0]["body"] = body
        self.gh_state = state
        self.write_gh_state()
        self.lc_show["runs"][0]["pr"] = state["pulls"][0]["html_url"]
        self.write_lc_show()
        (self.stub / "gh-calls.jsonl").unlink(missing_ok=True)
        (self.stub / "lc-calls.jsonl").unlink(missing_ok=True)

    def rerun(self):
        result = self.run_script("open-pr.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def body(self):
        return self.read_gh_state()["pulls"][0]["body"]

    def body_patches(self):
        return [c for c in self.gh_calls() if c["method"] == "PATCH" and "body" in c["fields"]]

    def seed_old_block(self, pull):
        before = pull["body"]
        self.assertIn("<!-- /lc:body -->", before)
        self.edit_body(f"{before}\n{self.OLD_BLOCK}")
        self.assertIn(self.OLD_BLOCK, self.body())
        return before

    def set_spec_phase(self):
        self.lc_show["phase"] = "spec"
        self.lc_show["runs"][0]["phase"] = "spec"
        self.write_lc_show()

    def test_a_code_pr_is_created_with_no_status_block(self):
        pull = self.open_pr()

        self.assertEqual(
            pull["body"],
            f"<!-- lc:item={self.item} -->\n<!-- lc:body -->\n{DESCRIPTION_BODY}\n<!-- /lc:body -->",
        )
        self.assertEqual(self.lc_calls(), [["attach", self.item, "pr", pull["html_url"]]])

    def test_resync_removes_a_status_block_left_by_an_earlier_version(self):
        before = self.seed_old_block(self.open_pr())

        self.rerun()

        self.assertEqual(self.body(), before + "\n")

    def test_resync_removes_a_status_block_on_a_spec_phase_pr(self):
        self.set_spec_phase()
        before = self.seed_old_block(self.open_pr())

        self.rerun()

        self.assertEqual(self.body(), before + "\n")

    def test_resync_keeps_status_marker_lines_quoted_in_the_commit_body(self):
        self.set_spec_phase()
        self.feature_branch()
        quoted = "<!-- lc:status -->\nkeep me\n<!-- /lc:status -->"
        sh("git", "commit", "--amend", "-m", f"feat(x): add the thing\n\n{quoted}", cwd=self.work)
        self.set_records([])
        self.assertEqual(self.run_script("open-pr.py").returncode, 0)
        self.assertIn(quoted, self.body())
        self.edit_body(self.body())

        self.rerun()

        self.assertIn(quoted, self.body())

    def test_text_outside_every_managed_pair_is_left_alone(self):
        pull = self.open_pr()
        self.edit_body(f"above\n{pull['body']}\nbetween\n{self.OLD_BLOCK}\nbelow")

        self.rerun()

        after = self.body()
        self.assertTrue(after.startswith("above\n"))
        self.assertTrue(after.endswith("<!-- /lc:body -->\nbetween\nbelow"))
        self.assertNotIn("lc:status", after)

    def test_unclosed_status_marker_leaves_the_block_alone_and_notes_it(self):
        pull = self.open_pr()
        broken = pull["body"] + "\n<!-- lc:status -->\n**Waiting on the driver**\n"
        self.edit_body(broken)

        result = self.rerun()

        self.assertTrue(self.body().endswith("<!-- lc:status -->\n**Waiting on the driver**\n"))
        self.assertIn("status", json.loads(result.stdout)["note"])

    def test_rerun_with_unchanged_inputs_does_nothing(self):
        self.seed_old_block(self.open_pr())
        self.rerun()
        self.assertEqual(len(self.body_patches()), 1)
        (self.stub / "gh-calls.jsonl").unlink()

        self.rerun()

        self.assertEqual(self.body_patches(), [])

    MENTION = (
        "Markers `<!-- lc:body -->`, `<!-- /lc:body -->`, `<!-- lc:status -->` and "
        "`<!-- /lc:status -->` are written inline here."
    )
    BODY_MARKERS = ("<!-- lc:body -->", "<!-- /lc:body -->")
    STATUS_MARKERS = ("<!-- lc:status -->", "<!-- /lc:status -->")

    def own_line_count(self, body, marker):
        return sum(1 for ln in body.split("\n") if ln.strip() == marker)

    def assert_marker_counts(self, body):
        for marker in self.BODY_MARKERS:
            self.assertEqual(self.own_line_count(body, marker), 1, marker)
        for marker in self.STATUS_MARKERS:
            self.assertEqual(self.own_line_count(body, marker), 0, marker)

    def test_first_push_with_inline_marker_mentions_keeps_each_marker_once_on_its_own_line(self):
        self.open_pr([description_record(body=self.MENTION)])

        body = self.body()
        self.assert_marker_counts(body)
        self.assertIn(self.MENTION, body)

    def test_resync_treats_inline_marker_mentions_as_text(self):
        record = description_record(body=f"{self.MENTION}\n\nlast paragraph")
        self.seed_old_block(self.open_pr([record]))

        self.rerun()

        body = self.body()
        self.assertEqual(body.count(self.MENTION), 1)
        self.assertEqual(body.count("last paragraph"), 1)
        self.assert_marker_counts(body)
        open_at = body.index("\n<!-- lc:body -->\n")
        close_at = body.index("\n<!-- /lc:body -->")
        self.assertLess(open_at, body.index(self.MENTION))
        self.assertLess(body.index("last paragraph"), close_at)



class OpenPrTimeoutTest(HangCase):
    def test_a_hung_git_fails_the_step_naming_the_command(self):
        self.feature_branch()
        self.hang("git", grandchild=True)

        result = self.run_limited("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("timed out", result.stderr)
        self.assertIn("git", result.stderr)

    def test_a_hung_gh_write_is_not_retried(self):
        self.feature_branch()
        sh("git", "push", "-u", "origin", "feat/x", cwd=self.work)
        self.hang("gh")

        result = self.run_limited("open-pr.py")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("timed out", result.stderr)
        writes = [c for c in self.calls("gh") if "-f" in c or "-F" in c or "-X" in c]
        self.assertLessEqual(len(writes), 1)


class IntroBlockTest(ScriptCase):
    OUTCOME = "Reviewers gain a summary and can then skip the ticket."
    TICKET = "https://jira.example/browse/AB-1 AB-1: the ticket"
    PARENT = "https://jira.example/browse/AB-0 AB-0: the parent"

    def record(self, name, value, label=None):
        return {"name": name, "label": label, "value": value}

    def set_records(self, records):
        if not any(r["name"] == "pr-description" for r in records):
            records = records + [description_record()]
        self.lc_show["inputs"]["item"] = records
        self.write_lc_show()

    def open_pr(self, records):
        self.feature_branch()
        self.gh_state["repo"] = {"squash_merge_commit_message": "COMMIT_MESSAGES"}
        self.write_gh_state()
        self.set_records(records)
        result = self.run_script("open-pr.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def full(self):
        return [
            self.record("pr-outcome", self.OUTCOME),
            self.record("jira", self.TICKET),
            self.record("jira", self.PARENT, "parent"),
        ]

    def body(self):
        return self.read_gh_state()["pulls"][0]["body"]

    def edit_body(self, body):
        state = self.read_gh_state()
        state["pulls"][0]["body"] = body
        self.gh_state = state
        self.write_gh_state()
        self.lc_show["runs"][0]["pr"] = state["pulls"][0]["html_url"]
        self.write_lc_show()
        (self.stub / "gh-calls.jsonl").unlink(missing_ok=True)
        (self.stub / "lc-calls.jsonl").unlink(missing_ok=True)

    def rerun(self):
        result = self.run_script("open-pr.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def body_patches(self):
        return [c for c in self.gh_calls() if c["method"] == "PATCH" and "body" in c["fields"]]

    def body_block(self):
        body = self.body()
        self.assertIn("<!-- lc:body -->", body)
        return body.split("<!-- lc:body -->\n", 1)[1].split("\n<!-- /lc:body -->", 1)[0]

    def test_first_push_ends_the_body_block_with_the_ticket_and_parent_lines(self):
        self.open_pr(self.full())

        lines = self.body().split("\n")
        self.assertEqual(lines[0], f"<!-- lc:item={self.item} -->")
        self.assertEqual(lines[1], "<!-- lc:body -->")
        self.assertEqual(
            self.body_block(),
            f"{DESCRIPTION_BODY}\n\n"
            "Ticket: [AB-1: the ticket](https://jira.example/browse/AB-1)\n"
            "Parent: [AB-0: the parent](https://jira.example/browse/AB-0)",
        )
        self.assertNotIn("lc:intro", self.body())
        self.assertEqual(len(self.lc_calls()), 1)
        self.assertEqual(self.lc_calls()[0][2], "pr")

    def test_no_ticket_writes_no_ticket_lines(self):
        self.open_pr([])

        self.assertEqual(self.body_block(), DESCRIPTION_BODY)
        self.assertNotIn("lc:intro", self.body())

    def test_the_outcome_never_renders_on_the_pr(self):
        self.open_pr([self.record("pr-outcome", self.OUTCOME)])

        self.assertEqual(self.body_block(), DESCRIPTION_BODY)
        self.assertNotIn(self.OUTCOME, self.body())
        self.assertNotIn("lc:intro", self.body())

        self.edit_body(self.body())
        self.rerun()

        self.assertNotIn(self.OUTCOME, self.body())

    def test_ticket_alone_renders_only_the_ticket_line(self):
        self.open_pr([self.record("jira", self.TICKET)])
        body = self.body()
        self.assertIn("Ticket: [AB-1: the ticket]", body)
        self.assertNotIn("Parent:", body)

    def test_parent_alone_renders_only_the_parent_line(self):
        self.open_pr([self.record("jira", self.PARENT, "parent")])
        body = self.body()
        self.assertIn("Parent: [AB-0: the parent]", body)
        self.assertNotIn("Ticket:", body)

    def test_a_malformed_jira_value_is_ignored_and_named_in_the_note(self):
        for value in ("ABC-123", "ftp://x title", "https://x/y"):
            with self.subTest(value=value):
                self.setUp()
                result = self.open_pr([self.record("jira", value)])
                body = self.body()
                self.assertIn("<!-- lc:body -->", body)
                self.assertNotIn("Ticket:", body)
                self.assertNotIn("lc:intro", body)
                self.assertIn("jira", json.loads(result.stdout)["note"])

    def test_resync_rewrites_the_ticket_lines_from_current_records(self):
        self.open_pr(self.full())
        edited = self.body().replace(DESCRIPTION_BODY, "operator edit")
        self.edit_body("above\n" + edited + "\nbelow")
        self.set_records([self.record("jira", self.TICKET)])

        self.rerun()

        after = self.body()
        self.assertIn(f"{DESCRIPTION_BODY}\n\nTicket:", after)
        self.assertNotIn("operator edit", after)
        self.assertNotIn("Parent:", after)
        self.assertTrue(after.startswith("above\n"))
        self.assertTrue(after.endswith("\nbelow"))

    def test_resync_adds_no_intro_block_to_a_body_that_has_only_the_body_block(self):
        self.open_pr([])
        self.edit_body(self.body())
        self.set_records([self.record("pr-outcome", self.OUTCOME), self.record("jira", self.TICKET)])

        self.rerun()

        self.assertIn("Ticket:", self.body_block())
        self.assertNotIn("lc:intro", self.body())
        self.assertNotIn(self.OUTCOME, self.body())

    def test_resync_removes_an_intro_block_left_by_an_earlier_version(self):
        self.open_pr(self.full())
        old = f"<!-- lc:intro -->\n{self.OUTCOME}\n<!-- /lc:intro -->\n"
        self.edit_body(self.body().replace("<!-- lc:body -->", old + "<!-- lc:body -->", 1))
        self.assertIn(old, self.body())

        self.rerun()

        self.assertIn(DESCRIPTION_BODY, self.body_block())
        self.assertNotIn("lc:intro", self.body())
        self.assertNotIn(self.OUTCOME, self.body())

    def test_ticket_is_left_out_when_the_squash_message_is_the_pr_body(self):
        self.feature_branch()
        self.gh_state["repo"] = {"squash_merge_commit_message": "PR_BODY"}
        self.write_gh_state()
        self.set_records(self.full())

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        body = self.body()
        self.assertIn(DESCRIPTION_BODY, body)
        self.assertNotIn("Ticket:", body)
        self.assertNotIn("Parent:", body)
        self.assertNotIn("jira.example", body)
        self.assertIn("left out", json.loads(result.stdout)["note"])

    def test_ticket_is_left_out_when_the_setting_cannot_be_read(self):
        self.feature_branch()
        self.gh_state["repo_error"] = True
        self.write_gh_state()
        self.set_records(self.full())

        result = self.run_script("open-pr.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        body = self.body()
        self.assertIn(DESCRIPTION_BODY, body)
        self.assertNotIn("jira.example", body)
        self.assertIn("could not be read", json.loads(result.stdout)["note"])

    def test_ticket_is_written_for_other_squash_settings(self):
        for setting in ("COMMIT_MESSAGES", "BLANK"):
            with self.subTest(setting=setting):
                self.setUp()
                self.feature_branch()
                self.gh_state["repo"] = {"squash_merge_commit_message": setting}
                self.write_gh_state()
                self.set_records(self.full())
                result = self.run_script("open-pr.py")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Ticket: [AB-1: the ticket]", self.body())

    def test_no_repo_read_without_a_jira_artifact(self):
        self.open_pr([self.record("pr-outcome", self.OUTCOME)])

        reads = [c for c in self.gh_calls() if c["method"] == "GET" and c["path"] == "repos/o/r"]
        self.assertEqual(reads, [])

    def test_a_spec_phase_pr_gets_no_intro_block(self):
        self.lc_show["phase"] = "spec"
        self.lc_show["runs"][0]["phase"] = "spec"
        self.open_pr(self.full())
        self.assertNotIn("lc:intro", self.body())

        self.edit_body(self.body())
        self.rerun()

        self.assertNotIn("lc:intro", self.body())

    def test_unclosed_intro_marker_is_skipped_and_noted(self):
        self.open_pr([])
        broken = self.body().replace("<!-- lc:body -->", "<!-- lc:intro -->\nhalf\n<!-- lc:body -->", 1)
        self.edit_body(broken)
        self.set_records([self.record("pr-outcome", self.OUTCOME)])

        result = self.rerun()

        self.assertEqual(self.body().count("<!-- lc:intro -->"), 1)
        self.assertIn("<!-- lc:intro -->\nhalf\n", self.body())
        self.assertNotIn(self.OUTCOME, self.body())
        self.assertIn("intro", json.loads(result.stdout)["note"])

    def test_a_body_without_markers_gets_no_intro_block(self):
        self.open_pr([])
        self.edit_body("written by a human")
        self.set_records(self.full())

        self.rerun()

        self.assertEqual(self.body(), "written by a human")
        self.assertEqual(self.body_patches(), [])

    def test_rerun_with_unchanged_inputs_does_nothing(self):
        self.open_pr(self.full())
        self.edit_body(self.body())

        self.rerun()

        self.assertEqual(self.body_patches(), [])
