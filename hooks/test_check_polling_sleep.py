"""check_polling_sleep.py 的測試：python -m unittest hooks/test_check_polling_sleep.py

依據：agents/fw-code-writer.md、fw-test-writer.md、fw-mutant-writer.md 都規定不用 sleep、until 輪詢；
fw-mutant-writer 在 controller !138 用 sleep 等背景工作 3 次（2026-12-18 記錄），規則文字沒擋住。
"""
import json
import os
import subprocess
import sys
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_polling_sleep.py")
sys.path.insert(0, HOOK_DIR)
import check_polling_sleep  # noqa: E402


def hook_input(command, agent_type="fw-mutant-writer", tool="Bash"):
    return {"tool_name": tool, "agent_type": agent_type, "tool_input": {"command": command}}


class BlockedTest(unittest.TestCase):
    def assert_blocked(self, command, **kwargs):
        self.assertIsNotNone(check_polling_sleep.decide(hook_input(command, **kwargs)), command)

    def test_plain_sleep_is_blocked(self):
        self.assert_blocked("sleep 30")

    def test_sleep_between_commands_is_blocked(self):
        self.assert_blocked("ctest --preset host-test; sleep 60; tail -3 ctest.log")

    def test_sleep_after_and_is_blocked(self):
        self.assert_blocked("cmake --build --preset host-test && sleep 5")

    def test_until_loop_is_blocked(self):
        self.assert_blocked("until grep -q done scratch_done.txt; do sleep 10; done")

    def test_until_without_sleep_is_blocked(self):
        self.assert_blocked("until [ -f out/done.flag ]\ndo\n  true\ndone")

    def test_while_loop_with_sleep_is_blocked(self):
        self.assert_blocked("while true; do sleep 2; done")

    def test_powershell_start_sleep_is_blocked(self):
        self.assert_blocked("Start-Sleep -Seconds 5", tool="PowerShell")

    def test_powershell_start_sleep_without_parameter_name_is_blocked(self):
        self.assert_blocked("Start-Sleep 5", tool="PowerShell")

    def test_powershell_wait_process_is_blocked(self):
        self.assert_blocked("Wait-Process -Id 64408 -Timeout 590", tool="PowerShell")

    def test_wait_process_wrapped_in_powershell_command_is_blocked(self):
        # 2026-12-22 實際的指令形式：從 Bash 用 powershell -Command 包起來等背景程序
        self.assert_blocked('powershell -NoProfile -Command "Wait-Process -Id 64408 -Timeout 590; date"')

    def test_start_sleep_wrapped_in_pwsh_short_option_is_blocked(self):
        self.assert_blocked("pwsh -c 'Start-Sleep 5'")

    def test_every_listed_agent_is_covered(self):
        for agent in ("fw-code-writer", "fw-test-writer", "fw-mutant-writer"):
            self.assert_blocked("sleep 5", agent_type=agent)

    def test_message_points_to_the_waiting_rule(self):
        message = check_polling_sleep.decide(hook_input("sleep 5"))
        self.assertIn("完成通知", message)


class AllowedTest(unittest.TestCase):
    def assert_allowed(self, command, **kwargs):
        self.assertIsNone(check_polling_sleep.decide(hook_input(command, **kwargs)), command)

    def test_word_sleep_as_an_argument_is_allowed(self):
        self.assert_allowed("grep -n sleep agents/fw-code-writer.md")

    def test_word_sleep_in_echo_is_allowed(self):
        self.assert_allowed('echo "no sleep here"')

    def test_wait_process_as_an_argument_is_allowed(self):
        self.assert_allowed("grep -n Wait-Process agents/fw-code-writer.md")

    def test_other_command_wrapped_in_powershell_command_is_allowed(self):
        self.assert_allowed('powershell -NoProfile -Command "Get-Process python"')

    def test_foreground_test_run_is_allowed(self):
        self.assert_allowed("ctest --preset host-test -j8 --output-junit out/host-test-junit.xml")

    def test_run_in_the_main_conversation_is_allowed(self):
        self.assertIsNone(check_polling_sleep.decide(
            {"tool_name": "Bash", "tool_input": {"command": "sleep 30"}}))

    def test_other_subagent_is_allowed(self):
        self.assert_allowed("sleep 30", agent_type="fw-reviewer")

    def test_other_tool_is_allowed(self):
        self.assertIsNone(check_polling_sleep.decide(
            {"tool_name": "Read", "agent_type": "fw-mutant-writer", "tool_input": {"command": "sleep 5"}}))

    def test_command_that_is_not_a_string_is_allowed(self):
        self.assertIsNone(check_polling_sleep.decide(
            {"tool_name": "Bash", "agent_type": "fw-mutant-writer", "tool_input": {"command": None}}))

    def test_sleep_inside_a_python_one_liner_is_allowed(self):
        # 只看 shell 的命令位置；python -c 裡的 time.sleep 不在這個 hook 的範圍
        self.assert_allowed('python -c "import time; time.sleep(1)"')


class MainTest(unittest.TestCase):
    def run_hook(self, payload, raw=None):
        data = raw if raw is not None else json.dumps(payload)
        return subprocess.run([sys.executable, HOOK], input=data, capture_output=True, text=True, encoding="utf-8")

    def test_blocked_command_exits_with_2_and_prints_the_message(self):
        result = self.run_hook(hook_input("sleep 30"))
        self.assertEqual(2, result.returncode)
        self.assertIn("sleep", result.stderr)

    def test_allowed_command_exits_with_0(self):
        self.assertEqual(0, self.run_hook(hook_input("ctest --preset host-test")).returncode)

    def test_broken_input_exits_with_0(self):
        self.assertEqual(0, self.run_hook(None, raw="not json").returncode)


if __name__ == "__main__":
    unittest.main()
