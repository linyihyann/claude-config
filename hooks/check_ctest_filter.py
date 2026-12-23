"""PreToolUse hook（matcher Bash|PowerShell）：管「跑哪些測試」。`ctest -R` 不拿測試檔名當篩選條件；
寫程式的 subagent 不跑整組（host_test.py --all）。

整組的依據：agents/fw-test-writer.md、fw-code-writer.md 規定只跑相關的測試檔，整組由主對話在開 MR 前
跑一次。controller 整組超過 10 分鐘，subagent 跑整組出現過 2 次（#208、#147，2026-12-23）：原本定義檔
預設跑整組，大型 repo 的例外靠主對話記得寫在 prompt。只管 agent_type 是這兩個的呼叫。

依據：CTest 以測試函式名稱登記（ci-common toolkit/host-test/discover_tests.cmake），`-R` 比對的是
函式名稱，不是檔名。`-R test_lora_link` 而函式叫 test_link_* 時一個都選不到；部分函式剛好以檔名開頭
時只跑到一部分，看起來卻是全部通過。出現過 3 次（controller 2026-12-15、2026-12-21，bootloader
2026-12-22），前兩次的方案是規則與清單文字，照 errors-once 升級成 hook。

規則：
  - 主對話與所有 subagent 的 Bash、PowerShell 都管
  - ctest 指令的 -R／--tests-regex 裡，某個以 | 分開的項目（去掉 ^、$）是測試檔名，或檔名去掉
    test_ 的模組名稱，而整個篩選條件選不到那個檔案的全部測試函式時擋下（結束碼 2）。函式名稱以檔名
    開頭、選得到整個檔案時放行
  - 測試檔從指令執行的資料夾往上找（tools/test/tests，或旁邊有 CMakePresets.json 的 tests），
    指令裡的 `cd <路徑>` 與 `--test-dir` 一起解析
  - 只列名稱（-N、--show-only）放行
  - 沒有對應測試檔的名稱（例如 test_lora_rx 沒有同名的檔案）放行：看不出要跑哪些測試
  - 路徑含變數或解析不了、引號不成對時判斷不了，放行
hook 本身出錯時放行：這個檢查只是擋下已知的錯，不能因為 hook 壞了讓工作做不了。
"""
import glob
import json
import os
import re
import sys

from check_scratch_location import CD_COMMAND, to_native

TOOLS = ("Bash", "PowerShell")
# 引號裡的 |、;、& 是篩選條件或字串的一部分，不切開
SHELL_PIECE = re.compile(r""""[^"]*"|'[^']*'|&&|\|\||[;|\n]|[^"'&|;\n]+|.""")
SEPARATORS = ("&&", "||", ";", "|", "\n")
WORD = re.compile(r""""[^"]*"|'[^']*'|[^\s"']+|["']""")
ASSIGNMENT = re.compile(r"^(?:\$env:)?[A-Za-z_]\w*=")
TEST_FUNCTION = re.compile(r"^[ \t]*void[ \t]+(test_\w+)[ \t]*\(", re.MULTILINE)
FILTER_OPTIONS = ("-R", "--tests-regex")
LIST_OPTIONS = ("-N", "--show-only")
WRITER_AGENTS = ("fw-test-writer", "fw-code-writer")
PYTHON_PROGRAM = re.compile(r"^(?:py|python)[\d.]*(?:\.exe)?$")


def split_commands(command):
    """-> 用 shell 分隔符號切開的指令片段。"""
    segments = [""]
    for piece in SHELL_PIECE.findall(command):
        if piece in SEPARATORS:
            segments.append("")
        else:
            segments[-1] += piece
    return segments


def ctest_arguments(segment):
    """-> 這個片段是 ctest 指令時回它的參數，否則回 None。"""
    words = WORD.findall(segment)
    while words and (words[0] == "&" or ASSIGNMENT.match(words[0])):
        words = words[1:]
    if not words:
        return None

    program = os.path.basename(words[0].strip("\"'").replace("\\", "/")).lower()
    if program not in ("ctest", "ctest.exe"):
        return None
    return [word.strip("\"'") if len(word) > 1 else word for word in words[1:]]


def program_name(word):
    return os.path.basename(word.strip("\"'").replace("\\", "/")).lower()


def is_full_suite(segment):
    """-> 這個片段是不是用 python 執行 host_test.py 並帶 --all。"""
    words = WORD.findall(segment)
    for position, word in enumerate(words):
        if program_name(word) != "host_test.py":
            continue
        before = [earlier for earlier in words[:position] if not earlier.startswith("-")]
        return bool(before) and PYTHON_PROGRAM.match(program_name(before[-1])) is not None and "--all" in words[position:]
    return False


def option_value(arguments, names):
    """-> names 裡任一個選項的下一個參數，沒有回 None。"""
    for position, argument in enumerate(arguments[:-1]):
        if argument in names:
            return arguments[position + 1]
    return None


def find_test_files(start):
    """-> {檔名（不含 .c）: 測試函式名稱}；從 start 往上找第一個有測試檔的資料夾。"""
    current = start
    while current:
        for tests in (os.path.join(current, "tools", "test", "tests"), os.path.join(current, "tests")):
            is_known_layout = not tests.endswith(os.path.join(current, "tests")) or os.path.exists(
                os.path.join(current, "CMakePresets.json"))
            paths = glob.glob(os.path.join(glob.escape(tests), "test_*.c")) if is_known_layout else []
            if paths:
                files = {}
                for path in paths:
                    with open(path, encoding="utf-8", errors="replace") as handle:
                        files[os.path.splitext(os.path.basename(path))[0]] = TEST_FUNCTION.findall(handle.read())
                return files

        parent = os.path.dirname(current)
        current = None if parent == current else parent
    return {}


def suggestion(functions):
    """-> 跑整個檔案的寫法。"""
    prefix = os.path.commonprefix(functions)
    prefix = prefix[:prefix.rfind("_") + 1]
    if len(prefix) > len("test_"):
        return f'跑整個檔案用 -R "^{prefix}"'
    return "先用 ctest -N 列出名稱，再用函式名稱篩"


def check_filter(value, directory):
    """-> 選不到整個檔案時的說明清單。"""
    files = find_test_files(directory)
    named = [alternative.strip("()^$") for alternative in value.split("|")]
    pattern = re.compile(value)
    problems = []
    for name in named:
        stem = name if name in files else "test_" + name  # lora_link -> test_lora_link.c
        functions = files.get(stem, [])
        selected = [function for function in functions if pattern.search(function)]
        if len(selected) < len(functions):
            problems.append(
                f"{stem}.c 的測試只選得到 {len(selected)}/{len(functions)} 個。{suggestion(functions)}")
    return problems


def find_violations(command, cwd):
    """-> 指令裡每個拿檔名篩選而漏掉測試的說明。"""
    base = to_native(cwd, os.getcwd()) if isinstance(cwd, str) else None
    violations = []
    for segment in split_commands(command):
        cd = CD_COMMAND.match(segment)
        if cd:
            base = to_native(cd.group(1).strip("\"'"), base)
            continue

        arguments = ctest_arguments(segment)
        if arguments is None or any(option in arguments for option in LIST_OPTIONS):
            continue
        value = option_value(arguments, FILTER_OPTIONS)
        test_dir = option_value(arguments, ("--test-dir",))
        directory = base if test_dir is None else to_native(test_dir, base)
        if value is not None and directory is not None:
            violations.extend(check_filter(value, directory))
    return violations


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") not in TOOLS:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    if hook_input.get("agent_type") in WRITER_AGENTS and any(map(is_full_suite, split_commands(tool_input["command"]))):
        return ("這個 subagent 不跑整組測試：只跑相關的測試檔 "
                "python D:/claude-config/tools/host_test.py --repo <repo 路徑> <測試檔名>。"
                "整組由主對話在開 MR 前跑一次，CI 也會再跑")
    violations = find_violations(tool_input["command"], hook_input.get("cwd"))
    if not violations:
        return None
    return ("ctest -R 比對的是測試函式名稱，不是檔名：" + "；".join(violations)
            + "。跑整個測試檔用 python D:/claude-config/tools/host_test.py --repo <repo 路徑> <測試檔名>")


def main():
    try:
        message = decide(json.load(sys.stdin))
    except Exception:
        return 0
    if message is None:
        return 0
    print(message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
