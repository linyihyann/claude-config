"""check_scratch_location.py 的測試：python -m unittest hooks/test_check_scratch_location.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_scratch_location.py")
sys.path.insert(0, HOOK_DIR)
import check_scratch_location  # noqa: E402


def hook_input(command, cwd, agent_type="fw-code-writer", tool="Bash"):
    return {"tool_name": tool, "agent_type": agent_type, "cwd": cwd,
            "tool_input": {"command": command}}


class Fixture(unittest.TestCase):
    """tmp/
         projects/            不是 repo（對應 D:/01. Project）
         projects/repo/.git   repo
         projects/repo/tools/test   repo 裡的 build 目錄
         claude/s/1/scratchpad      scratchpad
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = os.path.realpath(self.tmp.name)
        self.projects = os.path.join(base, "projects")
        self.repo = os.path.join(self.projects, "repo")
        self.build = os.path.join(self.repo, "tools", "test")
        self.scratchpad = os.path.join(base, "claude", "s", "1", "scratchpad")
        for path in (os.path.join(self.repo, ".git"), self.build, self.scratchpad):
            os.makedirs(path)

    def tearDown(self):
        self.tmp.cleanup()

    def fwd(self, path):
        return path.replace("\\", "/")


class DecideTest(Fixture):
    def test_scratch_log_in_non_repo_parent_is_blocked(self):
        # 2026-12-07 的實際寫法：cd 到 D:/01. Project（不是 repo）再寫 scratch_*.log
        command = f'cd "{self.fwd(self.projects)}" && cmake --build . > scratch_build.log 2>&1'
        self.assertIsNotNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_scratch_log_with_absolute_path_outside_repo_is_blocked(self):
        command = f"ctest > {self.fwd(self.projects)}/scratch_ctest.log"
        self.assertIsNotNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_relative_path_that_escapes_the_repo_is_blocked(self):
        # tools/test 往上三層是 projects/ 的上一層，已在 repo 外
        command = "ctest > ../../../scratch_ctest.log"
        self.assertIsNotNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_scratch_log_in_scratchpad_is_allowed(self):
        command = f"ctest > {self.fwd(self.scratchpad)}/scratch_ctest.log"
        self.assertIsNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_scratch_log_in_repo_build_directory_is_allowed(self):
        command = "ctest > scratch_ctest.log"
        self.assertIsNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_cd_into_repo_then_scratch_log_is_allowed(self):
        command = f'cd "{self.fwd(self.build)}" && ctest > scratch_ctest.log'
        self.assertIsNone(check_scratch_location.decide(hook_input(command, self.projects)))

    def test_cd_back_out_of_repo_is_blocked(self):
        command = f'cd "{self.fwd(self.build)}" && cd "{self.fwd(self.projects)}" && ctest > scratch_x.log'
        self.assertIsNotNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_scratch_path_after_semicolon_is_blocked(self):
        command = f'cd "{self.fwd(self.projects)}"; cat scratch_done.txt'
        self.assertIsNotNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_command_without_scratch_file_is_allowed(self):
        command = f'cd "{self.fwd(self.projects)}" && ls'
        self.assertIsNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_scratchpad_directory_name_alone_is_not_a_scratch_file(self):
        command = f"cat {self.fwd(self.scratchpad)}/host.log"
        self.assertIsNone(check_scratch_location.decide(hook_input(command, self.projects)))

    def test_path_with_variable_cannot_be_judged_and_is_allowed(self):
        self.assertIsNone(check_scratch_location.decide(hook_input("ctest > $S/scratch_a.log", self.projects)))

    def test_cd_to_unresolvable_directory_is_allowed(self):
        command = "cd $PROJ && ctest > scratch_a.log"
        self.assertIsNone(check_scratch_location.decide(hook_input(command, self.projects)))

    def test_msys_style_drive_path_is_resolved(self):
        if os.name != "nt":
            self.skipTest("MSYS 路徑只在 Windows")
        drive, rest = os.path.splitdrive(self.projects)
        msys = "/" + drive[0].lower() + rest.replace("\\", "/")
        command = f'cd "{msys}" && ctest > scratch_a.log'
        self.assertIsNotNone(check_scratch_location.decide(hook_input(command, self.build)))

    def test_other_agent_types_are_not_checked(self):
        command = f'cd "{self.fwd(self.projects)}" && ctest > scratch_a.log'
        for agent in (None, "fw-test-writer", "fw-reviewer"):
            self.assertIsNone(check_scratch_location.decide(hook_input(command, self.build, agent_type=agent)))

    def test_other_tools_are_not_checked(self):
        command = f'cd "{self.fwd(self.projects)}" && ctest > scratch_a.log'
        self.assertIsNone(check_scratch_location.decide(hook_input(command, self.build, tool="Read")))

    def test_powershell_tool_is_checked(self):
        command = f"ctest > {self.fwd(self.projects)}/scratch_a.log"
        self.assertIsNotNone(check_scratch_location.decide(hook_input(command, self.build, tool="PowerShell")))

    def test_block_message_names_the_file_and_the_scratchpad_rule(self):
        command = f'cd "{self.fwd(self.projects)}" && ctest > scratch_a.log'
        message = check_scratch_location.decide(hook_input(command, self.build))
        self.assertIn("scratch_a.log", message)
        self.assertIn("scratchpad", message)


class MalformedInputTest(unittest.TestCase):
    def test_missing_fields_are_allowed(self):
        for data in ({}, {"tool_name": "Bash", "agent_type": "fw-code-writer"},
                     {"tool_name": "Bash", "agent_type": "fw-code-writer", "tool_input": "x"},
                     {"tool_name": "Bash", "agent_type": "fw-code-writer", "tool_input": {"command": 5}}):
            self.assertIsNone(check_scratch_location.decide(data))


class MainTest(Fixture):
    def run_hook(self, stdin):
        return subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True,
                              text=True, encoding="utf-8")

    def test_blocked_command_exits_2_with_message_on_stderr(self):
        command = f'cd "{self.fwd(self.projects)}" && ctest > scratch_a.log'
        done = self.run_hook(json.dumps(hook_input(command, self.build)))
        self.assertEqual(done.returncode, 2)
        self.assertIn("scratch_a.log", done.stderr)

    def test_allowed_command_exits_0(self):
        done = self.run_hook(json.dumps(hook_input("ctest > scratch_a.log", self.build)))
        self.assertEqual(done.returncode, 0)

    def test_broken_json_is_allowed(self):
        self.assertEqual(self.run_hook("{not json").returncode, 0)

    def test_empty_stdin_is_allowed(self):
        self.assertEqual(self.run_hook("").returncode, 0)


if __name__ == "__main__":
    unittest.main()
