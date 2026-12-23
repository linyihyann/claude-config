"""check_mutant_find.py 的測試：python -m unittest discover -s skills/coding-rules/tools -p "test_check_mutant_find.py" """
import json
import os
import subprocess
import sys
import tempfile
import unittest

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(TOOLS_DIR, "check_mutant_find.py")
HOOK = os.path.join(TOOLS_DIR, "..", "hooks", "check_after_edit.py")


class CheckMutantFindTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = folder.name
        self.catalog = os.path.join(self.repo, "tools", "test", "mutants")
        os.makedirs(self.catalog)
        with open(os.path.join(self.repo, "a.c"), "w", encoding="utf-8", newline="\r\n") as handle:
            handle.write("int one = 1;\nint two = 2;\nint two = 2;\n")

    def write(self, *finds, name="a.json", replace="x", ids=None):
        mutants = [{"id": ids[i] if ids else f"m{i}", "file": "a.c", "find": find, "replace": replace, "kills": ["t"], "why": "w"}
                   for i, find in enumerate(finds)]
        path = os.path.join(self.catalog, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"mutants": mutants}, handle)
        return path

    def run_tool(self, *arguments):
        return subprocess.run([sys.executable, TOOL, *(arguments or (self.repo,))], capture_output=True, text=True,
                              encoding="utf-8", check=False)

    def run_hook(self, path):
        payload = {"tool_name": "Edit", "tool_input": {"file_path": path, "old_string": "a", "new_string": "b"}}
        return subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True,
                              encoding="utf-8", check=False)

    def test_find_that_appears_once_passes(self):
        self.write("one = 1")
        result = self.run_tool()
        self.assertEqual(result.returncode, 0)
        self.assertIn("1 個 mutant", result.stdout)

    def test_find_with_a_newline_matches_a_crlf_file(self):
        self.write("one = 1;\nint two")
        self.assertEqual(self.run_tool().returncode, 0)

    def test_find_that_is_gone_fails(self):
        self.write("three")
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("m0", result.stdout)
        self.assertIn("0 處", result.stdout)

    def test_find_that_appears_twice_fails(self):
        self.write("two = 2")
        self.assertIn("2 處", self.run_tool().stdout)

    def test_missing_source_file_fails(self):
        self.write("one")
        os.remove(os.path.join(self.repo, "a.c"))
        self.assertIn("沒有這個檔案", self.run_tool().stdout)

    def test_replace_equal_to_find_fails(self):
        self.write("one", replace="one")
        self.assertIn("replace", self.run_tool().stdout)

    def test_duplicate_id_in_two_files_fails(self):
        self.write("one = 1", ids=["same"])
        self.write("int one", name="b.json", ids=["same"])
        self.assertIn("same", self.run_tool().stdout)

    def test_repo_without_a_catalog_is_an_error(self):
        self.assertEqual(self.run_tool(os.path.join(self.repo, "tools")).returncode, 2)

    def test_hook_reports_a_bad_find_after_an_edit(self):
        result = self.run_hook(self.write("two = 2"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("m0", result.stderr)

    def test_hook_reports_broken_json(self):
        path = self.write("one = 1")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("}")
        self.assertEqual(self.run_hook(path).returncode, 2)

    def test_hook_only_reports_the_edited_file(self):
        good = self.write("one = 1")
        self.write("gone", name="b.json", ids=["other"])
        self.assertEqual(self.run_hook(good).returncode, 0)

    def test_hook_ignores_other_json(self):
        path = os.path.join(self.repo, "settings.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{")
        self.assertEqual(self.run_hook(path).returncode, 0)


if __name__ == "__main__":
    unittest.main()
