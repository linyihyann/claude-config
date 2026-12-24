"""PreToolUse hook（matcher Bash|PowerShell）：寫程式的 subagent 不用 sleep、until 輪詢。

依據：agents/fw-code-writer.md、fw-test-writer.md、fw-mutant-writer.md 都規定：建置與測試在前景執行，
不用 sleep、until 輪詢；超過前景時間被系統轉到背景時，等完成通知。
fw-mutant-writer 在 controller !138 用 sleep 等背景工作 3 次（2026-12-18 記錄為 skipped-step，
方案強度 rule），同一階段在 !144 之前又被提出；規則文字擋不住，照 errors-once 升級成 hook。

規則：
  - 只管 agent_type 是 fw-code-writer、fw-test-writer、fw-mutant-writer 的 Bash、PowerShell；
    主對話與其他 subagent 放行
  - 指令切成命令片段（&&、||、;、|、換行），去掉開頭的 do、then、else、{、(、! 和
    powershell -Command／pwsh -c 之後，第一個字是 sleep、Start-Sleep、Wait-Process（不分大小寫）
    或 until 的片段擋下（結束碼 2）。Wait-Process 是 2026-12-22 寫 mutant 時用 powershell -Command
    包起來等背景程序，原本的清單沒擋到
  - 只看 shell 的命令位置：grep、echo 的參數裡的 sleep 不擋；python -c 裡的 time.sleep 不在範圍
hook 本身出錯時放行：這個檢查只是擋下已知的錯，不能因為 hook 壞了讓工作做不了。
"""
import json
import re
import sys

AGENTS = ("fw-code-writer", "fw-test-writer", "fw-mutant-writer")
TOOLS = ("Bash", "PowerShell")
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n]")
LEADING_KEYWORD = re.compile(r"^(?:do|then|else|\{|\(|!)\s+")
# 從 Bash 用 powershell -Command "..." 包起來時，要看引號裡的第一個字
SHELL_WRAPPER = re.compile(r"""^(?:powershell|pwsh)(?:\.exe)?\s.*?(?<=\s)-(?:command|c)\s+["']?""", re.IGNORECASE)
POLLING_COMMANDS = ("sleep", "start-sleep", "until", "wait-process")


def first_word(segment):
    """-> 命令片段的第一個字（小寫）；去掉開頭的 do、then 等關鍵字與 powershell -Command。"""
    text = segment.strip()
    while True:
        stripped = SHELL_WRAPPER.sub("", LEADING_KEYWORD.sub("", text, count=1), count=1)
        if stripped == text:
            break
        text = stripped.strip()
    words = text.split(None, 1)
    return words[0].lower() if words else ""


def find_polling(command):
    """-> 指令裡的輪詢片段（原文），沒有回空串列。"""
    return [segment.strip() for segment in SEGMENT_SPLIT.split(command)
            if first_word(segment) in POLLING_COMMANDS]


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") not in TOOLS or hook_input.get("agent_type") not in AGENTS:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    found = find_polling(tool_input["command"])
    if not found:
        return None
    return (
        f"指令用了輪詢：{'；'.join(found)}。不用 sleep、until、Wait-Process 輪詢：建置與測試在前景執行，"
        "Bash 的 timeout 設 600000；超過前景時間被轉到背景時，等完成通知再讀輸出，不輪詢。"
        "（agents/fw-code-writer.md、fw-test-writer.md、fw-mutant-writer.md）"
    )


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
