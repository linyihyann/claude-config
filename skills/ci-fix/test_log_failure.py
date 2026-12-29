"""log_failure.py 的測試：python -m unittest discover -s skills/ci-fix -p "test_*.py" """
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import log_failure  # noqa: E402

CONTROLLER = "smart-road-active-warning-system_controller"


class LogFailureTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.log = os.path.join(self.folder, "log.jsonl")
        self.rule = os.path.join(self.folder, "rule.md")
        with open(self.rule, "w", encoding="utf-8") as handle:
            handle.write("測試前先建置\n")

    def run_cli(self, *arguments):
        """-> (結束碼, stdout, stderr)"""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = log_failure.main(["--file", self.log, *arguments])
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def add(self, *extra, repo=CONTROLLER, stage="fw-test-writer", kind="long-command", level="log", solution="做法甲"):
        return self.run_cli("add", "--repo", repo, "--stage", stage, "--mr", "1", "--job", "red", "--category",
                            "wrong-logic", "--type", kind, "--evidence", "看到的事", "--solution", solution,
                            "--level", level, *extra)

    def entries(self):
        with open(self.log, encoding="utf-8") as handle:
            return [json.loads(line) for line in handle]

    def write_old(self, **fields):
        entry = {"date": "2026-12-01T00:00:00+08:00", "repo": CONTROLLER, "mr": 1, "stage": "fw-test-writer",
                 "job": "red", "signature": "s", "category": "wrong-logic", "group": "沒想清楚", "evidence": "e",
                 "solution": "舊做法", "level": "rule", "scenario": "", "fix": "", "repeat": False, **fields}
        with open(self.log, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def make_worktree(self, name):
        path = os.path.join(self.folder, name)
        subprocess.run(["git", "init", "-q", path], check=True)
        subprocess.run(["git", "-C", path, "remote", "add", "origin", f"git@host:Enni/{CONTROLLER}.git"], check=True)
        return path

    # --- 專案名稱 ---

    def test_worktree_path_resolves_to_the_remote_project(self):
        self.assertEqual(log_failure.project_of(self.make_worktree("any-name")), CONTROLLER)

    def test_lessons_from_a_worktree_path_find_the_project_records(self):
        self.write_old()
        out = self.run_cli("lessons", "--stage", "fw-test-writer", "--repo", self.make_worktree("wt"))[1]
        self.assertIn("舊做法", out)

    def test_old_worktree_names_in_the_log_count_as_the_project(self):
        for name in ("ctrl-lora-security", "ctrl-multipacket", "wt-sec-s1"):
            self.assertEqual(log_failure.project_of(name), CONTROLLER)

    def test_unknown_project_is_kept_as_written(self):
        self.assertEqual(log_failure.project_of("claude-config"), "claude-config")

    # --- lessons ---

    def test_lesson_prints_scenario_and_solution(self):
        self.write_old(scenario="讀輸出時")
        out = self.run_cli("lessons", "--stage", "fw-test-writer", "--repo", CONTROLLER)[1]
        self.assertIn("讀輸出時", out)
        self.assertIn("舊做法", out)

    def test_lessons_fall_back_to_other_projects(self):
        self.write_old(repo="ci-common")
        out = self.run_cli("lessons", "--stage", "fw-test-writer", "--repo", CONTROLLER)[1]
        self.assertIn("舊做法", out)
        self.assertIn("ci-common", out)

    def test_most_repeated_type_comes_first_with_its_count(self):
        for solution in ("甲1", "甲2"):
            self.write_old(type="wrong-path", solution=solution)
        self.write_old(type="edit-mismatch", solution="乙")
        lines = self.run_cli("lessons", "--stage", "fw-test-writer", "--repo", CONTROLLER)[1].splitlines()
        self.assertIn("wrong-path ×2", lines[0])
        self.assertIn("甲2", lines[0])
        self.assertIn("乙", lines[1])

    def test_type_with_a_tool_shows_the_tool_not_old_solutions(self):
        self.write_old(type="ctest-filter")
        out = self.run_cli("lessons", "--stage", "fw-test-writer", "--repo", CONTROLLER)[1]
        self.assertIn("host_test.py", out)
        self.assertNotIn("舊做法", out)

    def test_lessons_of_one_type_list_every_entry(self):
        for number in range(12):
            self.write_old(type="scenario-missed", scenario=f"情境{number}號")
        self.write_old(type="wrong-path", solution="別的")
        out = self.run_cli("lessons", "--stage", "fw-test-writer", "--type", "scenario-missed")[1]
        self.assertEqual(out.count("號"), 12)
        self.assertNotIn("別的", out)

    def test_mechanical_solutions_are_not_listed(self):
        self.write_old(level="hook")
        self.assertIn("沒有記錄", self.run_cli("lessons", "--stage", "fw-test-writer")[1])

    # --- repo 的路徑 ---

    def make_firmware_repo(self):
        """tools/test/tests 放測試、fw/Core 放正式程式的 repo；fw/Drivers 是 exclude 的廠商程式。"""
        repo = self.make_worktree("firmware")
        config = {"test_dirs": ["tools/test/**"], "exclude": ["**/Drivers/**"],
                  "cppcheck_projects": [{"project_dir": "fw"}]}
        files = {".coding-rules.json": json.dumps(config), "tools/test/tests/test_a.c": "", "tools/test/fake/uart.c": "",
                 "tools/test/mutants/a.json": "{}", "fw/Core/Src/a.c": "", "fw/Core/Inc/a.h": "",
                 "fw/Drivers/hal.c": "", "docs/spec.md": ""}
        for name, text in files.items():
            path = os.path.join(repo, *name.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        subprocess.run(["git", "-C", repo, "add", "."], check=True, capture_output=True)
        return repo

    def test_lessons_end_with_the_real_folders_of_the_repo(self):
        self.write_old()
        lines = self.run_cli("lessons", "--stage", "fw-test-writer", "--repo", self.make_firmware_repo())[1].splitlines()
        self.assertIn("舊做法", lines[0])
        self.assertEqual(lines[1:], [
            "這個 repo 的路徑（從 repo 根目錄起，不用猜）：",
            "- 測試：tools/test/tests",
            "- mutant：tools/test/mutants",
            "- 正式程式：fw/Core/Inc、fw/Core/Src",
            "- 文件：docs",
        ])

    def test_folders_are_printed_even_without_any_lesson(self):
        out = self.run_cli("lessons", "--stage", "fw-test-writer", "--repo", self.make_firmware_repo())[1]
        self.assertIn("沒有記錄", out)
        self.assertIn("- 測試：tools/test/tests", out)

    def test_repo_without_coding_rules_config_prints_no_folders(self):
        out = self.run_cli("lessons", "--stage", "fw-test-writer", "--repo", self.make_worktree("plain"))[1]
        self.assertEqual(out.strip(), "沒有記錄")

    # --- 重複 ---

    def test_same_type_in_another_project_and_stage_is_a_repeat(self):
        self.write_old(repo="ci-common", stage="fw-code-writer", type="long-command", level="log")
        code, _, err = self.add()
        self.assertEqual(code, 2)
        self.assertIn("第 2 次", err)

    def test_stronger_solution_is_accepted_and_marked_repeat(self):
        self.write_old(type="long-command", level="log")
        code = self.add("--where", self.rule, "--quote", "先建置", level="rule")[0]
        self.assertEqual(code, 0)
        self.assertTrue(self.entries()[-1]["repeat"])

    def test_same_strength_needs_a_reason(self):
        self.write_old(type="long-command", level="log")
        code = self.add("--not-stronger", "要靠判斷，機器看不出來")[0]
        self.assertEqual(code, 0)
        self.assertEqual(self.entries()[-1]["not_stronger"], "要靠判斷，機器看不出來")

    def test_other_type_compares_signature(self):
        self.add("--signature", "a", kind="other")
        self.assertEqual(self.add("--signature", "b", kind="other")[0], 0)
        self.assertEqual(self.add("--signature", "a", kind="other")[0], 2)

    def test_other_type_requires_a_signature(self):
        self.assertEqual(self.add(kind="other")[0], 2)

    def test_unknown_type_is_refused(self):
        self.assertEqual(self.add(kind="made-up")[0], 2)

    # --- 方案寫在哪裡 ---

    def test_rule_without_a_file_is_refused(self):
        self.assertEqual(self.add(level="rule")[0], 2)

    def test_rule_whose_quote_is_not_in_the_file_is_refused(self):
        code, _, err = self.add("--where", self.rule, "--quote", "沒寫的話", level="rule")
        self.assertEqual(code, 2)
        self.assertIn("找不到", err)

    def test_script_with_an_existing_file_needs_no_quote(self):
        self.assertEqual(self.add("--where", self.rule, level="script")[0], 0)

    def test_missing_file_is_refused(self):
        self.assertEqual(self.add("--where", self.rule + "x", level="hook")[0], 2)

    # --- hook 正常擋下 ---

    def test_blocked_is_counted_apart_and_never_a_repeat(self):
        self.write_old(type="long-command")
        code = self.run_cli("add", "--repo", CONTROLLER, "--stage", "fw-test-writer", "--mr", "1", "--job", "red",
                            "--category", "skipped-step", "--type", "long-command", "--evidence", "e", "--blocked")[0]
        self.assertEqual(code, 0)
        self.assertFalse(self.entries()[-1]["repeat"])
        out = self.run_cli("summary")[1]
        self.assertIn("共 1 筆", out)
        self.assertIn("hook 正常擋下：1 筆", out)

    def test_blocked_entry_does_not_hide_the_previous_solution(self):
        self.write_old(type="long-command", level="log")
        self.write_old(type="long-command", level="hook", blocked=True)
        self.assertEqual(self.add()[0], 2)

    # --- summary ---

    def test_summary_counts_recurrences_by_type(self):
        for _ in range(3):
            self.write_old(type="wrong-path")
        self.write_old(type="edit-mismatch")
        out = self.run_cli("summary", "--repo", "ctrl-lora-security")[1]
        self.assertIn("重複出現的錯誤：2 筆", out)
        self.assertRegex(out, r"3 +wrong-path")


if __name__ == "__main__":
    unittest.main()
