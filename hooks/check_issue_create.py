"""PreToolUse hook（matcher Bash|PowerShell）：開 issue 只給 issue-writer 執行。

依據：rules/auto-commit-push-mr.md「Issue」（使用者 2026-12-30 要求開 issue 用 Sonnet／medium 的 agent，並加 hook）。

擋下（agent_type 不是 issue-writer 時），只看命令位置上的 glab，grep、commit 訊息裡提到的不算：
  - glab issue create、glab issue new
  - glab api 對 projects/<id>/issues 送 POST（指定 -X POST，或沒指定 method 而帶欄位、--input）
放行：列出、查詢 issue，留言、改 label、關閉（路徑有 iid），開 MR。
擋不到：python 腳本自己呼叫 glab（tools/open_mutation_issues.py）、路徑放在變數裡、包在另一層 shell 裡。
hook 本身出錯時放行。
"""
import json
import re
import sys

from check_board_writes import program_and_arguments

WRITER = "issue-writer"
TOOLS = ("Bash", "PowerShell")
BLOCK_EXIT = 2
# Bash 的 \ 與 PowerShell 的 ` 換行接續
LINE_CONTINUATION = re.compile(r"[\\`]\r?\n")
# $( 與 ( 也分段，指令替換裡的 glab 才會落在命令位置
SEGMENT_SPLIT = re.compile(r"&&|\|\||\$\(|[;|\n(]")
ISSUE_COLLECTION = re.compile(r"^/?projects/[^/?]+/issues/?(\?.*)?$")
FIELD_FLAG = re.compile(r"^(-f|-F|--field|--raw-field|--input)")
METHOD_FLAG = re.compile(r"^(?:-X|--method)=?(.*)$")


def api_method(arguments):
    for index, argument in enumerate(arguments):
        flag = METHOD_FLAG.match(argument)
        if flag:
            value = flag.group(1) or "".join(arguments[index + 1:index + 2])
            return value.upper()
    has_fields = any(FIELD_FLAG.match(argument) for argument in arguments)
    return "POST" if has_fields else "GET"


def creates_issue(segment):
    program, arguments = program_and_arguments(segment)
    if program != "glab":
        return False
    if arguments[:1] == ["issue"]:
        return arguments[1:2] in (["create"], ["new"])
    if arguments[:1] != ["api"]:
        return False
    targets_issues = any(ISSUE_COLLECTION.match(argument) for argument in arguments)
    return targets_issues and api_method(arguments) == "POST"


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") not in TOOLS or hook_input.get("agent_type") == WRITER:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    command = LINE_CONTINUATION.sub(" ", tool_input["command"])
    if not any(creates_issue(segment) for segment in SEGMENT_SPLIT.split(command)):
        return None
    return (
        f"開 issue 交給 {WRITER} 執行（rules/auto-commit-push-mr.md 的「Issue」）："
        f"主對話用 Agent 交派 {WRITER}，prompt 照 agents/{WRITER}.md 的定義給；"
        "需要使用者確認的草稿先確認。其他 subagent 停下來回報主對話。不換一種寫法繞過。"
    )


def main():
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        message = decide(json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace")))
    except Exception:  # noqa: BLE001
        return 0
    if message is None:
        return 0
    print(message, file=sys.stderr)
    return BLOCK_EXIT


if __name__ == "__main__":
    sys.exit(main())
