import unittest

from check_board_writes import decide


def hook_input(command, agent_type=None, tool_name="Bash"):
    data = {"tool_name": tool_name, "tool_input": {"command": command}}
    if agent_type:
        data["agent_type"] = agent_type
    return data


class BoardWriteTest(unittest.TestCase):
    def assert_blocked(self, command, agent_type=None, tool_name="Bash"):
        self.assertIn("bench-runner", decide(hook_input(command, agent_type, tool_name)) or "")

    def assert_allowed(self, command, agent_type=None, tool_name="Bash"):
        self.assertIsNone(decide(hook_input(command, agent_type, tool_name)))

    def test_hardware_pytest_from_main_conversation(self):
        self.assert_blocked("python -m pytest tools/board_test --hardware")

    def test_hardware_pytest_with_interpreter_flag(self):
        self.assert_blocked("python -I -m pytest --hardware")

    def test_hardware_pytest_from_other_subagent(self):
        self.assert_blocked("pytest --hardware -k restore", "general-purpose")

    def test_hardware_pytest_from_bench_runner(self):
        self.assert_allowed("python -m pytest tools/board_test --hardware", "bench-runner")

    def test_pytest_without_hardware(self):
        self.assert_allowed("python -m pytest tools/board_test")

    def test_programmer_write(self):
        self.assert_blocked("STM32_Programmer_CLI -c port=SWD -w app.bin 0x08000000")

    def test_programmer_erase_in_powershell(self):
        self.assert_blocked('& "C:/ST/bin/STM32_Programmer_CLI.exe" -c port=SWD -e all', tool_name="PowerShell")

    def test_programmer_option_byte_change(self):
        self.assert_blocked("STM32_Programmer_CLI -c port=SWD -ob SWAP_BANK=0")

    def test_programmer_read_only(self):
        self.assert_allowed("STM32_Programmer_CLI -c port=SWD sn=1 -ob displ")

    def test_programmer_read_back(self):
        self.assert_allowed("STM32_Programmer_CLI -c port=SWD -r 0x08000000 0x100 out.bin")

    def test_board_script(self):
        self.assert_blocked("python tools/board_test/bench.py flash image.bin")

    def test_board_script_after_cd(self):
        self.assert_blocked("cd tools/board_test && python opsr_recover.py")

    def test_board_unit_test_file(self):
        self.assert_allowed("python tools/board_test/test_bench.py")

    def test_mention_only(self):
        self.assert_allowed("grep -rn STM32_Programmer_CLI tools/board_test")
        self.assert_allowed('git commit -m "pytest --hardware"')


if __name__ == "__main__":
    unittest.main()
