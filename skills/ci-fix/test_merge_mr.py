"""merge_mr.py 的測試：python -m unittest skills/ci-fix/test_merge_mr.py

預期行為的依據：SKILL.md 第 6 步的五項、rules/auto-commit-push-mr.md 的只改文件例外。
"""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_mr  # noqa: E402

HEAD = "a" * 40
OLD = "b" * 40
TARGET_HEAD = "c" * 40
FORK_POINT = "d" * 40


def diffs(*paths):
    return [{"old_path": path, "new_path": path} for path in paths]


class FakeGitLab:
    def __init__(self):
        self.mr = {"state": "opened", "sha": HEAD, "merge_status": "can_be_merged",
                   "source_branch": "feat/x", "target_branch": "main"}
        self.mr_paths = ["src/a.c"]
        self.pipelines = [{"id": 7, "sha": HEAD, "status": "success"}]
        self.failed_jobs = []
        self.has_ci = True
        self.merge_base = TARGET_HEAD
        self.compare = {}
        self.writes = []

    def __call__(self, path, method="GET", fields=None):
        if method != "GET":
            self.writes.append((method, path, fields))
            if path.endswith("/merge"):
                self.mr["state"] = "merged"
            return {}
        if path.endswith("/changes"):
            return {"changes": diffs(*self.mr_paths), "overflow": False}
        if path.endswith("/pipelines"):
            return self.pipelines
        if "/jobs" in path:
            return self.failed_jobs
        if "/repository/files/" in path:
            if not self.has_ci:
                raise merge_mr.NotFound(path)
            return {}
        if "/repository/branches/" in path:
            return {"commit": {"id": TARGET_HEAD}}
        if "/repository/merge_base" in path:
            return {"id": self.merge_base}
        if "/repository/compare" in path:
            start = path.split("from=")[1].split("&")[0]
            return {"diffs": diffs(*self.compare[start]), "compare_timeout": False}
        return dict(self.mr)

    def merges(self):
        return [write for write in self.writes if write[1].endswith("/merge")]


def run(gitlab, *extra, sha=HEAD, manual_flag=("--no-manual-items",)):
    out = io.StringIO()
    argv = ["5", "--sha", sha, *manual_flag, *extra]
    with mock.patch.object(merge_mr, "request", gitlab), contextlib.redirect_stdout(out):
        code = merge_mr.main(argv)
    return code, out.getvalue()


class MergeTest(unittest.TestCase):
    def setUp(self):
        self.gitlab = FakeGitLab()

    def assert_refused(self, result, check_name):
        code, out = result
        self.assertEqual(code, 1, out)
        self.assertIn(f"FAIL {check_name}", out)
        self.assertEqual(self.gitlab.merges(), [])

    def test_all_checks_pass_merges_the_tested_sha_and_removes_source(self):
        code, out = run(self.gitlab)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.gitlab.merges(), [("PUT", "projects/:id/merge_requests/5/merge",
                                                 {"sha": HEAD, "should_remove_source_branch": "true"})])

    def test_running_pipeline_refuses(self):
        self.gitlab.pipelines = [{"id": 7, "sha": HEAD, "status": "running"}]
        self.assert_refused(run(self.gitlab), "pipeline")

    def test_no_pipeline_yet_refuses_when_repo_has_ci(self):
        self.gitlab.pipelines = []
        self.assert_refused(run(self.gitlab), "pipeline")

    def test_no_pipeline_merges_when_repo_has_no_ci(self):
        self.gitlab.pipelines = []
        self.gitlab.has_ci = False
        self.assertEqual(run(self.gitlab)[0], 0)

    def test_blocking_failed_job_refuses(self):
        self.gitlab.failed_jobs = [{"name": "build", "allow_failure": False}]
        self.assert_refused(run(self.gitlab), "pipeline")

    def test_allowed_failure_merges_and_is_reported(self):
        self.gitlab.failed_jobs = [{"name": "optional:lint", "allow_failure": True}]
        code, out = run(self.gitlab)
        self.assertEqual(code, 0, out)
        self.assertIn("optional:lint", out)

    def test_unmergeable_status_refuses(self):
        self.gitlab.mr["merge_status"] = "cannot_be_merged"
        self.assert_refused(run(self.gitlab), "merge_status")

    def test_source_head_moved_refuses(self):
        self.gitlab.mr["sha"] = OLD
        self.gitlab.compare[HEAD] = ["src/a.c"]
        self.assert_refused(run(self.gitlab), "head")

    def test_closed_mr_refuses(self):
        self.gitlab.mr["state"] = "closed"
        self.assert_refused(run(self.gitlab), "state")

    def test_without_manual_items_declaration_refuses(self):
        self.assert_refused(run(self.gitlab, manual_flag=()), "manual")

    def test_target_advanced_with_code_refuses(self):
        self.gitlab.merge_base = FORK_POINT
        self.gitlab.compare[FORK_POINT] = ["docs/a.md", "src/b.c"]
        self.assert_refused(run(self.gitlab), "target")

    def test_target_advanced_with_documents_only_merges(self):
        self.gitlab.merge_base = FORK_POINT
        self.gitlab.compare[FORK_POINT] = ["docs/a.md", "VERSION"]
        self.assertEqual(run(self.gitlab)[0], 0)

    def test_documents_pushed_after_the_passing_pipeline_merge(self):
        self.gitlab.pipelines = [{"id": 8, "sha": HEAD, "status": "running"},
                                 {"id": 7, "sha": OLD, "status": "success"}]
        self.gitlab.compare[OLD] = ["docs/a.html"]
        self.assertEqual(run(self.gitlab)[0], 0)

    def test_code_pushed_after_the_passing_pipeline_refuses(self):
        self.gitlab.pipelines = [{"id": 7, "sha": OLD, "status": "success"}]
        self.gitlab.compare[OLD] = ["src/a.c"]
        self.assert_refused(run(self.gitlab), "pipeline")

    def test_code_renamed_to_document_is_not_documents_only(self):
        self.gitlab.pipelines = [{"id": 7, "sha": HEAD, "status": "running"}]
        renamed = {"changes": [{"old_path": "src/a.c", "new_path": "docs/a.md"}], "overflow": False}
        original = self.gitlab.__call__

        def request(path, method="GET", fields=None):
            return renamed if path.endswith("/changes") else original(path, method, fields)

        with mock.patch.object(merge_mr, "request", request), contextlib.redirect_stdout(io.StringIO()):
            code = merge_mr.main(["5", "--sha", HEAD, "--no-manual-items"])
        self.assertEqual(code, 1)

    def test_documents_only_mr_merges_without_pipeline_and_cancels_running_ones(self):
        self.gitlab.mr_paths = ["README.md", "img/a.png"]
        self.gitlab.pipelines = [{"id": 7, "sha": HEAD, "status": "running"}]
        code, out = run(self.gitlab)
        self.assertEqual(code, 0, out)
        self.assertIn(("POST", "projects/:id/pipelines/7/cancel", None), self.gitlab.writes)

    def test_documents_only_mr_ignores_an_advanced_target(self):
        self.gitlab.mr_paths = ["README.md"]
        self.gitlab.merge_base = FORK_POINT
        self.gitlab.compare[FORK_POINT] = ["src/b.c"]
        self.assertEqual(run(self.gitlab)[0], 0)

    def test_dry_run_writes_nothing(self):
        code, out = run(self.gitlab, "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.gitlab.writes, [])

    def test_api_failure_exits_3_without_merging(self):
        def request(path, method="GET", fields=None):
            raise RuntimeError("500")

        with mock.patch.object(merge_mr, "request", request), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(merge_mr.main(["5", "--sha", HEAD, "--no-manual-items"]), 3)

    def test_short_sha_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            merge_mr.main(["5", "--sha", "a", "--no-manual-items"])


if __name__ == "__main__":
    unittest.main()
