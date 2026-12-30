"""check_board_test_analysis.py 的測試：python -m unittest discover -s hooks -p "test_check_board_test_analysis.py" """
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_board_test_analysis.py")
sys.path.insert(0, HOOK_DIR)
import check_board_test_analysis as hook  # noqa: E402

SESSION = "session-a"
ANALYST = "bench-log-analyst"


def ended_pid():
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    process.wait()
    return process.pid


class BoardTestAnalysisTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "04. Test Report"
        self.root.mkdir()

    def add_run(self, name="controller-20261230-150000", status="failed", session=SESSION, expected_failure="",
                pid=0, started=None):
        run_folder = self.root / name
        run_folder.mkdir()
        (run_folder / "report.html").write_text("report", encoding="utf-8")
        (run_folder / "result.json").write_text(json.dumps({
            "status": status, "expected_failure": expected_failure, "session": session, "pid": pid,
            "started": (started or datetime.now()).isoformat()}), encoding="utf-8")
        return run_folder

    def stop(self, session=SESSION, **fields):
        return hook.decide({"hook_event_name": "Stop", "session_id": session, **fields}, self.root)

    def start(self, session="session-b"):
        return hook.decide({"hook_event_name": "SessionStart", "session_id": session, "source": "startup"}, self.root)

    def analyst_ends(self, run_folder, declared=None, read="report.html", agent_type=ANALYST):
        transcript = self.root.parent / "agent.jsonl"
        content = [{"type": "tool_use", "name": "Read", "input": {"file_path": str(run_folder / read)}}] if read else []
        transcript.write_text(json.dumps({"type": "assistant", "message": {"content": content}}) + "\n", encoding="utf-8")
        return hook.decide({
            "hook_event_name": "SubagentStop", "session_id": SESSION, "agent_type": agent_type,
            "agent_transcript_path": str(transcript),
            "last_assistant_message": f"```\n報告資料夾：{declared or run_folder}\n分類：韌體\n```"}, self.root)

    def assert_blocked(self, decision, run_folder):
        self.assertEqual(decision["decision"], "block")
        self.assertIn(str(run_folder), decision["reason"])
        self.assertIn(ANALYST, decision["reason"])

    def test_failed_run_blocks_the_end_of_the_turn(self):
        run_folder = self.add_run()
        self.assert_blocked(self.stop(), run_folder)

    def test_run_that_could_not_start_blocks(self):
        run_folder = self.add_run(status="not_run")
        self.assert_blocked(self.stop(), run_folder)

    def test_passed_run_does_not_block(self):
        self.add_run(status="passed")
        self.assertIsNone(self.stop())

    def test_expected_failure_does_not_block(self):
        self.add_run(expected_failure="修正前的版本")
        self.assertIsNone(self.stop())

    def test_pass_of_a_run_that_had_to_fail_blocks(self):
        run_folder = self.add_run(status="passed", expected_failure="修正前的版本")
        self.assert_blocked(self.stop(), run_folder)

    def test_run_that_had_to_fail_but_could_not_start_blocks(self):
        run_folder = self.add_run(status="not_run", expected_failure="修正前的版本")
        self.assert_blocked(self.stop(), run_folder)

    def test_run_of_another_session_does_not_block(self):
        self.add_run(session="session-b")
        self.add_run(name="controller-by-hand", session="")
        self.assertIsNone(self.stop())

    def test_run_still_going_does_not_block(self):
        self.add_run(status="running", pid=os.getpid())
        self.assertIsNone(self.stop())

    def test_run_whose_process_is_gone_blocks(self):
        run_folder = self.add_run(status="running", pid=ended_pid())
        self.assert_blocked(self.stop(), run_folder)

    def test_process_started_after_the_run_is_another_one(self):
        run_folder = self.add_run(status="running", pid=os.getpid(), started=datetime.now() - timedelta(days=1))
        self.assert_blocked(self.stop(), run_folder)

    def test_analysis_going_on_does_not_block(self):
        self.add_run()
        task = {"id": "1", "type": "subagent", "status": "running", "agent_type": ANALYST}
        self.assertIsNone(self.stop(background_tasks=[task]))

    def test_other_background_work_does_not_replace_the_analysis(self):
        run_folder = self.add_run()
        tasks = [{"id": "1", "type": "subagent", "status": "running", "agent_type": "Explore"},
                 {"id": "2", "type": "shell", "status": "running", "command": "x"}]
        self.assert_blocked(self.stop(background_tasks=tasks), run_folder)

    def test_analysed_run_does_not_block_and_keeps_the_answer(self):
        run_folder = self.add_run()
        self.analyst_ends(run_folder)
        self.assertIsNone(self.stop())
        self.assertIn("分類：韌體", (run_folder / "analysis.md").read_text(encoding="utf-8"))

    def test_another_agent_does_not_count(self):
        run_folder = self.add_run()
        self.analyst_ends(run_folder, agent_type="Explore")
        self.assert_blocked(self.stop(), run_folder)

    def test_run_the_analyst_did_not_open_is_not_analysed(self):
        run_folder = self.add_run()
        self.analyst_ends(run_folder, read=None)
        self.assert_blocked(self.stop(), run_folder)

    def test_run_read_only_for_comparison_is_not_analysed(self):
        compared = self.add_run()
        analysed = self.add_run(name="controller-20261230-160000")
        self.analyst_ends(compared, declared=analysed)
        self.assert_blocked(self.stop(), compared)

    def test_analysis_of_one_run_leaves_the_other(self):
        first = self.add_run()
        second = self.add_run(name="controller-20261230-160000")
        self.analyst_ends(first)
        decision = self.stop()
        self.assert_blocked(decision, second)
        self.assertNotIn(str(first), decision["reason"])

    def test_gives_up_after_three_requests_and_the_next_session_lists_it(self):
        run_folder = self.add_run()
        for _ in range(3):
            self.assert_blocked(self.stop(stop_hook_active=True), run_folder)
        self.assertIsNone(self.stop(stop_hook_active=True))
        self.assertIn(str(run_folder), self.start()["hookSpecificOutput"]["additionalContext"])

    def test_new_session_lists_only_runs_without_analysis(self):
        left_over = self.add_run(session="")
        analysed = self.add_run(name="controller-20261230-160000")
        self.analyst_ends(analysed)
        self.add_run(name="controller-20261230-170000", status="passed")
        text = self.start()["hookSpecificOutput"]["additionalContext"]
        self.assertIn(str(left_over), text)
        self.assertNotIn(str(analysed), text)
        self.assertNotIn("170000", text)

    def test_new_session_without_open_runs_says_nothing(self):
        self.assertIsNone(self.start())

    def test_folders_without_a_readable_result_are_passed_over(self):
        (self.root / "old report").mkdir()
        (self.root / "broken").mkdir()
        (self.root / "broken" / "result.json").write_text("{", encoding="utf-8")
        run_folder = self.add_run()
        self.assert_blocked(self.stop(), run_folder)

    def test_computer_without_the_report_folder(self):
        self.assertIsNone(hook.decide({"hook_event_name": "Stop", "session_id": SESSION}, self.root / "none"))

    def test_script_reads_utf8_and_prints_ascii(self):
        run_folder = self.add_run()
        hook_input = json.dumps({"hook_event_name": "Stop", "session_id": SESSION, "last_assistant_message": "測試"},
                                ensure_ascii=False).encode("utf-8")
        done = subprocess.run([sys.executable, HOOK, str(self.root)], input=hook_input, capture_output=True)
        self.assertEqual(done.returncode, 0)
        self.assert_blocked(json.loads(done.stdout.decode("ascii")), run_folder)

    def test_script_lets_go_on_bad_input(self):
        done = subprocess.run([sys.executable, HOOK, str(self.root)], input=b"{", capture_output=True)
        self.assertEqual((done.returncode, done.stdout), (0, b""))


if __name__ == "__main__":
    unittest.main()
