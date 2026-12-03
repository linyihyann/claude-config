"""remind_ci_fix.py 的測試：python -m unittest hooks/test_remind_ci_fix.py"""
import json
import os
import subprocess
import sys
import unittest

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "remind_ci_fix.py")


def run_hook(tool_name, command, response):
    payload = {"tool_name": tool_name, "tool_input": {"command": command}, "tool_response": response}
    done = subprocess.run(
        [sys.executable, HOOK], input=json.dumps(payload),
        capture_output=True, text=True, encoding="utf-8",
    )
    return done.returncode, done.stdout


class RemindCiFixTest(unittest.TestCase):
    def test_mr_create_success_reminds(self):
        code, out = run_hook("Bash", 'glab mr create --title "x" --yes',
                             {"stdout": "https://rdgitlab.com/louis/r/-/merge_requests/84"})
        self.assertEqual(code, 0)
        self.assertIn("ci-fix", json.loads(out)["hookSpecificOutput"]["additionalContext"])

    def test_mr_create_reminds_to_open_issues_for_suggested_fixes(self):
        code, out = run_hook("Bash", 'glab mr create --title "x" --yes',
                             {"stdout": "https://rdgitlab.com/louis/r/-/merge_requests/84"})
        context = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("建議修正", context)
        self.assertIn("另開 #N", context)
        self.assertIn("after-review.md", context)

    def test_api_create_also_reminds_to_open_issues(self):
        cmd = 'glab api -X POST projects/130/merge_requests -f title=x'
        code, out = run_hook("PowerShell", cmd, {"stdout": '{"iid":5,"web_url":".../merge_requests/5"}'})
        self.assertIn("另開 #N", out)

    def test_mr_create_failure_is_silent(self):
        code, out = run_hook("Bash", "glab mr create --yes", {"stdout": "", "stderr": "404 Not Found"})
        self.assertEqual((code, out), (0, ""))

    def test_merge_command_is_silent(self):
        cmd = 'glab api -X PUT "projects/:id/merge_requests/84/merge" -f sha=abc -f should_remove_source_branch=true'
        code, out = run_hook("Bash", cmd, {"stdout": '{"iid":84,"state":"merged"}'})
        self.assertEqual((code, out), (0, ""))

    def test_api_create_for_ci_common_reminds(self):
        cmd = 'glab api -X POST projects/130/merge_requests -f title=x'
        code, out = run_hook("PowerShell", cmd, {"stdout": '{"iid":5,"web_url":".../merge_requests/5"}'})
        self.assertEqual(code, 0)
        self.assertIn("ci-fix", out)

    def test_open_mr_script_create_reminds(self):
        cmd = 'python D:/claude-config/skills/open-mr/open_mr.py create --target main --body b.md --title x'
        out_json = '{"iid": 9, "web_url": "https://rdgitlab.com/louis/r/-/merge_requests/9"}'
        code, out = run_hook("Bash", cmd, {"stdout": out_json})
        self.assertEqual(code, 0)
        self.assertIn("ci-fix", out)

    def test_open_mr_script_check_is_silent(self):
        cmd = 'python D:/claude-config/skills/open-mr/open_mr.py check --target main --body b.md'
        code, out = run_hook("Bash", cmd, {"stdout": "merge_requests/9"})
        self.assertEqual((code, out), (0, ""))

    def test_open_mr_script_create_failure_is_silent(self):
        cmd = 'python D:/claude-config/skills/open-mr/open_mr.py create --target main --body b.md --title x'
        code, out = run_hook("Bash", cmd, {"stdout": "[FAIL] 分支：目前在 main"})
        self.assertEqual((code, out), (0, ""))

    def test_unrelated_command_is_silent(self):
        code, out = run_hook("Bash", "git status", {"stdout": "merge_requests/1"})
        self.assertEqual((code, out), (0, ""))

    def test_other_tool_is_silent(self):
        code, out = run_hook("Edit", "glab mr create", {"stdout": "merge_requests/1"})
        self.assertEqual((code, out), (0, ""))

    def test_bad_input_passes(self):
        done = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
