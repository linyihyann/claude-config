"""check_ctest_filter.py 的測試：python -m unittest hooks/test_check_ctest_filter.py

依據：CTest 以測試函式名稱登記（ci-common toolkit/host-test/discover_tests.cmake），`ctest -R` 比對的
是函式名稱，不是檔名。拿檔名去篩而選不到整個檔案的測試，出現過 3 次（controller 2026-12-15、
2026-12-21，bootloader 2026-12-22），規則文字沒擋住。
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_ctest_filter.py")
sys.path.insert(0, HOOK_DIR)
import check_ctest_filter  # noqa: E402

# 函式名稱和檔名不同的測試檔（bootloader 的 test_lora_link.c 就是這樣）
LINK_SOURCE = """
void test_link_rx_done_is_read(void)
{
}

void test_link_tx_done_rearms(void)
{
}
"""
# 函式名稱以檔名開頭的測試檔：拿檔名當 -R 會選到整個檔案
IRQ_SOURCE = """
void test_lora_irq_rx_done(void)
{
}

void test_lora_irq_tx_done(void)
{
}
"""
# 只有一部分函式以檔名開頭
UART_SOURCE = """
void test_uart_send(void)
{
}

void test_lora_rx_waits_for_ack(void)
{
}
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class RepoCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name
        self.repo = os.path.join(self.root, "repo")
        self.test_dir = os.path.join(self.repo, "tools", "test")
        tests = os.path.join(self.test_dir, "tests")
        write(os.path.join(tests, "test_lora_link.c"), LINK_SOURCE)
        write(os.path.join(tests, "test_lora_irq.c"), IRQ_SOURCE)
        write(os.path.join(tests, "test_uart.c"), UART_SOURCE)

    def decide(self, command, cwd=None, tool="Bash"):
        return check_ctest_filter.decide(
            {"tool_name": tool, "cwd": cwd or self.test_dir, "tool_input": {"command": command}})

    def assert_blocked(self, command, **kwargs):
        self.assertIsNotNone(self.decide(command, **kwargs), command)

    def assert_allowed(self, command, **kwargs):
        self.assertIsNone(self.decide(command, **kwargs), command)


class BlockedTest(RepoCase):
    def test_file_name_that_selects_no_test_is_blocked(self):
        self.assert_blocked("ctest --preset host-test -R test_lora_link")

    def test_anchored_file_name_is_blocked(self):
        self.assert_blocked("ctest --preset host-test -R ^test_lora_link")

    def test_quoted_file_name_is_blocked(self):
        self.assert_blocked('ctest --preset host-test -R "test_lora_link"')

    def test_long_option_is_blocked(self):
        self.assert_blocked("ctest --preset host-test --tests-regex test_lora_link")

    def test_file_name_that_selects_part_of_the_file_is_blocked(self):
        self.assert_blocked("ctest --preset host-test -R test_uart")

    def test_file_name_among_alternatives_is_blocked(self):
        self.assert_blocked('ctest --preset host-test -R "test_lora_irq|test_lora_link"')

    def test_cd_in_the_command_is_followed(self):
        self.assert_blocked(f'cd "{self.test_dir}" && ctest --preset host-test -R test_lora_link', cwd=self.root)

    def test_repo_root_as_cwd_is_found(self):
        self.assert_blocked("ctest --test-dir tools/test/out -R test_lora_link", cwd=self.repo)

    def test_environment_assignment_before_ctest_is_skipped(self):
        self.assert_blocked("PATH=/c/MinGW/bin:$PATH ctest --preset host-test -R test_lora_link")

    def test_ctest_after_another_command_is_checked(self):
        self.assert_blocked("cmake --build --preset host-test; ctest --preset host-test -R test_lora_link")

    def test_powershell_command_is_checked(self):
        self.assert_blocked("ctest --preset host-test -R test_lora_link", tool="PowerShell")

    # 2026-12-22 fw-code-writer 用 -R lora_link（檔名去掉 test_ 的模組名稱），一個都沒選到
    def test_module_name_of_a_test_file_that_selects_no_test_is_blocked(self):
        self.assert_blocked("ctest --preset host-test -R lora_link")

    def test_module_name_that_selects_part_of_the_file_is_blocked(self):
        self.assert_blocked("ctest --preset host-test -R uart")

    def test_message_names_the_counts_and_the_prefix_to_use(self):
        message = self.decide("ctest --preset host-test -R test_lora_link")
        self.assertIn("test_lora_link.c", message)
        self.assertIn("0/2", message)
        self.assertIn('-R "^test_link_"', message)


class AllowedTest(RepoCase):
    def test_file_name_that_selects_the_whole_file_is_allowed(self):
        self.assert_allowed("ctest --preset host-test -R test_lora_irq")

    def test_module_name_that_selects_the_whole_file_is_allowed(self):
        self.assert_allowed("ctest --preset host-test -R lora_irq")

    def test_name_without_a_matching_test_file_is_allowed(self):
        self.assert_allowed("ctest --preset host-test -R tx_done")

    def test_function_prefix_is_allowed(self):
        self.assert_allowed('ctest --preset host-test -R "^test_link_"')

    def test_full_function_name_is_allowed(self):
        self.assert_allowed('ctest --preset host-test -R "^test_link_tx_done_rearms$"')

    def test_file_name_together_with_its_function_prefix_is_allowed(self):
        self.assert_allowed('ctest --preset host-test -R "test_lora_link|test_link_"')

    def test_listing_tests_is_allowed(self):
        self.assert_allowed("ctest --preset host-test -N -R test_lora_link")

    def test_run_without_a_filter_is_allowed(self):
        self.assert_allowed("ctest --preset host-test")

    def test_ctest_as_an_argument_is_allowed(self):
        self.assert_allowed('grep -rn "ctest -R test_lora_link" rules')

    def test_folder_without_tests_is_allowed(self):
        self.assert_allowed("ctest -R test_lora_link", cwd=self.root)

    def test_cd_target_with_a_variable_is_allowed(self):
        self.assert_allowed('cd "$BUILD" && ctest -R test_lora_link')

    def test_unbalanced_quote_is_allowed(self):
        self.assert_allowed('ctest --preset host-test -R "test_lora_link')

    def test_other_tool_is_allowed(self):
        self.assertIsNone(check_ctest_filter.decide(
            {"tool_name": "Read", "cwd": self.test_dir, "tool_input": {"command": "ctest -R test_lora_link"}}))


class FullSuiteTest(unittest.TestCase):
    """寫程式的兩個 subagent 不跑整組（host_test.py --all）：整組由主對話在開 MR 前跑一次。
    依據：agents/fw-test-writer.md、fw-code-writer.md；出現過 2 次（controller #208、#147）。"""

    HOST_TEST = 'python D:/claude-config/tools/host_test.py --repo "D:/01. Project/ctrl-147"'

    def decide(self, command, agent_type):
        hook_input = {"tool_name": "Bash", "cwd": None, "tool_input": {"command": command}}
        if agent_type is not None:
            hook_input["agent_type"] = agent_type
        return check_ctest_filter.decide(hook_input)

    def test_test_writer_running_the_whole_suite_is_blocked(self):
        self.assertIsNotNone(self.decide(self.HOST_TEST + " --all", "fw-test-writer"))

    def test_code_writer_running_the_whole_suite_is_blocked(self):
        self.assertIsNotNone(self.decide(self.HOST_TEST + " --all", "fw-code-writer"))

    def test_prefixes_before_python_are_skipped(self):
        self.assertIsNotNone(self.decide("PYTHONIOENCODING=utf-8 timeout 600 python -u tools/host_test.py --all",
                                         "fw-test-writer"))

    def test_whole_suite_after_another_command_is_blocked(self):
        self.assertIsNotNone(self.decide("cd /d/repo && " + self.HOST_TEST + " --all", "fw-code-writer"))

    def test_running_named_test_files_is_allowed(self):
        self.assertIsNone(self.decide(self.HOST_TEST + " test_esm.c", "fw-test-writer"))

    def test_red_check_of_a_test_file_is_allowed(self):
        self.assertIsNone(self.decide(self.HOST_TEST + " --red test_esm", "fw-test-writer"))

    def test_main_conversation_may_run_the_whole_suite(self):
        self.assertIsNone(self.decide(self.HOST_TEST + " --all", None))

    def test_reviewer_may_run_the_whole_suite(self):
        self.assertIsNone(self.decide(self.HOST_TEST + " --all", "fw-reviewer"))

    def test_searching_for_the_option_is_allowed(self):
        self.assertIsNone(self.decide("grep -n -- --all tools/host_test.py", "fw-test-writer"))


class MainTest(RepoCase):
    def run_hook(self, payload, raw=None):
        data = raw if raw is not None else json.dumps(payload)
        return subprocess.run([sys.executable, HOOK], input=data, capture_output=True, text=True, encoding="utf-8")

    def payload(self, command):
        return {"tool_name": "Bash", "cwd": self.test_dir, "tool_input": {"command": command}}

    def test_blocked_command_exits_with_2_and_prints_the_message(self):
        result = self.run_hook(self.payload("ctest -R test_lora_link"))
        self.assertEqual(2, result.returncode)
        self.assertIn("test_lora_link", result.stderr)

    def test_allowed_command_exits_with_0(self):
        self.assertEqual(0, self.run_hook(self.payload("ctest --preset host-test")).returncode)

    def test_broken_input_exits_with_0(self):
        self.assertEqual(0, self.run_hook(None, raw="not json").returncode)


if __name__ == "__main__":
    unittest.main()
