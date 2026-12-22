"""check_local_mutate.py 的測試：python -m unittest hooks/test_check_local_mutate.py

依據：mutant 只由排程的 test:mutation 跑（使用者 2026-11-26 決定，2026-12-22 指定所有專案適用）。
本機跑得的只有不跑 mutant 的 --coverage、--reach、--help（ci-common toolkit/host-test/mutate.py
的 parse_args）。
"""
import json
import os
import subprocess
import sys
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_local_mutate.py")
sys.path.insert(0, HOOK_DIR)
import check_local_mutate  # noqa: E402


def decide(command, tool="Bash"):
    return check_local_mutate.decide({"tool_name": tool, "tool_input": {"command": command}})


class AsksBeforeRunningMutants(unittest.TestCase):

    def assert_asks(self, command, tool="Bash"):
        with self.subTest(command=command):
            self.assertIsNotNone(decide(command, tool))

    def test_the_run_that_the_checklist_asked_for(self):
        self.assert_asks("cd tools/test && python engine/mutate.py --filter lora-")

    def test_every_option_that_runs_mutants(self):
        self.assert_asks("python tools/test/engine/mutate.py")
        self.assert_asks("python tools/test/engine/mutate.py --changed origin/AB_Bank")
        self.assert_asks("python engine/mutate.py --kills-only")
        self.assert_asks("python engine/mutate.py --update --filter bank-")
        self.assert_asks("python3 -u engine/mutate.py --workspaces 4")

    def test_ways_of_starting_the_script(self):
        self.assert_asks(r"& python tools\test\engine\mutate.py --filter x", "PowerShell")
        self.assert_asks('py -3 "D:/a b/tools/test/engine/mutate.py"')
        self.assert_asks("timeout 600 python engine/mutate.py --filter x")
        self.assert_asks("HOSTCC=C:/MinGW/bin/gcc.exe python engine/mutate.py --filter x")
        self.assert_asks("for p in a b; do python engine/mutate.py --filter $p; done")
        self.assert_asks("out=$(python engine/mutate.py --filter x)")
        self.assert_asks("engine/mutate.py --filter x")

    def test_run_next_to_a_heredoc_or_a_harmless_run(self):
        self.assert_asks("cat <<'EOF' > a.txt && python engine/mutate.py --filter x\ntext\nEOF")
        self.assert_asks("python engine/mutate.py --coverage && python engine/mutate.py")


class LetsOtherCommandsThrough(unittest.TestCase):

    def assert_passes(self, command, tool="Bash"):
        with self.subTest(command=command):
            self.assertIsNone(decide(command, tool))

    def test_options_that_run_no_mutant(self):
        self.assert_passes("python tools/test/engine/mutate.py --coverage")
        self.assert_passes("python engine/mutate.py --reach --filter x > reach.txt 2>&1")
        self.assert_passes("python engine/mutate.py --help")
        self.assert_passes("python engine/mutate.py -h")
        self.assert_passes("python engine/mutate.py \\\n  --coverage")
        self.assert_passes("(cd tools/test && python engine/mutate.py --coverage)")

    def test_commands_that_only_name_the_script(self):
        self.assert_passes("grep -n add_argument engine/mutate.py")
        self.assert_passes("git diff origin/main -- tools/test/engine/mutate.py")
        self.assert_passes("python -m py_compile tools/test/engine/mutate.py")
        self.assert_passes("python -m unittest discover -p test_mutate.py")
        self.assert_passes("python tools/ci/crap.py engine/mutate.py")
        self.assert_passes('git commit -m "docs: 說明\n\npython engine/mutate.py --filter x"')
        self.assert_passes("cat > note.md <<'EOF'\npython engine/mutate.py --filter x\nEOF")

    def test_other_tools(self):
        self.assert_passes("python engine/mutate.py", "Read")


class HookProcess(unittest.TestCase):

    def run_hook(self, text):
        return subprocess.run([sys.executable, HOOK], input=text.encode("utf-8"),
                              capture_output=True, timeout=60)

    def test_asks_through_the_hook_protocol(self):
        payload = {"tool_name": "Bash", "tool_input": {"command": "python engine/mutate.py"}}
        result = self.run_hook(json.dumps(payload))
        self.assertEqual(0, result.returncode)
        output = json.loads(result.stdout.decode("utf-8"))["hookSpecificOutput"]
        self.assertEqual("PreToolUse", output["hookEventName"])
        self.assertEqual("ask", output["permissionDecision"])
        self.assertIn("排程", output["permissionDecisionReason"])

    def test_broken_input_passes(self):
        result = self.run_hook("not json")
        self.assertEqual(0, result.returncode)
        self.assertEqual(b"", result.stdout)


if __name__ == "__main__":
    unittest.main()
