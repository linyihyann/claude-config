"""PostToolUse hook：開出 MR 之後，提醒載入 ci-fix 並啟動監看。

rules/auto-commit-push-mr.md 規定開 MR 後要啟動 ci-fix，只靠規則文字會被漏掉；
這個 hook 在指令成功後把提醒放進對話。hook 不能代替 Claude 啟動輪詢，只負責提醒。
符合下面任一條才提醒：
  - glab mr create 成功（輸出有 merge_requests/<數字>）
  - 用 API 建立 MR（POST .../merge_requests）成功
  - skills/open-mr/open_mr.py create 成功（它印出的 web_url 有 merge_requests/<數字>）
hook 本身出錯時一律放行。
"""
import json
import re
import sys

MR_CREATE_COMMAND = re.compile(r"glab\s+mr\s+create\b")
API_CREATE_COMMAND = re.compile(r"-X\s+POST\s+\S*merge_requests[\"']?(\s|$)")
OPEN_MR_COMMAND = re.compile(r"open_mr\.py[\"']?\s+create\b")
MR_URL_IN_OUTPUT = re.compile(r"merge_requests/\d+")
REMINDER = (
    "剛開出 MR。照 rules/auto-commit-push-mr.md：現在用 Skill 載入 ci-fix，"
    "用 run_in_background 啟動 wait_pipeline.py 監看這個 MR 的 pipeline，"
    "全部通過再合併（repo 沒有 CI 就直接合併）。"
    "審查留下人工項目時，ci-fix 通過後只回報、不合併。"
    "這個分支有審查回報時，再核對：MR 描述「建議修正」表的處理欄每一項都寫了「已修正」「另開 #N」或「不修：原因」，"
    "寫另開的 issue 都已開出（照 skills/fw-review/after-review.md 第 7 步，只有後果重要、"
    "又不屬於這次範圍的才開）；缺的現在開，再更新 MR 描述，不用新 commit。"
)


def command_text(payload):
    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict):
        return str(tool_input.get("command", ""))
    return ""


def output_text(payload):
    return json.dumps(payload.get("tool_response", ""), ensure_ascii=False)


def should_remind(command, output):
    if (MR_CREATE_COMMAND.search(command) or API_CREATE_COMMAND.search(command)
            or OPEN_MR_COMMAND.search(command)):
        return bool(MR_URL_IN_OUTPUT.search(output))
    return False


def main():
    try:
        payload = json.load(sys.stdin)
        if payload.get("tool_name") not in ("Bash", "PowerShell"):
            return 0
        if not should_remind(command_text(payload), output_text(payload)):
            return 0
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": REMINDER,
            }
        }, ensure_ascii=False))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
