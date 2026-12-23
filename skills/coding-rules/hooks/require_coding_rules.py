"""PreToolUse hook：用 Edit／Write 寫檔之前，確認這次對話已經載入該類檔案規定的個人 skill。

- .c／.h：coding-rules、tdd，再加 coding-rules-production（正式程式）或 coding-rules-test（測試程式）；
  兩者由 repo 的 .coding-rules.json 的 test_dirs 決定（fw-code-writer 不用 tdd）。
  scratchpad 底下的不檢查：暫時的墊片、改壞後驗證測試的複本不進 repo
- 給人看的 .md 文件：humanizer-zh-tw

規則放在 skill 裡，要載入才會出現在對話中；這個 hook 讓「寫之前規則已經載入」
不必靠記得。hook 本身出錯時一律放行，檢查失敗不應該擋住工作。
"""
import fnmatch
import json
import os
import re
import sys

# 個人 skill（~/.claude/skills/）在 Skill 工具與斜線指令裡的名稱就是目錄名稱
# tdd：使用者 2026-11-06 要求「讓 tdd skill 在每次 coding 前都執行」
SHARED_SKILL = "coding-rules"
PRODUCTION_SKILL = "coding-rules-production"
TEST_SKILL = "coding-rules-test"
TDD_SKILL = "tdd"
# 使用者 2026-11-18 要求把 coding-rules 分成寫正式程式與寫測試程式兩種
# 哪些檔案是測試由 repo 的 .coding-rules.json 的 test_dirs 宣告（glob，相對於 repo 根目錄，格式同 exclude、hal_dirs），
# 不從檔名或目錄名稱推測（rules/design-basis.md）
CODING_RULES_CONFIG_NAME = ".coding-rules.json"
TEST_DIRS_KEY = "test_dirs"
# 沒有 .coding-rules.json 的目錄，沒有任何地方宣告測試，一律當正式程式
# fw-code-writer 只改正式程式、不寫測試，tdd 的內容用不到；它要遵守的「只寫到測試通過」寫在定義檔
# （使用者 2026-11-16 同意）。agent_type 是 Claude Code 給 subagent 的 hook 輸入欄位
AGENTS_WITHOUT_TDD = ("fw-code-writer",)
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
SCRATCHPAD_PARTS = ("claude", "scratchpad")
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


class TestDirsUndeclared(Exception):
    """.coding-rules.json 存在，但沒有 test_dirs：無法判斷檔案是正式程式或測試。"""


def find_coding_rules_config(file_path):
    """從檔案所在的目錄往上找 .coding-rules.json，回傳（repo 根目錄, 設定）；找不到回傳 None。"""
    directory = os.path.dirname(os.path.abspath(file_path))
    while True:
        config_path = os.path.join(directory, CODING_RULES_CONFIG_NAME)
        if os.path.isfile(config_path):
            with open(config_path, encoding="utf-8") as config_file:
                return directory, json.load(config_file)
        parent = os.path.dirname(directory)
        if parent == directory:
            return None
        directory = parent


def is_test_file(file_path):
    found = find_coding_rules_config(file_path)
    if found is None:
        return False
    repo_root, config = found
    test_dirs = config.get(TEST_DIRS_KEY)
    if not isinstance(test_dirs, list):
        raise TestDirsUndeclared(file_path)
    relative_path = os.path.relpath(os.path.abspath(file_path), repo_root).replace("\\", "/")
    return any(fnmatch.fnmatchcase(relative_path, pattern) for pattern in test_dirs)


def code_skills_for(file_path, agent_type):
    role_skill = TEST_SKILL if is_test_file(file_path) else PRODUCTION_SKILL
    if agent_type in AGENTS_WITHOUT_TDD:
        return (SHARED_SKILL, role_skill)
    return (SHARED_SKILL, role_skill, TDD_SKILL)


def in_scratchpad(file_path):
    parts = PATH_SEPARATOR_PATTERN.split(os.path.normpath(file_path).lower())
    return all(part in parts for part in SCRATCHPAD_PARTS)


def skills_required_for(file_path, agent_type):
    if file_path.lower().endswith(GUARDED_EXTENSIONS):
        if in_scratchpad(file_path):
            return ()
        return code_skills_for(file_path, agent_type)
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


def undeclared_test_dirs_reason(file_path):
    return (
        CODING_RULES_CONFIG_NAME + " 沒有 " + TEST_DIRS_KEY + "，無法判斷 " + file_path + " 是正式程式或測試程式。"
        "先問使用者哪些目錄是測試程式（glob，相對於 repo 根目錄，格式同 hal_dirs；沒有測試目錄就寫 []），"
        "同意後寫進 " + CODING_RULES_CONFIG_NAME + " 的 " + TEST_DIRS_KEY + "，再重新執行這個編輯。"
    )


def deny_reason_for(hook_input):
    """回傳要擋下這次編輯的原因；放行回傳 None。hook 本身出錯時由 main 放行。"""
    if not isinstance(hook_input, dict):
        return None
    try:
        missing_skills = skills_to_load_before_edit(hook_input)
    except TestDirsUndeclared:
        return undeclared_test_dirs_reason(hook_input["tool_input"]["file_path"])
    return deny_reason(missing_skills) if missing_skills else None


def read_hook_input():
    # stdin 是 UTF-8；Windows 預設用系統編碼解讀，Write 的內容有中文時會解不開
    raw_input = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    return json.loads(raw_input)


def main():
    try:
        reason = deny_reason_for(read_hook_input())
    except Exception:
        # 檢查本身出錯時放行：hook 的問題不應該擋住工作
        return
    if reason is None:
        return
    decision = {
        "hookSpecificOutput": {
            "hookEventName": HOOK_EVENT_NAME,
            "permissionDecision": PERMISSION_DENY,
            "permissionDecisionReason": reason,
        }
    }
    # ensure_ascii：Windows 的 stdout 預設不是 UTF-8，直接輸出中文會變亂碼或丟例外
    sys.stdout.write(json.dumps(decision, ensure_ascii=True))


if __name__ == "__main__":
    main()
