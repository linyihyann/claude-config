"""wait_pipeline.py 的測試：python -m unittest skills/ci-fix/test_wait_pipeline.py"""
import contextlib
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wait_pipeline  # noqa: E402

RUNNING = {"id": 9, "sha": "abc123", "status": "running", "web_url": "u"}


def fake_api(mr_state, pipelines):
    def api(path):
        if path.endswith("/pipelines"):
            return pipelines
        return {"state": mr_state, "merge_status": "can_be_merged"}
    return api


def run_main(api):
    out = io.StringIO()
    argv = ["wait_pipeline.py", "5", "--sha", "abc123", "--interval", "0"]
    with mock.patch.object(wait_pipeline, "api", api), mock.patch.object(sys, "argv", argv), \
            contextlib.redirect_stdout(out):
        code = wait_pipeline.main()
    return code, out.getvalue()


class ClosedMrTest(unittest.TestCase):
    def test_closed_mr_exits_even_while_pipeline_is_running(self):
        code, out = run_main(fake_api("closed", [RUNNING]))
        result = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(result["mr_state"], "closed")
        self.assertEqual(result["status"], "running")

    def test_closed_mr_without_pipeline_reports_none(self):
        code, out = run_main(fake_api("closed", []))
        result = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "none")
        self.assertEqual(result["mr_state"], "closed")

    def test_open_mr_keeps_waiting_until_pipeline_is_terminal(self):
        calls = {"n": 0}
        done = dict(RUNNING, status="success")

        def api(path):
            if path.endswith("/pipelines"):
                calls["n"] += 1
                return [RUNNING] if calls["n"] == 1 else [done]
            if "/jobs" in path:
                return []
            return {"state": "opened", "merge_status": "can_be_merged"}

        with mock.patch.object(wait_pipeline.time, "sleep"):
            code, out = run_main(api)
        result = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["mr_state"], "opened")
        self.assertEqual(calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
