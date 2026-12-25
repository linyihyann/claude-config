"""check_mutant_build.py 的測試：python -m unittest discover -s skills/coding-rules/tools -p "test_check_mutant_build.py" """
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(TOOLS_DIR, "check_mutant_build.py")
HOSTCC = os.environ.get("HOSTCC") or shutil.which("gcc")
NINJA = shutil.which("ninja")
SOURCE = '#include "limit.h"\nint half(int number)\n{\n    return number / LIMIT;\n}\n'


def mutant(mutant_id, find, replace, file="app/src/half.c", kills=("test_half",)):
    return {"id": mutant_id, "file": file, "find": find, "replace": replace, "kills": list(kills), "why": "w"}


OLD_BROKEN = mutant("old-broken", "return number", "return missing_before")


@unittest.skipUnless(HOSTCC and NINJA, "需要 HOSTCC 與 ninja")
class CheckMutantBuildTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        # 路徑帶空白：韌體 repo 都放在「01. Project」底下
        self.repo = os.path.join(folder.name, "my repo")
        self.write("app/src/half.c", SOURCE)
        self.write("app/src/limit.h", "#define LIMIT 2\n")
        self.write("app/src/unbuilt.c", "int unbuilt;\n")
        self.write("tools/ci/project.json", json.dumps({"app_root": "app", "test": {"build_dir": "out"}}))
        self.write("tools/test/out/CMakeCache.txt", f"CMAKE_MAKE_PROGRAM:FILEPATH={NINJA}\n")
        source = os.path.join(self.repo, "app", "src", "half.c").replace("\\", "/")
        self.write("tools/test/out/build.ninja",
                   f'rule cc\n  command = "{HOSTCC}" -std=gnu11 -MD -MT half.o -MF half.d -o half.o -c "$in_path"\n'
                   f'build half.o: cc {source.replace(":", "$:").replace(" ", "$ ")}\n  in_path = {source}\n')
        self.write(".gitignore", "tools/test/out/\n")
        self.catalog(OLD_BROKEN)
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        self.git("tag", "base")

    def git(self, *arguments):
        subprocess.run(["git", "-C", self.repo, *arguments], check=True, capture_output=True)

    def write(self, relative, text):
        path = os.path.join(self.repo, *relative.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\r\n") as handle:
            handle.write(text)

    def catalog(self, *mutants):
        self.write("tools/test/mutants/half.json", json.dumps({"mutants": list(mutants)}))

    def run_tool(self, base="base"):
        return subprocess.run([sys.executable, TOOL, self.repo, "--base", base], capture_output=True, text=True,
                              encoding="utf-8", check=False)

    def test_new_mutant_that_compiles_passes(self):
        self.catalog(OLD_BROKEN, mutant("good", "number / LIMIT", "number * LIMIT"))
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("編過 1 個，編不過 0 個，沒檢查 0 個", result.stdout)

    def test_new_mutant_that_does_not_compile_fails_with_its_error(self):
        self.catalog(OLD_BROKEN, mutant("bad", "number / LIMIT", "missing_name"))
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("bad: 編不過", result.stdout)
        self.assertIn("missing_name", result.stdout)

    def test_mutant_unchanged_since_the_base_is_not_compiled(self):
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("編過 0 個，編不過 0 個，沒檢查 0 個", result.stdout)

    def test_mutant_whose_only_kills_changed_is_not_compiled(self):
        self.catalog({**OLD_BROKEN, "kills": ["test_other"]})
        self.assertEqual(self.run_tool().returncode, 0)

    def test_existing_mutant_with_a_new_replace_is_compiled(self):
        self.catalog({**OLD_BROKEN, "replace": "return missing_after"})
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing_after", result.stdout)

    def test_header_and_unbuilt_source_are_listed_as_not_checked(self):
        self.catalog(OLD_BROKEN, mutant("in-header", "LIMIT 2", "LIMIT 3", file="app/src/limit.h"),
                     mutant("in-unbuilt", "int unbuilt", "long unbuilt", file="app/src/unbuilt.c"))
        result = self.run_tool()
        self.assertEqual(result.returncode, 0)
        self.assertIn("沒檢查 2 個", result.stdout)
        self.assertIn("in-header: 沒檢查", result.stdout)
        self.assertIn("in-unbuilt: 沒檢查", result.stdout)

    def test_find_that_is_gone_fails(self):
        self.catalog(OLD_BROKEN, mutant("gone", "no such text", "x"))
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("gone: find", result.stdout)

    def test_source_that_does_not_compile_itself_is_not_blamed_on_the_mutant(self):
        self.write("app/src/half.c", SOURCE + "broken here\n")
        self.catalog(OLD_BROKEN, mutant("good", "number / LIMIT", "number * LIMIT"))
        result = self.run_tool()
        self.assertEqual(result.returncode, 2)
        self.assertIn("沒有改壞的原始檔就編不過", result.stdout)

    def test_unknown_base_is_an_error_not_everything_new(self):
        self.assertEqual(self.run_tool(base="no-such-ref").returncode, 2)

    def test_missing_build_is_an_error(self):
        self.catalog(OLD_BROKEN, mutant("good", "number / LIMIT", "number * LIMIT"))
        os.remove(os.path.join(self.repo, "tools", "test", "out", "build.ninja"))
        result = self.run_tool()
        self.assertEqual(result.returncode, 2)
        self.assertIn("cmake --preset host-test", result.stdout)

    def test_no_file_is_left_in_the_repo(self):
        self.catalog(OLD_BROKEN, mutant("good", "number / LIMIT", "number * LIMIT"))
        before = sorted(os.path.join(folder, name) for folder, _, names in os.walk(self.repo) for name in names)
        self.run_tool()
        after = sorted(os.path.join(folder, name) for folder, _, names in os.walk(self.repo) for name in names)
        self.assertEqual([path for path in after if ".git" not in path and ".ninja_" not in path],
                         [path for path in before if ".git" not in path])


if __name__ == "__main__":
    unittest.main()
