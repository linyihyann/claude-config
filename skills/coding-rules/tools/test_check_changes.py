"""check_changes.py 的測試：在暫存的 git repo 裡實際執行 hook。

執行：python -m unittest discover -s ~/.claude/skills/coding-rules/tools -p "test_*.py"

只用禁用函式（sprintf）當違規的例子；cppcheck 指到不存在的路徑，讓結果不受各台電腦的 cppcheck 影響。
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK_CHANGES = Path(__file__).resolve().parent / "check_changes.py"
PROJECT_DIR = "fw"
OLD_PATH = "fw/old/legacy.c"
NEW_PATH = "fw/legacy.c"
LEGACY_CODE = "void legacy(char *out)\n{\n    sprintf(out, \"x\");\n}\n"
ADDED_LINE = "void added(char *out) { sprintf(out, \"y\"); }\n"
ADDED_LINE_NUMBER = 5
EXIT_PASS = 0
EXIT_BLOCK = 1


def git(repo, *arguments, stdin_text=None):
    return subprocess.run(["git", *arguments], cwd=repo, input=stdin_text, capture_output=True,
                          text=True, check=True).stdout.strip()


def run_hook(repo, hook_name, *hook_arguments, stdin_text=""):
    return subprocess.run([sys.executable, str(CHECK_CHANGES), hook_name, *hook_arguments], cwd=repo,
                          input=stdin_text, capture_output=True, text=True, encoding="utf-8", check=False)


class RenamedFileTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.name", "test")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "core.autocrlf", "false")
        git(self.repo, "config", "codingrules.cppcheck", str(self.repo / "no-cppcheck.exe"))
        config = {"cppcheck_projects": [{"project_dir": PROJECT_DIR, "build_configuration": "Debug"}]}
        (self.repo / ".coding-rules.json").write_text(json.dumps(config), encoding="utf-8")
        (self.repo / OLD_PATH).parent.mkdir(parents=True)
        (self.repo / OLD_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "legacy code")
        self.base_sha = git(self.repo, "rev-parse", "HEAD")

    def tearDown(self):
        self.temp_dir.cleanup()

    def append_added_line(self, relative_path):
        with (self.repo / relative_path).open("a", encoding="utf-8") as source:
            source.write(ADDED_LINE)
        git(self.repo, "add", relative_path)

    def test_pre_commit_passes_a_moved_file_without_changes(self):
        git(self.repo, "mv", OLD_PATH, NEW_PATH)
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    def test_pre_commit_reports_only_the_line_added_to_a_moved_file(self):
        git(self.repo, "mv", OLD_PATH, NEW_PATH)
        self.append_added_line(NEW_PATH)
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{NEW_PATH}:{ADDED_LINE_NUMBER}", result.stderr)
        self.assertNotIn(f"{NEW_PATH}:3", result.stderr)

    def test_pre_commit_reports_only_the_line_added_to_a_file_that_stays(self):
        self.append_added_line(OLD_PATH)
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER}", result.stderr)
        self.assertNotIn(f"{OLD_PATH}:3", result.stderr)

    def test_pre_push_passes_a_moved_file_without_changes(self):
        git(self.repo, "mv", OLD_PATH, NEW_PATH)
        git(self.repo, "commit", "-q", "-m", "move")
        local_sha = git(self.repo, "rev-parse", "HEAD")
        push_line = f"refs/heads/main {local_sha} refs/heads/main {self.base_sha}\n"
        result = run_hook(self.repo, "pre-push", "origin", stdin_text=push_line)
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)


if __name__ == "__main__":
    unittest.main()
