"""host_test.py 的測試：python -m unittest discover -s tools -p "test_host_test.py"

不真的建置：run_command 換成假的 cmake、ctest。真的建置在三個韌體專案上實跑確認。
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host_test  # noqa: E402

OLD = 'void test_link_old(void)\n{\n    CHECK(1);\n}\n'
NEW = 'void test_link_new(void)\n{\n    CHECK(2);\n}\n'


class FakeTools:
    """cmake、ctest 的替身：建置時寫登記檔，ctest 依 failing 寫 JUnit。"""

    def __init__(self, test_dir):
        self.test_dir = test_dir
        self.failing = {}
        self.build_code = 0
        self.no_requirement = set()
        self.commands = []
        self.ran = []

    def __call__(self, argv, cwd, log):
        self.commands.append(argv)
        out = os.path.join(self.test_dir, "out")
        if argv[0] == "cmake" and "--build" not in argv:
            os.makedirs(out, exist_ok=True)
            open(os.path.join(out, "CMakeCache.txt"), "w").close()
            return 0, ""
        if argv[0] == "cmake":
            if self.build_code:
                return self.build_code, "a.c:3:1: error: unknown type\n"
            for target in argv[argv.index("--target") + 1:]:
                with open(os.path.join(self.test_dir, "tests", target + ".c"), encoding="utf-8") as handle:
                    names = host_test.TEST_FUNCTION.findall(handle.read())
                exe = os.path.join(out, target + ".exe")
                if not os.path.exists(exe):
                    open(exe, "w").close()
                with open(os.path.join(out, target + "_tests.cmake"), "w", encoding="utf-8") as handle:
                    handle.writelines(f'add_test({name} "{exe}" -n {name})\n' for name in names)
            return 0, ""
        with open(argv[argv.index("--tests-from-file") + 1], encoding="utf-8") as handle:
            names = handle.read().split()
        self.ran += names
        with open(argv[argv.index("--output-junit") + 1], "w", encoding="utf-8") as handle:
            handle.write("<testsuite>")
            for name in names:
                mark = "" if name in self.no_requirement else "§1: x\n"
                message = self.failing.get(name)
                body = "" if message is None else '<failure message="Failed"/>'
                line = "" if message is None else f"t.c:3:{name}:FAIL: {message}\n"
                handle.write(f'<testcase name="{name}">{body}<system-out>{mark}{line}</system-out></testcase>')
            handle.write("</testsuite>")
        return (8 if self.failing else 0), ""


class HostTestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 建 git repo 要好幾個行程，只建一次，每個測試各用一份複本
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.template = os.path.join(folder.name, "repo")
        tests = os.path.join(cls.template, "tools", "test", "tests")
        os.makedirs(tests)
        for path, text in ((os.path.join(tests, "..", "CMakePresets.json"), "{}"),
                           (os.path.join(tests, "test_lora_link.c"), OLD),
                           (os.path.join(tests, "test_other.c"), "void test_other_a(void)\n{\n}\n")):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        for arguments in (["init", "-q"], ["add", "."],
                          ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run(["git", "-C", cls.template, *arguments], check=True, capture_output=True)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = os.path.join(folder.name, "repo")
        shutil.copytree(self.template, self.repo)
        self.test_dir = os.path.join(self.repo, "tools", "test")
        self.tools = FakeTools(self.test_dir)
        patcher = mock.patch.object(host_test, "run_command", self.tools)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, stem, text):
        with open(os.path.join(self.test_dir, "tests", stem + ".c"), "w", encoding="utf-8") as handle:
            handle.write(text)

    def run_cli(self, *arguments):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = host_test.main(["--repo", self.repo, *arguments])
        return code, out.getvalue()

    # --- 選測試 ---

    def test_file_name_runs_every_test_of_that_file_only(self):
        code, out = self.run_cli("test_lora_link")
        self.assertEqual(code, 0)
        self.assertEqual(self.tools.ran, ["test_link_old"])
        self.assertIn("通過 1", out)

    def test_module_name_and_path_mean_the_same_file(self):
        for name in ("lora_link", "tools/test/tests/test_lora_link.c"):
            self.tools.ran = []
            self.run_cli(name)
            self.assertEqual(self.tools.ran, ["test_link_old"])

    def test_unknown_file_is_an_error(self):
        code, out = self.run_cli("test_nothing")
        self.assertEqual(code, 2)
        self.assertIn("test_nothing", out)

    def test_no_file_and_no_all_is_an_error(self):
        self.assertEqual(self.run_cli()[0], 2)

    def test_repo_can_be_any_folder_inside(self):
        self.repo = os.path.join(self.test_dir, "tests")
        self.assertEqual(self.run_cli("lora_link")[0], 0)

    # --- 結果 ---

    def test_failure_is_reported_with_its_message(self):
        self.tools.failing = {"test_link_old": "Expected 1 Was 2"}
        code, out = self.run_cli("lora_link")
        self.assertEqual(code, 1)
        self.assertIn("Expected 1 Was 2", out)

    def test_missing_requirement_mark_fails(self):
        self.tools.no_requirement = {"test_link_old"}
        code, out = self.run_cli("lora_link")
        self.assertEqual(code, 1)
        self.assertIn("REQUIREMENT", out)

    def test_build_error_is_code_2_and_shows_the_error_line(self):
        self.tools.build_code = 1
        code, out = self.run_cli("lora_link")
        self.assertEqual(code, 2)
        self.assertIn("unknown type", out)
        self.assertEqual(self.tools.ran, [])

    def test_configures_only_when_there_is_no_cache(self):
        self.run_cli("lora_link")
        self.run_cli("lora_link")
        configures = [c for c in self.tools.commands if c[0] == "cmake" and "--build" not in c]
        self.assertEqual(len(configures), 1)

    # --- 只建置 ---

    def built_targets(self):
        return sorted(target for command in self.tools.commands if "--target" in command
                      for target in command[command.index("--target") + 1:])

    def test_build_only_without_a_name_builds_every_file_and_runs_no_test(self):
        code, out = self.run_cli("--build-only")
        self.assertEqual(code, 0)
        self.assertEqual(self.built_targets(), ["test_lora_link", "test_other"])
        self.assertEqual(self.tools.ran, [])
        self.assertIn("建置完成", out)

    def test_build_only_with_a_name_builds_that_file(self):
        self.assertEqual(self.run_cli("--build-only", "lora_link")[0], 0)
        self.assertEqual(self.built_targets(), ["test_lora_link"])
        self.assertEqual(self.tools.ran, [])

    def test_build_only_reports_a_build_error(self):
        self.tools.build_code = 1
        code, out = self.run_cli("--build-only")
        self.assertEqual(code, 2)
        self.assertIn("unknown type", out)

    def test_build_only_stops_at_the_budget(self):
        with mock.patch.object(host_test, "BUILD_CHUNK_TARGETS", 1), mock.patch.object(host_test, "BUDGET_S", 0):
            code, out = self.run_cli("--build-only")
        self.assertEqual(code, 3)
        self.assertIn("還沒建置完", out)

    def test_build_only_cannot_be_combined_with_a_run_mode(self):
        self.assertEqual(self.run_cli("--build-only", "--all")[0], 2)
        self.assertEqual(self.run_cli("--build-only", "--red", "lora_link")[0], 2)

    # --- 紅 ---

    def test_red_passes_when_every_new_test_fails(self):
        self.write("test_lora_link", OLD + NEW)
        self.tools.failing = {"test_link_new": "Expected 2 Was 0"}
        code, out = self.run_cli("--red", "lora_link")
        self.assertEqual(code, 0)
        self.assertIn("Expected 2 Was 0", out)

    def test_red_fails_when_a_new_test_already_passes(self):
        self.write("test_lora_link", OLD + NEW)
        code, out = self.run_cli("--red", "lora_link")
        self.assertEqual(code, 1)
        self.assertIn("不是紅：test_link_new", out)

    def test_red_counts_a_changed_test_as_new(self):
        self.write("test_lora_link", OLD.replace("CHECK(1)", "CHECK(3)"))
        self.assertIn("不是紅：test_link_old", self.run_cli("--red", "lora_link")[1])

    def test_red_accepts_a_test_declared_green(self):
        self.write("test_lora_link", OLD + NEW)
        code, out = self.run_cli("--red", "--green", "test_link_new", "lora_link")
        self.assertEqual(code, 0)
        self.assertIn("本來就會通過", out)

    def test_red_fails_when_an_untouched_test_breaks(self):
        self.write("test_lora_link", OLD + NEW)
        self.tools.failing = {"test_link_new": "x", "test_link_old": "壞了"}
        code, out = self.run_cli("--red", "lora_link")
        self.assertEqual(code, 1)
        self.assertIn("既有測試失敗", out)

    def test_red_without_new_tests_is_an_error(self):
        self.assertEqual(self.run_cli("--red", "lora_link")[0], 2)

    # --- 分批 ---

    def test_all_runs_every_file(self):
        self.assertEqual(self.run_cli("--all")[0], 0)
        self.assertEqual(sorted(self.tools.ran), ["test_link_old", "test_other_a"])

    def test_no_test_starts_in_the_run_that_spent_half_the_budget_building(self):
        with mock.patch.object(host_test, "BUDGET_S", 0):
            code, out = self.run_cli("--all")
        self.assertEqual(code, 3)
        self.assertIn("建置完成", out)
        self.assertEqual(self.tools.ran, [])

    def test_all_stops_at_the_budget_and_continues_next_time(self):
        with mock.patch.object(host_test, "CHUNK_TESTS", 1), mock.patch.object(host_test, "BUDGET_S", 0):
            self.run_cli("--all")  # 第一次只建置
            code, out = self.run_cli("--all")
            self.assertEqual(code, 3)
            self.assertIn("再執行一次", out)
            self.assertEqual(self.run_cli("--all")[0], 0)
        self.assertEqual(sorted(self.tools.ran), ["test_link_old", "test_other_a"])

    def test_all_stops_between_build_batches_too(self):
        with mock.patch.object(host_test, "BUILD_CHUNK_TARGETS", 1), mock.patch.object(host_test, "BUDGET_S", 0):
            code, out = self.run_cli("--all")
        self.assertEqual(code, 3)
        self.assertIn("還沒建置完", out)
        self.assertEqual(self.tools.ran, [])

    def test_failure_in_an_earlier_part_is_in_the_final_result(self):
        self.tools.failing = {"test_link_old": "壞了"}
        with mock.patch.object(host_test, "CHUNK_TESTS", 1), mock.patch.object(host_test, "BUDGET_S", 0):
            self.run_cli("--all")
            self.assertEqual(self.run_cli("--all")[0], 3)
            code, out = self.run_cli("--all")
        self.assertEqual(code, 1)
        self.assertIn("壞了", out)

    def test_rebuilt_executable_discards_its_earlier_results(self):
        with mock.patch.object(host_test, "CHUNK_TESTS", 1), mock.patch.object(host_test, "BUDGET_S", 0):
            self.run_cli("--all")
            self.run_cli("--all")
            first = self.tools.ran[0]
            stem = "test_lora_link" if first == "test_link_old" else "test_other"
            with open(os.path.join(self.test_dir, "out", stem + ".exe"), "w") as handle:
                handle.write("rebuilt")
            self.run_cli("--all")
        self.assertEqual(self.tools.ran.count(first), 2)

    def test_all_starts_over_after_a_complete_run(self):
        self.run_cli("--all")
        self.run_cli("--all")
        self.assertEqual(len(self.tools.ran), 4)

    def test_second_run_in_the_same_tree_is_refused(self):
        os.makedirs(os.path.join(self.test_dir, "out"), exist_ok=True)
        with host_test.tree_lock(os.path.join(self.test_dir, "out")) as is_free:
            self.assertTrue(is_free)
            code, out = self.run_cli("lora_link")
        self.assertEqual(code, 2)
        self.assertIn("正在執行", out)


if __name__ == "__main__":
    unittest.main()
