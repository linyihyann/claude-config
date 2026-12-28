"""check_mutant_kills.py 的測試：python -m unittest discover -s skills/coding-rules/tools -p "test_check_mutant_kills.py" """
import json
import os
import subprocess
import sys
import tempfile
import unittest

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(TOOLS_DIR, "check_mutant_kills.py")

# repo 自己的 mutate.py 的替身：只有這支工具用到的函式。test_first 跑過第 1 行，test_second 跑過第 2 行。
ENGINE = '''
import os
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
NAMES = ["test_first", "test_second", "test_lost"]
RAN = {1: {"test_first"}, 2: {"test_second"}}
def reach_inputs(root):
    return "same"
def read_reach_map(inputs):
    with open(os.path.join(REPO, "map.txt")) as handle:
        return (NAMES, {"unreadable": {"test_lost"}}) if handle.read() == inputs else None
def expand_kills(kills, names):
    return [name for name in names if name in kills or "test_*" in kills]
def tests_reaching(mutant, source_text, coverage, names):
    if mutant["file"].endswith(".h"):
        return "header", set()
    line = source_text[:source_text.index(mutant["find"])].count("\\n") + 1
    return None, RAN[line]
'''


def mutant(mutant_id, find, kills, file="a.c"):
    return {"id": mutant_id, "file": file, "find": find, "replace": "x", "kills": kills, "why": "w"}


OLD_WRONG = mutant("old-wrong", "one", ["test_second"])


class CheckMutantKillsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = folder.name
        self.write("a.c", "int one;\nint two;\n")
        self.write("a.h", "int three;\n")
        self.write("map.txt", "same")
        self.write("tools/test/engine/mutate.py", ENGINE)
        self.catalog(OLD_WRONG)
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        self.git("tag", "base")

    def git(self, *arguments):
        subprocess.run(["git", "-C", self.repo, *arguments], check=True, capture_output=True)

    def write(self, relative, text):
        path = os.path.join(self.repo, *relative.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def catalog(self, *mutants):
        self.write("tools/test/mutants/a.json", json.dumps({"mutants": list(mutants)}))

    def run_tool(self, base="base"):
        return subprocess.run([sys.executable, TOOL, self.repo, "--base", base], capture_output=True, text=True,
                              encoding="utf-8", check=False)

    def test_engine_whose_reach_inputs_takes_no_root(self):
        self.write("tools/test/engine/mutate.py", ENGINE.replace("def reach_inputs(root):", "def reach_inputs():"))
        self.catalog(OLD_WRONG, mutant("new-wrong", "one", ["test_second"]))
        self.assertIn("new-wrong: test_second", self.run_tool().stdout)

    def test_kills_that_ran_the_line_pass(self):
        self.catalog(OLD_WRONG, mutant("right", "two", ["test_second"]))
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("檢查 1 個 mutant，有候選的 0 個", result.stdout)

    def test_kills_that_never_ran_the_line_are_listed(self):
        self.catalog(OLD_WRONG, mutant("wrong", "two", ["test_first", "test_second"]))
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("wrong: test_first\n", result.stdout)
        self.assertNotIn("old-wrong", result.stdout)

    def test_existing_mutant_with_new_kills_is_checked(self):
        self.catalog({**OLD_WRONG, "kills": ["test_first", "test_second"]})
        self.assertIn("old-wrong: test_second", self.run_tool().stdout)

    def test_unreadable_test_is_not_a_candidate_but_is_reported(self):
        self.catalog(OLD_WRONG, mutant("lost", "two", ["test_second", "test_lost"]))
        result = self.run_tool()
        self.assertEqual(result.returncode, 0)
        self.assertIn("test_lost", result.stdout)
        self.assertIn("判斷不了", result.stdout)

    def test_undecided_mutant_is_reported_not_passed_silently(self):
        self.catalog(OLD_WRONG, mutant("in-header", "three", ["test_first"], file="a.h"))
        result = self.run_tool()
        self.assertEqual(result.returncode, 0)
        self.assertIn("in-header: 判斷不了（header）", result.stdout)

    def test_unusable_map_is_not_checked_and_not_rebuilt(self):
        self.write("map.txt", "other")
        self.catalog(OLD_WRONG, mutant("wrong", "two", ["test_first"]))
        result = self.run_tool()
        self.assertEqual(result.returncode, 2)
        self.assertIn("沒檢查", result.stdout)

    def test_engine_without_a_stored_map_is_not_checked(self):
        self.write("tools/test/engine/mutate.py", "")
        result = self.run_tool()
        self.assertEqual(result.returncode, 2)
        self.assertIn("沒檢查", result.stdout)

    def test_engine_folder_gets_no_pycache(self):
        self.run_tool()
        self.assertEqual(os.listdir(os.path.join(self.repo, "tools", "test", "engine")), ["mutate.py"])

    def test_unknown_base_is_an_error(self):
        self.assertEqual(self.run_tool(base="no-such-ref").returncode, 2)


if __name__ == "__main__":
    unittest.main()
