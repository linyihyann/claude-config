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
BUILD_DIR = "Debug"
COMPILE_COMMANDS_PATH = "Debug/compile_commands.json"
C_FLAGS = ("-DBOARD_BASE_MCU -DDEBUG -DVERSION=\\\"1.0\\\" -I\"{root}/Core/Inc\" -I\"{root}/Drivers/CMSIS/Include\" "
           "-mcpu=cortex-m33 -std=gnu11")
ASM_FLAGS = "-DDEBUG -mcpu=cortex-m33 -x assembler-with-cpp"

sys.path.insert(0, str(CHECK_CHANGES.parent))
import check_changes  # noqa: E402  要先把 tools/ 加進搜尋路徑


def git(repo, *arguments, stdin_text=None):
    return subprocess.run(["git", *arguments], cwd=repo, input=stdin_text, capture_output=True,
                          text=True, check=True).stdout.strip()


def result_line(repo, message):
    """working-tree 的結果行：寫出檢查的 repo 根目錄（claude-config #1）。根目錄的寫法以 git 回報的為準。"""
    return f"working-tree（{git(repo, 'rev-parse', '--show-toplevel')}）：{message}"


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


class WorkingTreeDiffersTest(unittest.TestCase):
    """檢查讀工作目錄的檔案，所以工作目錄和要 commit／push 的內容不同時，要擋下並請使用者先處理，
    不能用工作目錄的內容算出結果。"""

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
        (self.repo / NEW_PATH).parent.mkdir(parents=True)
        (self.repo / NEW_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "legacy code")
        self.base_sha = git(self.repo, "rev-parse", "HEAD")
        (self.repo / NEW_PATH).write_text(LEGACY_CODE + ADDED_LINE, encoding="utf-8")
        git(self.repo, "add", NEW_PATH)

    def tearDown(self):
        self.temp_dir.cleanup()

    def push_line(self):
        local_sha = git(self.repo, "rev-parse", "HEAD")
        return f"refs/heads/main {local_sha} refs/heads/main {self.base_sha}\n"

    def remove_added_line_from_working_tree(self):
        (self.repo / NEW_PATH).write_text(LEGACY_CODE, encoding="utf-8")

    def test_pre_commit_blocks_a_staged_file_with_unstaged_changes(self):
        self.remove_added_line_from_working_tree()
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(NEW_PATH, result.stderr)
        self.assertIn("git stash", result.stderr)

    def test_pre_push_reports_the_line_added_in_the_pushed_commit(self):
        git(self.repo, "commit", "-q", "-m", "add")
        result = run_hook(self.repo, "pre-push", "origin", stdin_text=self.push_line())
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{NEW_PATH}:{ADDED_LINE_NUMBER}", result.stderr)

    def test_pre_push_blocks_when_the_working_tree_differs_from_the_pushed_commit(self):
        git(self.repo, "commit", "-q", "-m", "add")
        self.remove_added_line_from_working_tree()
        result = run_hook(self.repo, "pre-push", "origin", stdin_text=self.push_line())
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(NEW_PATH, result.stderr)
        self.assertIn("git stash", result.stderr)


WORKING_TREE = "working-tree"
UNTRACKED_PATH = "fw/new_module.c"
IGNORED_PATH = "fw/build/generated.c"
LEGACY_SPRINTF_LINE_NUMBER = 3
SUBDIRECTORY = "fw"
UNTRACKED_HEADER_PATH = "fw/new_module.h"
CLEAN_LINE = "void clean(void) { }\n"
CLEAN_HEADER = "void clean(void);\n"


class WorkingTreeModeTest(unittest.TestCase):
    """working-tree 模式：改動的行是工作目錄（含未暫存與已暫存的修改、未追蹤的檔案）和 HEAD 的差異。
    依據：check_changes.py docstring「只回報改動的行，既有程式不回報」「讀的是工作目錄的檔案」，新模式的基準是 HEAD。"""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.name", "test")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "core.autocrlf", "false")
        git(self.repo, "config", "codingrules.cppcheck", str(self.repo / "no-cppcheck.exe"))
        (self.repo / OLD_PATH).parent.mkdir(parents=True)

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_config(self):
        config = {"cppcheck_projects": [{"project_dir": PROJECT_DIR, "build_configuration": "Debug"}]}
        (self.repo / ".coding-rules.json").write_text(json.dumps(config), encoding="utf-8")

    def commit_legacy_code(self):
        self.write_config()
        (self.repo / OLD_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "legacy code")

    def append_without_staging(self, relative_path):
        with (self.repo / relative_path).open("a", encoding="utf-8") as source:
            source.write(ADDED_LINE)

    def test_reports_an_unstaged_line_added_to_a_tracked_file(self):
        self.commit_legacy_code()
        self.append_without_staging(OLD_PATH)
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER}", result.stderr)
        self.assertNotIn(f"{OLD_PATH}:{LEGACY_SPRINTF_LINE_NUMBER}", result.stderr)

    def test_reports_a_staged_line_added_to_a_tracked_file(self):
        self.commit_legacy_code()
        self.append_without_staging(OLD_PATH)
        git(self.repo, "add", OLD_PATH)
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER}", result.stderr)

    def test_runs_from_a_subdirectory_of_the_repo(self):
        self.commit_legacy_code()
        self.append_without_staging(OLD_PATH)
        result = run_hook(self.repo / SUBDIRECTORY, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER}", result.stderr)

    def test_reports_every_line_of_an_untracked_file(self):
        self.commit_legacy_code()
        (self.repo / UNTRACKED_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{UNTRACKED_PATH}:{LEGACY_SPRINTF_LINE_NUMBER}", result.stderr)

    def test_skips_a_file_ignored_by_gitignore(self):
        self.commit_legacy_code()
        (self.repo / ".gitignore").write_text("fw/build/\n", encoding="utf-8")
        git(self.repo, "add", ".gitignore")
        git(self.repo, "commit", "-q", "-m", "ignore build")
        (self.repo / IGNORED_PATH).parent.mkdir(parents=True)
        (self.repo / IGNORED_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    def test_passes_existing_code_without_changes(self):
        self.commit_legacy_code()
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    def test_passes_a_moved_file_without_changes(self):
        self.commit_legacy_code()
        git(self.repo, "mv", OLD_PATH, NEW_PATH)
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    def test_reports_only_the_line_added_to_a_moved_file(self):
        self.commit_legacy_code()
        git(self.repo, "mv", OLD_PATH, NEW_PATH)
        self.append_without_staging(NEW_PATH)
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{NEW_PATH}:{ADDED_LINE_NUMBER}", result.stderr)
        self.assertNotIn(f"{NEW_PATH}:{LEGACY_SPRINTF_LINE_NUMBER}", result.stderr)

    def test_does_not_block_when_the_working_tree_differs_from_the_index(self):
        self.commit_legacy_code()
        self.append_without_staging(OLD_PATH)
        git(self.repo, "add", OLD_PATH)
        (self.repo / OLD_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)
        self.assertNotIn("git stash", result.stderr)

    def test_reports_the_working_tree_line_when_it_differs_from_the_index(self):
        self.commit_legacy_code()
        self.append_without_staging(OLD_PATH)
        git(self.repo, "add", OLD_PATH)
        self.append_without_staging(OLD_PATH)
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER + 1}", result.stderr)
        self.assertNotIn("git stash", result.stderr)

    def test_reports_every_line_when_the_repo_has_no_head(self):
        self.write_config()
        (self.repo / OLD_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{LEGACY_SPRINTF_LINE_NUMBER}", result.stderr)

    def test_passes_without_coding_rules_config(self):
        (self.repo / OLD_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "legacy code")
        self.append_without_staging(OLD_PATH)
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    # 以下依據 firmware-workflow #48：通過時沒有任何輸出，分不出「檢查過、通過」和「沒檢查」
    def append_clean_line(self, relative_path):
        with (self.repo / relative_path).open("a", encoding="utf-8") as source:
            source.write(CLEAN_LINE)

    def test_prints_the_pass_summary_for_one_changed_file(self):
        self.commit_legacy_code()
        self.append_clean_line(OLD_PATH)
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         [result_line(self.repo, "沒有要擋下的項目（改動的 .c／.h 共 1 個檔案）")])

    def test_counts_a_modified_source_and_an_untracked_header_in_the_pass_summary(self):
        self.commit_legacy_code()
        self.append_clean_line(OLD_PATH)
        (self.repo / UNTRACKED_HEADER_PATH).write_text(CLEAN_HEADER, encoding="utf-8")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         [result_line(self.repo, "沒有要擋下的項目（改動的 .c／.h 共 2 個檔案）")])

    def test_says_there_is_nothing_to_check_without_changes(self):
        self.commit_legacy_code()
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [result_line(self.repo, "沒有要檢查的 .c／.h 變更")])

    def test_says_there_is_nothing_to_check_when_only_another_file_type_changed(self):
        self.commit_legacy_code()
        (self.repo / "fw/notes.txt").write_text("notes\n", encoding="utf-8")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [result_line(self.repo, "沒有要檢查的 .c／.h 變更")])

    def test_says_nothing_was_checked_without_coding_rules_config(self):
        (self.repo / OLD_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         [result_line(self.repo, "找不到 .coding-rules.json，沒有檢查")])

    def test_does_not_print_the_pass_summary_when_blocked(self):
        self.commit_legacy_code()
        self.append_without_staging(OLD_PATH)
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("沒有要擋下的項目", result.stdout)


class RepoOptionTest(unittest.TestCase):
    """claude-config #1：working-tree 在錯的目錄執行時印「沒有要檢查的變更」，看起來像通過；用 --repo 指定
    要檢查的 repo。self.elsewhere 是另一個沒有任何改動的 repo，指令都從那裡執行。"""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="has space ")
        root = Path(self.temp_dir.name)
        self.repo = self.make_repo(root / "work tree")
        self.elsewhere = self.make_repo(root / "elsewhere")
        self.plain_folder = root / "plain"
        self.plain_folder.mkdir()
        self.missing_folder = root / "missing"

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_repo(self, repo):
        (repo / OLD_PATH).parent.mkdir(parents=True)
        git(repo, "init", "-q")
        git(repo, "config", "user.name", "test")
        git(repo, "config", "user.email", "test@example.com")
        git(repo, "config", "core.autocrlf", "false")
        git(repo, "config", "codingrules.cppcheck", str(repo / "no-cppcheck.exe"))
        config = {"cppcheck_projects": [{"project_dir": PROJECT_DIR, "build_configuration": "Debug"}]}
        (repo / ".coding-rules.json").write_text(json.dumps(config), encoding="utf-8")
        (repo / OLD_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "legacy code")
        return repo

    def append(self, line):
        with (self.repo / OLD_PATH).open("a", encoding="utf-8") as source:
            source.write(line)

    def check(self, *arguments):
        return run_hook(self.elsewhere, WORKING_TREE, *arguments)

    def assert_refused(self, result):
        self.assertNotEqual(result.returncode, EXIT_PASS, result.stdout)
        self.assertEqual(result.stdout, "", result.stderr)
        self.assertIn("--repo", result.stderr)
        self.assertNotIn("沒有要檢查的", result.stderr)

    def test_checks_the_given_repo_and_names_its_root_when_passing(self):
        self.append(CLEAN_LINE)
        result = self.check("--repo", str(self.repo))
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         [result_line(self.repo, "沒有要擋下的項目（改動的 .c／.h 共 1 個檔案）")])

    def test_reports_the_violation_of_the_given_repo_and_names_its_root(self):
        self.append(ADDED_LINE)
        result = self.check("--repo", str(self.repo))
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER}", result.stderr)
        self.assertIn(git(self.repo, "rev-parse", "--show-toplevel"), result.stderr)

    def test_nothing_to_check_without_the_option_hints_that_the_folder_may_be_wrong(self):
        self.append(ADDED_LINE)
        result = self.check()
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [result_line(self.elsewhere, "沒有要檢查的 .c／.h 變更")])
        self.assertIn("--repo", result.stderr)

    def test_nothing_to_check_in_the_given_repo_prints_no_hint(self):
        result = self.check("--repo", str(self.repo))
        self.assertEqual((result.returncode, result.stderr), (EXIT_PASS, ""))

    def test_accepts_the_option_written_with_an_equals_sign(self):
        self.append(ADDED_LINE)
        result = self.check(f"--repo={self.repo}")
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER}", result.stderr)

    def test_checks_the_whole_repo_when_given_a_subfolder(self):
        self.append(ADDED_LINE)
        (self.repo / "docs").mkdir()
        result = self.check("--repo", str(self.repo / "docs"))
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER}", result.stderr)

    def test_refuses_a_path_that_does_not_exist(self):
        self.assert_refused(self.check("--repo", str(self.missing_folder)))

    def test_refuses_a_folder_that_is_not_in_a_git_repo(self):
        self.assert_refused(self.check("--repo", str(self.plain_folder)))

    def test_refuses_a_file(self):
        self.assert_refused(self.check("--repo", str(self.repo / OLD_PATH)))

    def test_refuses_an_empty_value(self):
        self.assert_refused(self.check("--repo", ""))

    def test_refuses_the_option_without_a_value(self):
        self.assert_refused(self.check("--repo"))

    def test_refuses_a_misspelled_option(self):
        self.assert_refused(self.check("--rep", str(self.repo)))


class HookModeSilentPassTest(unittest.TestCase):
    """pre-commit 與 pre-push 通過時 stdout 維持沒有輸出（firmware-workflow #48 只改 working-tree）。"""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.name", "test")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "core.autocrlf", "false")
        git(self.repo, "config", "codingrules.cppcheck", str(self.repo / "no-cppcheck.exe"))
        (self.repo / OLD_PATH).parent.mkdir(parents=True)
        (self.repo / OLD_PATH).write_text(LEGACY_CODE, encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "legacy code")
        self.base_sha = git(self.repo, "rev-parse", "HEAD")

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_config(self):
        config = {"cppcheck_projects": [{"project_dir": PROJECT_DIR, "build_configuration": "Debug"}]}
        (self.repo / ".coding-rules.json").write_text(json.dumps(config), encoding="utf-8")

    def stage_clean_line(self):
        with (self.repo / OLD_PATH).open("a", encoding="utf-8") as source:
            source.write(CLEAN_LINE)
        git(self.repo, "add", OLD_PATH)

    def push_head(self):
        local_sha = git(self.repo, "rev-parse", "HEAD")
        push_line = f"refs/heads/main {local_sha} refs/heads/main {self.base_sha}\n"
        return run_hook(self.repo, "pre-push", "origin", stdin_text=push_line)

    def test_pre_commit_passing_a_change_prints_nothing(self):
        self.write_config()
        self.stage_clean_line()
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_pre_commit_without_changes_prints_nothing(self):
        self.write_config()
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_pre_commit_without_config_prints_nothing(self):
        self.stage_clean_line()
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_pre_push_passing_a_change_prints_nothing(self):
        self.write_config()
        self.stage_clean_line()
        git(self.repo, "commit", "-q", "-m", "clean line")
        result = self.push_head()
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_pre_push_without_changes_prints_nothing(self):
        self.write_config()
        result = self.push_head()
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_pre_push_without_config_prints_nothing(self):
        self.stage_clean_line()
        git(self.repo, "commit", "-q", "-m", "clean line")
        result = self.push_head()
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)


class CompileCommandsSettingsTest(unittest.TestCase):
    """CMake 專案從 compile_commands.json 讀 include 路徑與巨集。command 照 CMake 在 Windows 上寫的樣子：
    編譯器與輸出路徑用 \\ 分隔，include 路徑用 / 分隔並加引號（路徑裡有空白）。"""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="has space ")
        self.repo = Path(self.temp_dir.name)
        self.project_root = self.repo / PROJECT_DIR
        (self.project_root / BUILD_DIR).mkdir(parents=True)
        self.project = {"project_dir": PROJECT_DIR, "compile_commands": COMPILE_COMMANDS_PATH,
                        "compiler_defines": ["__GNUC__=13"]}

    def tearDown(self):
        self.temp_dir.cleanup()

    def entry(self, source, flags):
        root = self.project_root.as_posix()
        command = (f"C:\\gcc\\bin\\arm-none-eabi-gcc.exe {flags.format(root=root)} "
                   f"-o CMakeFiles\\app.dir\\{source}.obj -c \"{root}/{source}\"")
        return {"directory": f"{root}/{BUILD_DIR}", "command": command, "file": f"{root}/{source}"}

    def write_database(self, entries):
        (self.project_root / COMPILE_COMMANDS_PATH).write_text(json.dumps(entries), encoding="utf-8")

    def test_reads_include_dirs_relative_to_the_project_and_defines_of_c_files(self):
        self.write_database([
            self.entry("Core/Src/main.c", C_FLAGS),
            self.entry("Core/Src/bank.c", C_FLAGS),
            self.entry("Core/Startup/startup.s", ASM_FLAGS),
        ])
        include_dirs, defines = check_changes.compiler_settings(self.repo, self.project)
        self.assertEqual(include_dirs, ["Core/Inc", "Drivers/CMSIS/Include"])
        self.assertEqual(defines, ["BOARD_BASE_MCU", "DEBUG", "VERSION=\"1.0\"", "__GNUC__=13"])

    def test_rejects_c_files_with_different_settings(self):
        self.write_database([
            self.entry("Core/Src/main.c", C_FLAGS),
            self.entry("Core/Src/bank.c", "-DDEBUG -I\"{root}/Core/Inc\""),
        ])
        with self.assertRaises(check_changes.ConfigError):
            check_changes.compiler_settings(self.repo, self.project)

    def test_missing_database_asks_to_build_first(self):
        with self.assertRaisesRegex(check_changes.ConfigError, "建置"):
            check_changes.compiler_settings(self.repo, self.project)


class DuplicateDefineTest(unittest.TestCase):
    """新增的 #define 和既有標頭的 #define 值相同、名稱不同又有共同的名稱字詞時，只警告、不擋
    （bootloader #34 審查：lora_app.c 另訂 LORA_MSG_HEAD_LEN，和 main.h 的 HEAD_LEN 同值）。"""

    EXISTING_HEADER = "fw/frame.h"
    NEW_SOURCE = "fw/lora_app.c"
    WARNING_MARK = "重複常數"

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.name", "test")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "core.autocrlf", "false")
        git(self.repo, "config", "codingrules.cppcheck", str(self.repo / "no-cppcheck.exe"))
        (self.repo / PROJECT_DIR).mkdir()
        config = {"cppcheck_projects": [{"project_dir": PROJECT_DIR, "build_configuration": "Debug"}]}
        (self.repo / ".coding-rules.json").write_text(json.dumps(config), encoding="utf-8")

    def tearDown(self):
        self.temp_dir.cleanup()

    def commit_header(self, text):
        (self.repo / self.EXISTING_HEADER).write_text(text, encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "existing header")

    def check_new_source(self, text):
        (self.repo / self.NEW_SOURCE).write_text(text, encoding="utf-8")
        return run_hook(self.repo, WORKING_TREE)

    def test_warns_about_the_same_value_under_a_similar_name_without_blocking(self):
        self.commit_header("#define HEAD_LEN 8\n")
        result = self.check_new_source("#define LORA_MSG_HEAD_LEN 8U\n")
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)
        self.assertIn(self.WARNING_MARK, result.stderr)
        self.assertIn(f"{self.NEW_SOURCE}:1", result.stderr)
        self.assertIn(f"{self.EXISTING_HEADER}:1", result.stderr)
        self.assertIn("HEAD_LEN", result.stderr)

    def test_compares_hex_and_decimal_as_the_same_number(self):
        self.commit_header("#define CHKSUM_LEN 0x02\n")
        result = self.check_new_source("#define LORA_MSG_CHKSUM_LEN 2\n")
        self.assertIn(self.WARNING_MARK, result.stderr)

    def test_does_not_warn_when_the_value_differs(self):
        self.commit_header("#define HEAD_LEN 8\n")
        result = self.check_new_source("#define LORA_MSG_HEAD_LEN 9\n")
        self.assertNotIn(self.WARNING_MARK, result.stderr)

    def test_does_not_warn_when_the_names_share_no_word(self):
        self.commit_header("#define HEAD_LEN 8\n")
        result = self.check_new_source("#define RETRY_MAX 8\n")
        self.assertNotIn(self.WARNING_MARK, result.stderr)

    def test_does_not_warn_about_zero_or_one(self):
        self.commit_header("#define HEAD_LEN 1\n#define TAIL_LEN 0\n")
        result = self.check_new_source("#define MSG_HEAD_LEN 1\n#define MSG_TAIL_LEN 0\n")
        self.assertNotIn(self.WARNING_MARK, result.stderr)

    def test_does_not_warn_about_a_define_that_was_already_in_the_code(self):
        (self.repo / self.NEW_SOURCE).write_text("#define LORA_MSG_HEAD_LEN 8\n", encoding="utf-8")
        self.commit_header("#define HEAD_LEN 8\n")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertNotIn(self.WARNING_MARK, result.stderr)

    def test_does_not_warn_about_a_define_with_the_same_name(self):
        self.commit_header("#define HEAD_LEN 8\n")
        result = self.check_new_source("#define HEAD_LEN 8\n")
        self.assertNotIn(self.WARNING_MARK, result.stderr)

    def test_ignores_function_like_macros_and_include_guards(self):
        self.commit_header("#define HEAD_LEN 8\n")
        result = self.check_new_source("#define MSG_HEAD_LEN(x) 8\n#define MSG_HEAD_H\n")
        self.assertNotIn(self.WARNING_MARK, result.stderr)

    def test_ignores_a_trailing_comment_on_the_value(self):
        self.commit_header("#define HEAD_LEN 8 /* bytes */\n")
        result = self.check_new_source("#define MSG_HEAD_LEN 8 // header\n")
        self.assertIn(self.WARNING_MARK, result.stderr)


class CmakePresetTest(unittest.TestCase):
    """專案寫了 cmake_preset，compile_commands.json 不存在時，檢查程式自己執行 cmake --preset 產生它
    （新 worktree 沒有建置資料夾；2026-12-02、12-15、12-16 三次因此多一輪）。沒寫 cmake_preset 的專案維持原樣。"""

    PRESET = "Debug"

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="has space ")
        self.repo = Path(self.temp_dir.name)
        self.project_root = self.repo / PROJECT_DIR
        self.project_root.mkdir()
        self.project = {"project_dir": PROJECT_DIR, "compile_commands": COMPILE_COMMANDS_PATH,
                        "cmake_preset": self.PRESET}
        self.calls = []

    def tearDown(self):
        self.temp_dir.cleanup()

    def database_path(self):
        return self.project_root / COMPILE_COMMANDS_PATH

    def entry(self):
        root = self.project_root.as_posix()
        command = f"gcc -DDEBUG -I\"{root}/Core/Inc\" -c \"{root}/main.c\""
        return {"directory": f"{root}/{BUILD_DIR}", "command": command, "file": f"{root}/main.c"}

    def fake_cmake(self, returncode=0, output="", writes_database=True):
        def run(arguments, cwd):
            self.calls.append((arguments, cwd))
            if writes_database:
                self.database_path().parent.mkdir(parents=True, exist_ok=True)
                self.database_path().write_text(json.dumps([self.entry()]), encoding="utf-8")
            return subprocess.CompletedProcess(arguments, returncode, stdout=output, stderr="")
        return run

    def test_runs_cmake_preset_in_the_project_dir_when_the_database_is_missing(self):
        include_dirs, defines = check_changes.compiler_settings(self.repo, self.project, self.fake_cmake())
        self.assertEqual(self.calls, [(["cmake", "--preset", self.PRESET], self.project_root)])
        self.assertEqual(include_dirs, ["Core/Inc"])
        self.assertEqual(defines, ["DEBUG"])

    def test_does_not_run_cmake_when_the_database_exists(self):
        self.database_path().parent.mkdir(parents=True)
        self.database_path().write_text(json.dumps([self.entry()]), encoding="utf-8")
        check_changes.compiler_settings(self.repo, self.project, self.fake_cmake())
        self.assertEqual(self.calls, [])

    def test_reports_the_cmake_output_when_configure_fails(self):
        runner = self.fake_cmake(returncode=1, output="CMake Error: toolchain not found", writes_database=False)
        with self.assertRaisesRegex(check_changes.ConfigError, "toolchain not found"):
            check_changes.compiler_settings(self.repo, self.project, runner)

    def test_reports_a_missing_database_when_configure_does_not_write_it(self):
        with self.assertRaisesRegex(check_changes.ConfigError, "找不到"):
            check_changes.compiler_settings(self.repo, self.project, self.fake_cmake(writes_database=False))

    def test_does_not_run_cmake_without_cmake_preset_in_the_config(self):
        del self.project["cmake_preset"]
        with self.assertRaisesRegex(check_changes.ConfigError, "建置"):
            check_changes.compiler_settings(self.repo, self.project, self.fake_cmake())
        self.assertEqual(self.calls, [])

    def test_reports_a_missing_cmake_executable(self):
        def run(arguments, cwd):
            raise FileNotFoundError("cmake")
        with self.assertRaisesRegex(check_changes.ConfigError, "cmake"):
            check_changes.compiler_settings(self.repo, self.project, run)


REINDENTED_CODE = "void legacy(char *out)\n{\n\tsprintf(out, \"x\");\n}\n"
RESPACED_CODE = "void legacy(char *out)\n{\n    sprintf( out,\"x\" );\n}\n"
REINDENTED_AND_CHANGED_CODE = "void legacy(char *out)\n{\n\tsprintf(out, \"z\");\n}\n"


class WhitespaceOnlyLineTest(unittest.TestCase):
    """只改空白（縮排、行內空格）的舊行不算改動行；內容有改的照舊回報。
    依據：使用者 2026-12-24 決定（controller #73 改縮排時，舊行的違規被迫一起修，diff 混進無關改動）。"""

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

    def write_and_stage(self, code):
        (self.repo / OLD_PATH).write_text(code, encoding="utf-8")
        git(self.repo, "add", OLD_PATH)

    def test_pre_commit_passes_a_reindented_line(self):
        self.write_and_stage(REINDENTED_CODE)
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    def test_pre_commit_passes_a_line_with_only_inner_spacing_changed(self):
        self.write_and_stage(RESPACED_CODE)
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    def test_working_tree_passes_a_reindented_line(self):
        (self.repo / OLD_PATH).write_text(REINDENTED_CODE, encoding="utf-8")
        result = run_hook(self.repo, WORKING_TREE)
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    def test_pre_push_passes_a_reindented_line(self):
        self.write_and_stage(REINDENTED_CODE)
        git(self.repo, "commit", "-q", "-m", "reindent")
        local_sha = git(self.repo, "rev-parse", "HEAD")
        push_line = f"refs/heads/main {local_sha} refs/heads/main {self.base_sha}\n"
        result = run_hook(self.repo, "pre-push", "origin", stdin_text=push_line)
        self.assertEqual(result.returncode, EXIT_PASS, result.stderr)

    def test_pre_commit_reports_a_reindented_line_whose_content_changed(self):
        self.write_and_stage(REINDENTED_AND_CHANGED_CODE)
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{LEGACY_SPRINTF_LINE_NUMBER}", result.stderr)

    def test_pre_commit_reports_only_the_added_line_next_to_a_reindented_line(self):
        self.write_and_stage(REINDENTED_CODE + ADDED_LINE)
        result = run_hook(self.repo, "pre-commit")
        self.assertEqual(result.returncode, EXIT_BLOCK, result.stderr)
        self.assertIn(f"{OLD_PATH}:{ADDED_LINE_NUMBER}", result.stderr)
        self.assertNotIn(f"{OLD_PATH}:{LEGACY_SPRINTF_LINE_NUMBER}", result.stderr)


if __name__ == "__main__":
    unittest.main()
