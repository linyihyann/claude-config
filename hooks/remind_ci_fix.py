"""PostToolUse hook：開出 MR 或設定自動合併之後，提醒載入 ci-fix 並啟動監看。

rules/auto-commit-push-mr.md 規定開 MR 後要啟動 ci-fix，只靠規則文字會被漏掉；
這個 hook 在指令成功後把提醒放進對話。hook 不能代替 Claude 啟動輪詢，只負責提醒。
符合下面任一條才提醒：
  - glab mr create 成功（輸出有 merge_requests/<數字>）
  - 用 API 建立 MR（POST .../merge_requests）成功
  - 設定 pipeline 通過後自動合併（merge_when_pipeline_succeeds=true）成功
hook 本身出錯時一律放行。
"""
import json
import re
import sys

MR_CREATE_COMMAND = re.compile(r"glab\s+mr\s+create\b")
API_CREATE_COMMAND = re.compile(r"-X\s+POST\s+\S*merge_requests[\"']?(\s|$)")
AUTO_MERGE_COMMAND = re.compile(r"merge_when_pipeline_succeeds=true")
MR_URL_IN_OUTPUT = re.compile(r"merge_requests/\d+")
AUTO_MERGE_IN_OUTPUT = re.compile(r"\"merge_when_pipeline_succeeds\"\s*:\s*true")
REMINDER = (
    "剛開出 MR 或設定了自動合併。照 rules/auto-commit-push-mr.md：現在用 Skill 載入 ci-fix，"
    "用 run_in_background 啟動 wait_pipeline.py 監看這個 MR 的 pipeline（repo 沒有 CI 就不用監看）。"
    "起點是不自動合併時（審查留下人工項目），ci-fix 只回報、不合併。"
)


def command_text(payload):
    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict):
        return str(tool_input.get("command", ""))
    return ""


def output_text(payload):
    return json.dumps(payload.get("tool_response", ""), ensure_ascii=False)


def should_remind(command, output):
    if MR_CREATE_COMMAND.search(command) or API_CREATE_COMMAND.search(command):
        return bool(MR_URL_IN_OUTPUT.search(output))
    if AUTO_MERGE_COMMAND.search(command):
        return bool(AUTO_MERGE_IN_OUTPUT.search(output.replace('\\"', '"')))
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
