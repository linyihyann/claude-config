"""PreToolUse hook（matcher Bash|PowerShell）：會寫板子的指令只給 bench-runner 執行。

依據：rules/hil-tests.md「實機測試交 bench-runner 執行」（使用者 2026-12-30 要求自動化，直接擋下、不詢問）。

擋下（agent_type 不是 bench-runner 時），只看命令位置上的程式，grep、commit 訊息裡提到的不算：
  - pytest 帶 --hardware
  - STM32_Programmer_CLI 的寫入、下載、抹除、改 option bytes（-ob 帶 =）、-rdu
  - 用 python 執行 tools/board_test/ 底下的腳本（test_*.py、只讀檔的分析腳本、--help 除外）
擋不到：路徑放在變數裡、包在其他腳本或另一層 shell 裡、用 GDB 寫 flash。
hook 本身出錯時放行。
"""
import json
import re
import sys

from check_scratch_location import CD_COMMAND

RUNNER = "bench-runner"
TOOLS = ("Bash", "PowerShell")
BLOCK_EXIT = 2
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n]")
TOKEN = re.compile(r""""[^"]*"|'[^']*'|[^\s"']+""")
PROGRAMMER_WRITE = re.compile(r"^(-w\d*|--write|-d|--download|-e|--erase|-rdu)$", re.IGNORECASE)
PYTHON_NAMES = ("python", "python3", "py")
BOARD_DIR = "board_test"
# 只讀檔案、不接板子
OFFLINE_SCRIPTS = ("hw_report.py", "lora_pair_analyze.py")


def base_name(path):
    return re.split(r"[\\/]", path)[-1]


def program_and_arguments(segment):
    """-> 命令位置的程式（小寫、去掉 .exe）與它的參數；空的片段回 ("", [])。"""
    tokens = [token.strip("\"'") for token in TOKEN.findall(segment)]
    while tokens and (tokens[0] == "&" or re.match(r"^\w+=", tokens[0])):
        tokens = tokens[1:]
    if not tokens:
        return "", []
    return base_name(tokens[0]).lower().removesuffix(".exe"), tokens[1:]


def writes_with_programmer(arguments):
    if any(PROGRAMMER_WRITE.match(argument) for argument in arguments):
        return True
    return "-ob" in arguments and any("=" in argument for argument in arguments[arguments.index("-ob") + 1:])


def runs_board_script(arguments, directory):
    script = next((argument for argument in arguments if argument.endswith(".py")), None)
    if script is None or "--help" in arguments:
        return False
    name = base_name(script)
    path = script.replace("\\", "/")
    in_board_dir = BOARD_DIR in path.split("/") or ("/" not in path and BOARD_DIR in directory)
    return in_board_dir and not name.startswith("test_") and name not in OFFLINE_SCRIPTS


def writes_board(segment, directory):
    program, arguments = program_and_arguments(segment)
    if program == "stm32_programmer_cli":
        return writes_with_programmer(arguments)

    if program in PYTHON_NAMES and "-m" in arguments[:-1]:
        module_index = arguments.index("-m") + 1
        if arguments[module_index] == "pytest":
            program, arguments = "pytest", arguments[module_index + 1:]

    if program == "pytest":
        return "--hardware" in arguments
    return program in PYTHON_NAMES and runs_board_script(arguments, directory)


def find_board_writes(command):
    found = []
    directory = ""
    for segment in SEGMENT_SPLIT.split(command):
        cd = CD_COMMAND.match(segment)
        if cd:
            directory = cd.group(1).strip("\"'")
            continue
        if writes_board(segment, directory):
            found.append(segment.strip())
    return found


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") not in TOOLS or hook_input.get("agent_type") == RUNNER:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    writes = find_board_writes(tool_input["command"])
    if not writes:
        return None
    return (
        f"這個指令會寫板子：{writes[0]}。實機測試交給 {RUNNER} 執行（rules/hil-tests.md）："
        f"主對話用 Agent 交派 {RUNNER}，prompt 照 agents/{RUNNER}.md 的定義給；測試計畫還沒給使用者確認時先確認。"
        "其他 subagent 停下來回報主對話。不換一種寫法繞過。"
    )


def main():
    try:
        message = decide(json.load(sys.stdin))
    except Exception:
        return 0
    if message is None:
        return 0
    print(message, file=sys.stderr)
    return BLOCK_EXIT


if __name__ == "__main__":
    sys.exit(main())
