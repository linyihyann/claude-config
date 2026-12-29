"""PreToolUse hook（matcher Agent）：交派 fw-* subagent 之前，確認這次對話讀過交派規則。

交派規則（prompt 要寫什麼、情境清單、預熱的時機）放在 references/subagent-dispatch.md，不在 rules/：
rules/ 會載入每個對話與每個 subagent，而這份只有主對話交派時用得到。移出後不會自動出現在對話裡，
所以由這個 hook 確認讀過，不靠記得。

規則：
  - 只管 subagent_type 是 fw-* 的 Agent 呼叫，其他放行
  - 主對話要有一次用 Read 讀整份的紀錄（帶 limit 或 offset 的不算）；沒有就擋下（結束碼 2）
  - 壓縮之後，之前讀的內容只剩摘要，所以只算最後一次壓縮之後的紀錄
hook 本身出錯時放行：這個檢查只是提醒，不能因為 hook 壞了讓工作做不了。
"""
import json
import sys

DISPATCH_TOOL = "Agent"
FIRMWARE_AGENT_PREFIX = "fw-"
RULES_FILE_NAME = "subagent-dispatch.md"
RULES_PATH_SUFFIX = "/references/" + RULES_FILE_NAME
COMPACT_SUBTYPE = "compact_boundary"
PARTIAL_READ_KEYS = ("limit", "offset")
EXIT_ALLOW = 0
EXIT_BLOCK = 2
MESSAGE = (
    "這次對話（最後一次壓縮之後）還沒有讀過交派規則。"
    "先用 Read 讀整份 D:/claude-config/references/subagent-dispatch.md，"
    "照裡面的要求補齊 prompt，再重新交派。"
)


def reads_whole_rules(record):
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if record.get("type") != "assistant" or not isinstance(content, list):
        return False
    for part in content:
        if not isinstance(part, dict) or part.get("type") != "tool_use" or part.get("name") != "Read":
            continue
        tool_input = part.get("input") or {}
        path = str(tool_input.get("file_path", "")).replace("\\", "/").lower()
        is_partial = any(tool_input.get(key) for key in PARTIAL_READ_KEYS)
        if path.endswith(RULES_PATH_SUFFIX) and not is_partial:
            return True
    return False


def has_read_rules(transcript_path):
    has_read = False
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            # transcript 可能有數十 MB，先用字串略過無關的行，再解析
            if COMPACT_SUBTYPE not in line and RULES_FILE_NAME not in line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if record.get("subtype") == COMPACT_SUBTYPE:
                has_read = False
            elif reads_whole_rules(record):
                has_read = True
    return has_read


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") != DISPATCH_TOOL:
        return None
    subagent_type = str((hook_input.get("tool_input") or {}).get("subagent_type", ""))
    if not subagent_type.startswith(FIRMWARE_AGENT_PREFIX):
        return None
    return None if has_read_rules(hook_input["transcript_path"]) else MESSAGE


def main():
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        message = decide(json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace")))
    except Exception:
        return EXIT_ALLOW
    if message is None:
        return EXIT_ALLOW
    print(message, file=sys.stderr)
    return EXIT_BLOCK


if __name__ == "__main__":
    sys.exit(main())
