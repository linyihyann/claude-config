"""check_dispatch_rules.py 的測試：python -m unittest discover -s hooks -p "test_check_dispatch_rules.py" """
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_dispatch_rules.py")
sys.path.insert(0, HOOK_DIR)
import check_dispatch_rules  # noqa: E402

RULES = "D:\\claude-config\\references\\subagent-dispatch.md"


def tool_use(name, **tool_input):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": tool_input}]}}


COMPACT = {"type": "system", "subtype": "compact_boundary"}


class DispatchRulesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.transcript = os.path.join(folder.name, "session.jsonl")

    def decide(self, *records, subagent_type="fw-test-writer", tool="Agent"):
        with open(self.transcript, "w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return check_dispatch_rules.decide(self.hook_input(subagent_type, tool))

    def hook_input(self, subagent_type="fw-test-writer", tool="Agent"):
        return {"tool_name": tool, "transcript_path": self.transcript,
                "tool_input": {"subagent_type": subagent_type, "prompt": "p"}}

    def test_dispatch_without_reading_the_rules_is_blocked_with_the_path(self):
        self.assertIn("references/subagent-dispatch.md", self.decide())

    def test_every_firmware_subagent_is_checked(self):
        for name in ("fw-test-writer", "fw-code-writer", "fw-mutant-writer", "fw-reviewer"):
            with self.subTest(name):
                self.assertIsNotNone(self.decide(subagent_type=name))

    def test_dispatch_after_reading_the_rules_is_allowed(self):
        self.assertIsNone(self.decide(tool_use("Read", file_path=RULES)))

    def test_forward_slashes_and_other_case_are_the_same_file(self):
        self.assertIsNone(self.decide(tool_use("Read", file_path="d:/Claude-Config/references/subagent-dispatch.md")))

    def test_reading_before_a_compaction_does_not_count(self):
        self.assertIsNotNone(self.decide(tool_use("Read", file_path=RULES), COMPACT))

    def test_reading_again_after_a_compaction_is_allowed(self):
        self.assertIsNone(self.decide(tool_use("Read", file_path=RULES), COMPACT, tool_use("Read", file_path=RULES)))

    def test_text_that_mentions_a_compaction_does_not_reset(self):
        mention = {"type": "user", "message": {"content": "grep compact_boundary"}}
        self.assertIsNone(self.decide(tool_use("Read", file_path=RULES), mention))

    def test_reading_only_a_part_does_not_count(self):
        self.assertIsNotNone(self.decide(tool_use("Read", file_path=RULES, limit=20)))

    def test_reading_another_file_or_only_mentioning_the_name_does_not_count(self):
        self.assertIsNotNone(self.decide(tool_use("Read", file_path="D:/x/other.md"),
                                         tool_use("Bash", command="ls references/subagent-dispatch.md")))

    def test_other_subagents_and_tools_are_not_checked(self):
        self.assertIsNone(self.decide(subagent_type="general-purpose"))
        self.assertIsNone(self.decide(tool="Bash"))

    def test_broken_transcript_lines_are_skipped(self):
        with open(self.transcript, "w", encoding="utf-8") as handle:
            handle.write("{subagent-dispatch.md\n" + json.dumps(tool_use("Read", file_path=RULES)) + "\n")
        self.assertIsNone(check_dispatch_rules.decide(self.hook_input()))

    def run_hook(self, stdin_text):
        return subprocess.run([sys.executable, HOOK], input=stdin_text, capture_output=True, text=True,
                              encoding="utf-8", check=False)

    def test_process_exits_2_with_the_message_when_blocked(self):
        open(self.transcript, "w", encoding="utf-8").close()
        done = self.run_hook(json.dumps(self.hook_input()))
        self.assertEqual(done.returncode, 2)
        self.assertIn("subagent-dispatch.md", done.stderr)

    def test_process_lets_the_call_through_when_the_hook_itself_fails(self):
        self.assertEqual(self.run_hook("not json").returncode, 0)
        self.assertEqual(self.run_hook(json.dumps(self.hook_input())).returncode, 0)  # 沒有 transcript 檔


if __name__ == "__main__":
    unittest.main()
