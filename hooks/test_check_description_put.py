"""check_description_put.py 的測試：python -m unittest hooks/test_check_description_put.py

依據：2026-12-16 bootloader #35 內文被 glab PUT 清空。改 issue／MR 內文一律走 tools/put_description.py。
"""
import json
import os
import subprocess
import sys
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_description_put.py")
sys.path.insert(0, HOOK_DIR)
import check_description_put as hook  # noqa: E402


def payload(command, tool="Bash"):
    return {"tool_name": tool, "tool_input": {"command": command}}


BLOCKED = [
    'glab api projects/137/issues/35 -X PUT -F "description=@desc35.md"',
    'glab api -X PUT projects/:id/merge_requests/70 -f description="x"',
    "glab api --method PUT projects/137/issues/34 --raw-field description=abc",
    'glab api projects/137/issues/35 -XPUT -F description=@f.md',
    "cd x && glab api projects/137/merge_requests/70 -X PUT -F description=@a.md > out.json",
    "glab api projects/137/issues/35?foo=1 -X PUT -f description=x",
    "glab issue update 34 --description 新內文",
    "glab mr update 70 -d 新內文",
    "glab api projects/137/issues/35 -X PUT --input body.json",
    "glab api projects/137/merge_requests/70 -X PATCH --input body.json",
]
ALLOWED = [
    "glab api -X PUT projects/:id/merge_requests/70/merge -f sha=abc -f should_remove_source_branch=true",
    "glab api projects/137/issues/34/notes -f body=留言",
    "glab api projects/137/issues/34",
    "glab api projects/137/issues/34 -X PUT -f state_event=close",
    "glab api projects/137/issues/34 -X PUT -f labels=P2,needs-hardware",
    "glab api -X POST projects/:id/merge_requests -f title=t -f description=d -f source_branch=b",
    "glab api -X POST projects/137/issues -f title=t -f description=d",
    "python D:/claude-config/tools/put_description.py 137 issues 35 desc.md",
    "glab issue view 34",
    "glab mr update 70 --title 新標題",
    "git commit -m 'glab issue update 34 --description'",
]


class DecideTest(unittest.TestCase):
    def test_blocked_commands(self):
        for command in BLOCKED:
            with self.subTest(command=command):
                message = hook.decide(payload(command))
                self.assertIsNotNone(message)
                self.assertIn("put_description.py", message)

    def test_powershell_is_checked_too(self):
        self.assertIsNotNone(hook.decide(payload(BLOCKED[0], tool="PowerShell")))

    def test_allowed_commands(self):
        for command in ALLOWED:
            with self.subTest(command=command):
                self.assertIsNone(hook.decide(payload(command)))

    def test_other_tools_pass(self):
        self.assertIsNone(hook.decide(payload(BLOCKED[0], tool="Write")))

    def test_malformed_input_passes(self):
        self.assertIsNone(hook.decide({"tool_name": "Bash", "tool_input": None}))
        self.assertIsNone(hook.decide({"tool_name": "Bash", "tool_input": {"command": 3}}))


class MainTest(unittest.TestCase):
    def run_hook(self, stdin):
        return subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True,
                              text=True, encoding="utf-8")

    def test_blocked_exits_2_with_message_on_stderr(self):
        done = self.run_hook(json.dumps(payload(BLOCKED[0])))
        self.assertEqual(done.returncode, 2)
        self.assertIn("put_description.py", done.stderr)

    def test_allowed_exits_0(self):
        self.assertEqual(self.run_hook(json.dumps(payload(ALLOWED[0]))).returncode, 0)

    def test_hook_error_passes(self):
        self.assertEqual(self.run_hook("not json").returncode, 0)


if __name__ == "__main__":
    unittest.main()
