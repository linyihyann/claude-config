"""PreToolUse hook（matcher Bash|PowerShell）：在本機實際跑 mutant 之前先詢問使用者。

依據：mutant 只由排程的 test:mutation 跑（使用者 2026-11-26 決定，2026-12-22 指定所有專案適用）。
出現過 2 次（fw-reviewer 2026-12-04、bootloader 主對話 2026-12-22），前面的方案是定義檔與清單
文字，照 errors-once 升級成 hook。

規則：
  - 主對話與所有 subagent 的 Bash、PowerShell 都管
  - 指令執行 mutate.py（直接執行或用 python、py 執行），而且沒有帶 --coverage、--reach、--help
    時回 permissionDecision "ask"：這三個不跑 mutant（toolkit/host-test/mutate.py 的 parse_args）。
    用詢問而不是擋下：使用者要求重跑某個 mutant 時按允許就能跑
  - 只提到檔名的指令放行（grep、git、python -m、heredoc 與引號裡的文字）
  - 腳本路徑放在變數裡、用另一層 shell（bash -c、pwsh -Command、Start-Process）啟動時看不出來，放行
hook 本身出錯時放行。
"""
import json
import re
import sys

from check_ctest_filter import ASSIGNMENT, WORD, split_commands

TOOLS = ("Bash", "PowerShell")
RUNNER = "mutate.py"
RUNS_NO_MUTANT = ("--coverage", "--reach", "--help")
# argparse 接受縮寫；"--re" 分不出 --reach 或 --report，所以至少要 5 個字元
SHORTEST_ABBREVIATION = 5
WRAPPERS = ("&", "timeout", "time", "nohup", "env", "do", "then", "else", "{")
INTERPRETER = re.compile(r"^(python[\d.]*|py)(\.exe)?$")
HEREDOC = re.compile(r"""<<-?[ \t]*(["']?)(\w+)\1([^\n]*)\n.*?^[ \t]*\2[ \t]*$""", re.DOTALL | re.MULTILINE)
LINE_CONTINUATION = re.compile(r"[\\`]\r?\n")
REASON = ("這個指令會在本機實際跑 mutant。mutant 只由排程的 test:mutation 跑（所有專案），"
          "本機只跑 --coverage、--reach。確定這次要在本機跑才按允許。")


def base_name(word):
    return word.replace("\\", "/").rsplit("/", 1)[-1].lower()


def command_words(segment):
    """-> 去掉引號、前置的包裝指令與環境變數指定之後的字。"""
    words = [word.strip("\"'") if len(word) > 1 else word for word in WORD.findall(segment)]
    while words:
        first = words[0].lstrip("(")
        if first in WRAPPERS or not first or ASSIGNMENT.match(first) or first.replace(".", "").isdigit():
            words = words[1:]
        elif first.startswith("-"):  # timeout 的選項
            words = words[1:]
        else:
            return [first] + [word.rstrip(")") for word in words[1:]]
    return []


def runner_arguments(words):
    """-> 這串字是執行 mutate.py 時回它的參數，否則回 None。"""
    if not words:
        return None
    if base_name(words[0]) == RUNNER:
        return words[1:]
    if not INTERPRETER.match(base_name(words[0])):
        return None

    rest = words[1:]
    while rest and rest[0].startswith("-"):
        if rest[0] in ("-m", "-c"):  # 跑的是模組或字串，後面的 mutate.py 只是它的參數
            return None
        rest = rest[1:]
    if rest and base_name(rest[0]) == RUNNER:
        return rest[1:]
    return None


def runs_no_mutant(argument):
    if argument == "-h":
        return True
    return len(argument) >= SHORTEST_ABBREVIATION and any(
        option.startswith(argument) for option in RUNS_NO_MUTANT)


def runs_mutants(command):
    """-> 指令裡有沒有一段會實際跑 mutant。"""
    text = HEREDOC.sub(r"\3", LINE_CONTINUATION.sub(" ", command))
    for segment in split_commands(text.replace("$(", "\n")):
        arguments = runner_arguments(command_words(segment))
        if arguments is not None and not any(map(runs_no_mutant, arguments)):
            return True
    return False


def decide(hook_input):
    """-> 詢問時的說明，放行時回 None。"""
    if hook_input.get("tool_name") not in TOOLS:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    return REASON if runs_mutants(tool_input["command"]) else None


def main():
    try:
        reason = decide(json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace")))
    except Exception:
        return 0
    if reason is None:
        return 0

    decision = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }
    sys.stdout.buffer.write(json.dumps(decision, ensure_ascii=False).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
