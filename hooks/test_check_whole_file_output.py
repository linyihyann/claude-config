"""check_whole_file_output.py 的測試：python -m unittest discover -s hooks -p "test_check_whole_file_output.py"

依據：Bash、PowerShell 的輸出超過 30000 個字元會被截斷（Claude Code 的工具說明），所以門檻是 30000。
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HOOK_DIR, "check_whole_file_output.py")
sys.path.insert(0, HOOK_DIR)
import check_whole_file_output  # noqa: E402


class WholeFileOutput(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = folder.name.replace("\\", "/")
        for name, length in (("large.json", 30001), ("limit.json", 30000), ("half.json", 15001)):
            with open(os.path.join(cls.folder, name), "w", encoding="utf-8") as handle:
                handle.write("變" * length)

    def shell(self, command, tool="Bash"):
        return check_whole_file_output.decide(
            {"tool_name": tool, "cwd": self.folder, "tool_input": {"command": command}})

    def read(self, name, **options):
        tool_input = {"file_path": os.path.join(self.folder, name), **options}
        return check_whole_file_output.decide(
            {"tool_name": "Read", "cwd": self.folder, "tool_input": tool_input})

    def assert_blocked(self, command, tool="Bash"):
        with self.subTest(command=command):
            self.assertIsNotNone(self.shell(command, tool))

    def assert_passes(self, command, tool="Bash"):
        with self.subTest(command=command):
            self.assertIsNone(self.shell(command, tool))

    def test_printing_a_whole_large_file_is_blocked(self):
        self.assert_blocked("cat large.json")
        self.assert_blocked(f'cat "{self.folder}/large.json"')
        self.assert_blocked("cat -n large.json 2>/dev/null")
        self.assert_blocked(f"cd {self.folder} && cat large.json; echo done")
        self.assert_blocked("Get-Content large.json", "PowerShell")
        self.assert_blocked("gc -Raw large.json", "PowerShell")

    def test_several_files_count_together(self):
        self.assert_blocked("cat half.json half.json")
        self.assert_blocked("cat half.json && cat half.json")

    def test_a_file_at_the_limit_passes(self):
        self.assert_passes("cat limit.json")
        self.assertIsNone(self.read("limit.json"))

    def test_filtered_or_redirected_output_passes(self):
        self.assert_passes("cat large.json | python pick.py")
        self.assert_passes("cat large.json > copy.json")
        self.assert_passes("head -20 large.json")
        self.assert_passes("Get-Content large.json -TotalCount 20", "PowerShell")
        self.assert_passes("cat > new.json <<'EOF'\ntext\nEOF")

    def test_a_command_that_only_names_the_file_passes(self):
        self.assert_passes("grep -n find large.json")
        self.assert_passes('echo "cat large.json"')
        self.assert_passes("cat missing.json")

    def test_reading_a_whole_large_file_is_blocked(self):
        self.assertIsNotNone(self.read("large.json"))
        self.assertIsNotNone(self.read("large.json", offset=5))

    def test_reading_part_of_a_large_file_passes(self):
        self.assertIsNone(self.read("large.json", offset=5, limit=40))

    def test_the_message_says_what_to_print_instead(self):
        message = self.shell("cat large.json")
        self.assertIn("id", message)
        self.assertIn("large.json", message)

    def test_blocks_with_exit_code_2_through_the_hook_protocol(self):
        payload = {"tool_name": "Bash", "cwd": self.folder, "tool_input": {"command": "cat large.json"}}
        result = subprocess.run([sys.executable, HOOK], input=json.dumps(payload).encode("utf-8"),
                                capture_output=True, timeout=60)
        self.assertEqual(2, result.returncode)
        self.assertIn("large.json", result.stderr.decode("utf-8"))

    def test_broken_input_passes(self):
        result = subprocess.run([sys.executable, HOOK], input=b"not json", capture_output=True, timeout=60)
        self.assertEqual(0, result.returncode)


if __name__ == "__main__":
    unittest.main()
