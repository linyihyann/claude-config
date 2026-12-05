"""check_review_cwd.py 的測試：python -m unittest hooks/test_check_review_cwd.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_review_cwd.py")
sys.path.insert(0, HOOK_DIR)
import check_review_cwd  # noqa: E402


def hook_input(args, cwd="D:/repo/a", agent_type="fw-reviewer", skill="code-review", tool="Skill"):
    return {"tool_name": tool, "agent_type": agent_type, "cwd": cwd,
            "tool_input": {"skill": skill, "args": args}}


def toplevel(path):
    return lambda cwd: path


class DecideTest(unittest.TestCase):
    def test_repo_equal_to_cwd_toplevel_is_allowed(self):
        message = check_review_cwd.decide(hook_input("high 6f1e71c..HEAD repo=D:/repo/a"),
                                          toplevel("D:/repo/a"))
        self.assertIsNone(message)

    def test_repo_with_backslashes_and_other_case_is_allowed(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD repo=D:\\Repo\\A"),
                                          toplevel("d:/repo/a"))
        self.assertIsNone(message)

    def test_quoted_repo_path_with_a_space_is_allowed(self):
        message = check_review_cwd.decide(hook_input('high x..HEAD repo="D:/01. Project/a"'),
                                          toplevel("D:/01. Project/a"))
        self.assertIsNone(message)

    def test_unquoted_repo_path_with_a_space_at_the_end_is_allowed(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD repo=D:/01. Project/a"),
                                          toplevel("D:/01. Project/a"))
        self.assertIsNone(message)

    def test_unquoted_repo_path_with_a_space_for_another_repo_is_blocked_with_the_whole_path(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD repo=D:/01. Project/b"),
                                          toplevel("D:/01. Project/a"))
        self.assertIn("D:/01. Project/b", message)

    def test_unquoted_repo_path_without_a_space_before_other_arguments_is_allowed(self):
        message = check_review_cwd.decide(hook_input("repo=D:/repo/a high x..HEAD"),
                                          toplevel("D:/repo/a"))
        self.assertIsNone(message)

    def test_missing_repo_message_shows_the_quoted_form(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD"), toplevel("D:/repo/a"))
        self.assertIn('repo="D:/01. Project/', message)

    def test_repo_different_from_cwd_toplevel_is_blocked(self):
        message = check_review_cwd.decide(hook_input("high 6f1e71c..HEAD repo=D:/repo/b"),
                                          toplevel("D:/repo/a"))
        self.assertIn("D:/repo/a", message)

    def test_blocked_message_says_to_review_the_diff_by_hand(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD repo=D:/repo/b"),
                                          toplevel("D:/repo/a"))
        self.assertIn("code-review 未跑", message)

    def test_missing_repo_argument_is_blocked(self):
        message = check_review_cwd.decide(hook_input("high 6f1e71c..HEAD"), toplevel("D:/repo/a"))
        self.assertIn("repo=", message)

    def test_cwd_that_is_not_a_git_repo_is_blocked(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD repo=D:/repo/a"),
                                          toplevel(None))
        self.assertIsNotNone(message)

    def test_other_agent_is_allowed(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD", agent_type="fw-code-writer"),
                                          toplevel("D:/repo/a"))
        self.assertIsNone(message)

    def test_main_conversation_without_agent_type_is_allowed(self):
        payload = hook_input("high x..HEAD")
        del payload["agent_type"]
        self.assertIsNone(check_review_cwd.decide(payload, toplevel("D:/repo/a")))

    def test_other_skill_is_allowed(self):
        message = check_review_cwd.decide(hook_input("x", skill="fw-review"), toplevel("D:/repo/a"))
        self.assertIsNone(message)

    def test_plugin_prefixed_code_review_is_checked(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD", skill="plugin:code-review"),
                                          toplevel("D:/repo/a"))
        self.assertIsNotNone(message)

    def test_other_tool_is_allowed(self):
        message = check_review_cwd.decide(hook_input("high x..HEAD", tool="Bash"),
                                          toplevel("D:/repo/a"))
        self.assertIsNone(message)


class HookProcessTest(unittest.TestCase):
    def run_hook(self, stdin_text):
        return subprocess.run([sys.executable, HOOK], input=stdin_text,
                              capture_output=True, text=True, encoding="utf-8")

    def test_wrong_repo_exits_with_2_and_prints_the_reason(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["git", "init", "-q", folder], check=True)
            payload = hook_input("high x..HEAD repo=D:/somewhere/else", cwd=folder)
            done = self.run_hook(json.dumps(payload))
        self.assertEqual((2, True), (done.returncode, "code-review 未跑" in done.stderr))

    def test_right_repo_exits_with_0(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["git", "init", "-q", folder], check=True)
            payload = hook_input(f'high x..HEAD repo="{folder}"', cwd=folder)
            done = self.run_hook(json.dumps(payload))
        self.assertEqual(0, done.returncode)

    def test_broken_input_is_allowed(self):
        self.assertEqual(0, self.run_hook("not json").returncode)


if __name__ == "__main__":
    unittest.main()
