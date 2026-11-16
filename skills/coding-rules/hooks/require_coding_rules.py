"""PreToolUse hook：用 Edit／Write 寫檔之前，確認這次對話已經載入該類檔案規定的個人 skill。

- .c／.h：coding-rules、tdd（fw-code-writer 只要 coding-rules）
- 給人看的 .md 文件：humanizer-zh-tw

規則放在 skill 裡，要載入才會出現在對話中；這個 hook 讓「寫之前規則已經載入」
不必靠記得。hook 本身出錯時一律放行，檢查失敗不應該擋住工作。
"""
import json
import os
import re
import sys

# 個人 skill（~/.claude/skills/）在 Skill 工具與斜線指令裡的名稱就是目錄名稱
# tdd：使用者 2026-11-06 要求「讓 tdd skill 在每次 coding 前都執行」
CODE_SKILLS = ("coding-rules", "tdd")
# fw-code-writer 只改正式程式、不寫測試，tdd 的內容用不到；它要遵守的「只寫到測試通過」寫在定義檔
# （使用者 2026-11-16 同意）。agent_type 是 Claude Code 給 subagent 的 hook 輸入欄位
CODE_SKILLS_BY_AGENT = {"fw-code-writer": ("coding-rules",)}
# 使用者 2026-11-16 要求「以後製作文件都要跑 humanizer-zh-tw」
DOC_SKILLS = ("humanizer-zh-tw",)
DOC_EXTENSION = ".md"
# 寫給 Claude 讀的 .md 不算文件（使用者 2026-11-16 選定的範圍）：潤飾成給人讀的語氣會拿掉 Claude 需要的細節
AGENT_FILE_NAMES = ("claude.md", "agents.md", "skill.md")
AGENT_DIR_MARKERS = (
    "d:/handoff/",
    "/.claude/",
    "d:/claude-config/memory/",
    "d:/claude-config/skills/",
    "d:/claude-config/rules/",
    "d:/claude-config/references/",
    "d:/claude-config/agents/",
)
SKILL_TOOL_NAME = "Skill"
SLASH_COMMAND_TAG_FMT = "<command-name>/{}</command-name>"
# Claude Code 把 skill 內容放進對話時，第一行是這個開頭加上 skill 的目錄
SKILL_CONTENT_HEADER = "Base directory for this skill:"
GUARDED_EXTENSIONS = (".c", ".h")
PATH_SEPARATORS = "\\/"
PATH_SEPARATOR_PATTERN = re.compile(r"[\\/]")
# subagent 的 transcript 在 <主 transcript 去掉 .jsonl>/subagents/agent-<agent_id>.jsonl（Claude Code 的目錄配置）
SUBAGENT_DIR_NAME = "subagents"
SUBAGENT_FILE_FMT = "agent-{}.jsonl"
HOOK_EVENT_NAME = "PreToolUse"
PERMISSION_DENY = "deny"


def deny_reason(missing_skills):
    names = "、".join(missing_skills)
    return (
        "這次對話還沒有載入 " + names + " skill。"
        "先用 Skill 工具載入 " + names + "，照裡面的規則確認這次的修改，再重新執行這個編輯。"
    )


def is_human_doc(file_path):
    normalized = file_path.replace("\\", "/").lower()
    if not normalized.endswith(DOC_EXTENSION):
        return False
    if os.path.basename(normalized) in AGENT_FILE_NAMES:
        return False
    return not any(marker in normalized for marker in AGENT_DIR_MARKERS)


def skills_required_for(file_path, agent_type):
    if file_path.lower().endswith(GUARDED_EXTENSIONS):
        return CODE_SKILLS_BY_AGENT.get(agent_type, CODE_SKILLS)
    if is_human_doc(file_path):
        return DOC_SKILLS
    return ()


def dict_parts(content):
    if not isinstance(content, list):
        return []
    return [part for part in content if isinstance(part, dict)]


def skill_of_tool_use(part):
    if part.get("type") != "tool_use":
        return None
    if part.get("name") != SKILL_TOOL_NAME:
        return None
    tool_input = part.get("input")
    if not isinstance(tool_input, dict):
        return None
    return tool_input.get("skill")


def skill_of_content(part):
    if part.get("type") != "text":
        return None
    first_line = part.get("text", "").split("\n", 1)[0].strip()
    if not first_line.startswith(SKILL_CONTENT_HEADER):
        return None
    skill_dir = first_line[len(SKILL_CONTENT_HEADER):].strip().rstrip(PATH_SEPARATORS)
    return PATH_SEPARATOR_PATTERN.split(skill_dir)[-1]


def skills_in_slash_command(content, required_skills):
    return {name for name in required_skills if SLASH_COMMAND_TAG_FMT.format(name) in content}


def skills_loaded_by_record(record, required_skills):
    message = record.get("message")
    if not isinstance(message, dict):
        return set()
    content = message.get("content")
    record_type = record.get("type")
    if record_type == "assistant":
        return {skill_of_tool_use(part) for part in dict_parts(content)}
    if record_type != "user":
        return set()
    if isinstance(content, str):
        return skills_in_slash_command(content, required_skills)
    if not record.get("isMeta"):
        return set()
    return {skill_of_content(part) for part in dict_parts(content)}


def missing_skills_in_transcript(transcript_path, required_skills):
    missing = set(required_skills)
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            # 三種載入紀錄（Skill 工具、斜線指令、skill 內容的目錄）都含有 skill 的目錄名稱，先用它略過無關的行
            if not any(name in line for name in missing):
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                missing -= skills_loaded_by_record(record, required_skills)
            if not missing:
                break
    return [name for name in required_skills if name in missing]


def subagent_transcript_path(transcript_path, agent_id):
    session_dir = os.path.splitext(transcript_path)[0]
    return os.path.join(session_dir, SUBAGENT_DIR_NAME, SUBAGENT_FILE_FMT.format(agent_id))


def transcript_of_caller(hook_input):
    """回傳執行這次編輯的對話的 transcript：subagent 看不到主對話載入的 skill，要看它自己的紀錄。"""
    transcript_path = hook_input.get("transcript_path")
    if not isinstance(transcript_path, str):
        return None
    agent_id = hook_input.get("agent_id")
    if not isinstance(agent_id, str):
        return transcript_path
    if os.path.basename(transcript_path) == SUBAGENT_FILE_FMT.format(agent_id):
        return transcript_path
    subagent_path = subagent_transcript_path(transcript_path, agent_id)
    if os.path.isfile(subagent_path):
        return subagent_path
    # 目錄配置不是 Claude Code 規定的介面，改版後可能找不到檔案；找不到時檢查 transcript_path，
    # 不因為讀檔失敗而放行，至少保住「沒有任何紀錄載入過就擋下」
    return transcript_path


def skills_to_load_before_edit(hook_input):
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict):
        return []
    file_path = tool_input.get("file_path")
    if not isinstance(file_path, str):
        return []
    required_skills = skills_required_for(file_path, hook_input.get("agent_type"))
    if not required_skills:
        return []
    transcript_path = transcript_of_caller(hook_input)
    if transcript_path is None:
        return []
    return missing_skills_in_transcript(transcript_path, required_skills)


def read_hook_input():
    # stdin 是 UTF-8；Windows 預設用系統編碼解讀，Write 的內容有中文時會解不開
    raw_input = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    return json.loads(raw_input)


def main():
    try:
        hook_input = read_hook_input()
        missing_skills = skills_to_load_before_edit(hook_input) if isinstance(hook_input, dict) else []
    except Exception:
        # 檢查本身出錯時放行：hook 的問題不應該擋住工作
        return
    if not missing_skills:
        return
    decision = {
        "hookSpecificOutput": {
            "hookEventName": HOOK_EVENT_NAME,
            "permissionDecision": PERMISSION_DENY,
            "permissionDecisionReason": deny_reason(missing_skills),
        }
    }
    # ensure_ascii：Windows 的 stdout 預設不是 UTF-8，直接輸出中文會變亂碼或丟例外
    sys.stdout.write(json.dumps(decision, ensure_ascii=True))


if __name__ == "__main__":
    main()
