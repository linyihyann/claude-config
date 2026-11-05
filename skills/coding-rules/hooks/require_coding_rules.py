"""PreToolUse hook：用 Edit／Write 改 .c／.h 之前，確認這次對話已經載入個人 skill coding-rules。

規則放在 skill 裡，要載入才會出現在對話中；這個 hook 讓「改 C 程式之前規則已經載入」
不必靠記得。hook 本身出錯時一律放行，檢查失敗不應該擋住工作。
"""
import json
import re
import sys

SKILL_DIR_NAME = "coding-rules"
# 個人 skill（~/.claude/skills/）在 Skill 工具與斜線指令裡的名稱就是目錄名稱
SKILL_NAME = SKILL_DIR_NAME
SKILL_TOOL_NAME = "Skill"
SLASH_COMMAND_TAG = "<command-name>/" + SKILL_NAME + "</command-name>"
# Claude Code 把 skill 內容放進對話時，第一行是這個開頭加上 skill 的目錄
SKILL_CONTENT_HEADER = "Base directory for this skill:"
GUARDED_EXTENSIONS = (".c", ".h")
PATH_SEPARATORS = "\\/"
PATH_SEPARATOR_PATTERN = re.compile(r"[\\/]")
HOOK_EVENT_NAME = "PreToolUse"
PERMISSION_DENY = "deny"
DENY_REASON = (
    "這次對話還沒有載入 " + SKILL_NAME + " skill。"
    "先用 Skill 工具載入 " + SKILL_NAME + "，照裡面的規則確認這次的修改，再重新執行這個編輯。"
)


def is_guarded_file(file_path):
    return file_path.lower().endswith(GUARDED_EXTENSIONS)


def dict_parts(content):
    if not isinstance(content, list):
        return []
    return [part for part in content if isinstance(part, dict)]


def is_skill_tool_use(part):
    if part.get("type") != "tool_use":
        return False
    if part.get("name") != SKILL_TOOL_NAME:
        return False
    tool_input = part.get("input")
    if not isinstance(tool_input, dict):
        return False
    return tool_input.get("skill") == SKILL_NAME


def is_skill_content(part):
    if part.get("type") != "text":
        return False
    first_line = part.get("text", "").split("\n", 1)[0].strip()
    if not first_line.startswith(SKILL_CONTENT_HEADER):
        return False
    skill_dir = first_line[len(SKILL_CONTENT_HEADER):].strip().rstrip(PATH_SEPARATORS)
    return PATH_SEPARATOR_PATTERN.split(skill_dir)[-1] == SKILL_DIR_NAME


def record_loads_skill(record):
    message = record.get("message")
    if not isinstance(message, dict):
        return False
    content = message.get("content")
    record_type = record.get("type")
    if record_type == "assistant":
        return any(is_skill_tool_use(part) for part in dict_parts(content))
    if record_type != "user":
        return False
    if isinstance(content, str):
        return SLASH_COMMAND_TAG in content
    if not record.get("isMeta"):
        return False
    return any(is_skill_content(part) for part in dict_parts(content))


def transcript_loads_skill(transcript_path):
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            # 三種載入紀錄（Skill 工具、斜線指令、skill 內容的目錄）都含有 skill 的目錄名稱，先用它略過無關的行
            if SKILL_DIR_NAME not in line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict) and record_loads_skill(record):
                return True
    return False


def edit_needs_skill_load(hook_input):
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict):
        return False
    file_path = tool_input.get("file_path")
    if not isinstance(file_path, str):
        return False
    if not is_guarded_file(file_path):
        return False
    transcript_path = hook_input.get("transcript_path")
    if not isinstance(transcript_path, str):
        return False
    return not transcript_loads_skill(transcript_path)


def read_hook_input():
    # stdin 是 UTF-8；Windows 預設用系統編碼解讀，Write 的內容有中文時會解不開
    raw_input = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    return json.loads(raw_input)


def main():
    try:
        hook_input = read_hook_input()
        must_load_skill_first = isinstance(hook_input, dict) and edit_needs_skill_load(hook_input)
    except Exception:
        # 檢查本身出錯時放行：hook 的問題不應該擋住工作
        return
    if not must_load_skill_first:
        return
    decision = {
        "hookSpecificOutput": {
            "hookEventName": HOOK_EVENT_NAME,
            "permissionDecision": PERMISSION_DENY,
            "permissionDecisionReason": DENY_REASON,
        }
    }
    # ensure_ascii：Windows 的 stdout 預設不是 UTF-8，直接輸出中文會變亂碼或丟例外
    sys.stdout.write(json.dumps(decision, ensure_ascii=True))


if __name__ == "__main__":
    main()
