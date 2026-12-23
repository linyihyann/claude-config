"""check_bash_source_edit.py 的測試：python -m unittest hooks/test_check_bash_source_edit.py"""
import json
import os
import subprocess
import sys
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_bash_source_edit.py")
sys.path.insert(0, HOOK_DIR)
import check_bash_source_edit  # noqa: E402

BLOCK_EXIT = 2


def hook_input(command, agent_type="fw-code-writer", tool="Bash"):
    return {"tool_name": tool, "agent_type": agent_type, "tool_input": {"command": command}}


class DecideBlocksTest(unittest.TestCase):
    def assert_blocked(self, command, **kwargs):
        message = check_bash_source_edit.decide(hook_input(command, **kwargs))
        self.assertIsNotNone(message, command)
        self.assertIn("Edit", message)

    def test_sed_in_place_on_c_file(self):
        self.assert_blocked("sed -i 's/a/b/' V3/Core/Src/bank.c")

    def test_sed_in_place_with_backup_suffix_on_header(self):
        self.assert_blocked("sed -i.bak 's/a/b/' V3/Core/Inc/bank.h")

    def test_sed_combined_flags_on_c_file(self):
        self.assert_blocked("sed -ni 's/a/b/p' bank.c")

    def test_perl_in_place_on_c_file(self):
        self.assert_blocked("perl -pi -e 's/a/b/' bank.c")

    def test_redirect_to_c_file(self):
        self.assert_blocked("cat > Core/Src/bank.c <<'EOF'\nint x;\nEOF")

    def test_append_redirect_to_header(self):
        self.assert_blocked("echo '#define X 1' >> Core/Inc/bank.h")

    def test_quoted_redirect_target_with_space(self):
        self.assert_blocked('echo x > "D:/01. Project/repo/Core/Src/bank.c"')

    def test_tee_to_c_file(self):
        self.assert_blocked("echo x | tee Core/Src/bank.c")

    def test_powershell_set_content_on_c_file(self):
        self.assert_blocked("(Get-Content bank.c) -replace 'a','b' | Set-Content bank.c", tool="PowerShell")

    def test_powershell_out_file_on_header(self):
        self.assert_blocked("'x' | Out-File -FilePath Core/Inc/bank.h", tool="PowerShell")

    def test_powershell_write_all_text_on_c_file(self):
        self.assert_blocked("[IO.File]::WriteAllText('bank.c', 'x')", tool="PowerShell")

    def test_every_fw_subagent_is_checked(self):
        for agent in ("fw-code-writer", "fw-test-writer", "fw-mutant-writer", "fw-reviewer"):
            self.assert_blocked("sed -i 's/a/b/' bank.c", agent_type=agent)

    def test_command_after_a_semicolon_is_checked(self):
        self.assert_blocked("cd repo; sed -i 's/a/b/' bank.c")


    def test_variable_that_points_into_a_repo_is_checked(self):
        self.assert_blocked('S=D:/repo/Core/Src; echo x > "$S/bank.c"')

    def test_unknown_variable_is_checked(self):
        self.assert_blocked('echo x > "$S/bank.c"')

    def test_leaving_the_scratchpad_is_checked(self):
        self.assert_blocked("cd C:/Temp/claude/s/1/scratchpad && cd D:/repo && echo x > bank.c")
        self.assert_blocked("cd C:/Temp/claude/s/1/scratchpad && echo x > D:/repo/bank.c")
        self.assert_blocked("cd C:/Temp/claude/s/1/scratchpad && echo x > ../../../../../repo/bank.c")

    def test_variable_reassigned_out_of_the_scratchpad_is_checked(self):
        self.assert_blocked("S=C:/Temp/claude/s/1/scratchpad; S=D:/repo; echo x > $S/bank.c")


class DecideAllowsTest(unittest.TestCase):
    def assert_allowed(self, command, **kwargs):
        self.assertIsNone(check_bash_source_edit.decide(hook_input(command, **kwargs)), command)

    def test_sed_print_without_in_place(self):
        self.assert_allowed("sed -n '1,20p' bank.c")

    def test_sed_in_place_on_a_non_source_file(self):
        self.assert_allowed("sed -i 's/a/b/' notes.md")

    def test_redirect_of_build_log(self):
        self.assert_allowed("cmake --build --preset host-test > build.log 2>&1")

    def test_stderr_redirect_to_null_while_reading_c_file(self):
        self.assert_allowed("grep -n foo bank.c 2>/dev/null")

    def test_redirect_into_a_c_file_is_not_confused_with_reading_one(self):
        self.assert_allowed("cat bank.c | head -20")

    def test_c_file_in_a_longer_extension_is_not_a_c_file(self):
        self.assert_allowed("echo x > bank.cpp")
        self.assert_allowed("echo x > flash.hex")

    def test_powershell_get_content_only_reads(self):
        self.assert_allowed("Get-Content bank.c | Select-Object -First 5", tool="PowerShell")

    def test_set_content_to_a_log_file(self):
        self.assert_allowed("'x' | Set-Content out.log", tool="PowerShell")

    def test_main_conversation_is_not_checked(self):
        message = check_bash_source_edit.decide({"tool_name": "Bash", "tool_input": {"command": "sed -i s/a/b/ bank.c"}})
        self.assertIsNone(message)

    def test_other_agent_types_are_not_checked(self):
        self.assert_allowed("sed -i 's/a/b/' bank.c", agent_type="Explore")

    def test_other_tools_are_not_checked(self):
        self.assert_allowed("sed -i 's/a/b/' bank.c", tool="Read")

    def test_c_file_in_the_scratchpad_is_allowed(self):
        self.assert_allowed("cat > /c/Users/x/AppData/Local/Temp/claude/s/1/scratchpad/probe.c <<'EOF'\nint x;\nEOF")

    def test_scratchpad_path_in_a_shell_variable_is_allowed(self):
        for use in ('"$S/sig.c"', "$S/sig.c", '"${S}/sig.c"'):
            self.assert_allowed(f'S="C:/Users/x/AppData/Local/Temp/claude/s/1/scratchpad"; cat >> {use} <<EOF\nEOF')

    def test_scratchpad_path_in_a_powershell_variable_is_allowed(self):
        self.assert_allowed("$s = 'C:\\Temp\\claude\\s\\1\\scratchpad'; 'x' | Set-Content \"$s\\sig.c\"", tool="PowerShell")

    def test_relative_path_after_cd_to_the_scratchpad_is_allowed(self):
        self.assert_allowed("cd C:/Temp/claude/s/1/scratchpad/stub && echo x > sig.c")

    def test_malformed_input_is_allowed(self):
        self.assertIsNone(check_bash_source_edit.decide({"tool_name": "Bash", "agent_type": "fw-code-writer",
                                                         "tool_input": {}}))


class MainTest(unittest.TestCase):
    def run_hook(self, payload):
        return subprocess.run([sys.executable, HOOK], input=payload, capture_output=True, text=True,
                              encoding="utf-8", check=False)

    def test_blocked_command_exits_with_2_and_explains(self):
        result = self.run_hook(json.dumps(hook_input("sed -i 's/a/b/' bank.c")))
        self.assertEqual(result.returncode, BLOCK_EXIT)
        self.assertIn("Edit", result.stderr)

    def test_allowed_command_exits_with_0(self):
        result = self.run_hook(json.dumps(hook_input("ctest --output-on-failure")))
        self.assertEqual(result.returncode, 0)

    def test_broken_input_does_not_block(self):
        self.assertEqual(self.run_hook("not json").returncode, 0)


if __name__ == "__main__":
    unittest.main()
