"""Stop hook：每一輪結束時，檢查最後一則回覆有沒有用中文。

回覆要用台灣繁體中文的規則（rules/reply-in-chinese.md）寫在對話裡，仍然一再被忘記；
這個 hook 讓檢查不必靠記得。判斷方式：去掉程式碼、網址、路徑之後，有英文字母卻沒有任何
中文字，就擋下並要求用中文重寫。只擋整則英文、不擋夾雜識別字的中文回覆，是使用者
2026-11-02 決定的門檻。分不出簡體與繁體。hook 本身出錯時一律放行。
"""
import json
import re
import sys

# 這些內容維持原文（rules/reply-in-chinese.md：程式碼、指令、檔名、識別字），不算進判斷
CODE_BLOCK_PATTERN = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_PATTERN = re.compile(r"`[^`\n]*`")
URL_PATTERN = re.compile(r"https?://\S+")
WINDOWS_PATH_PATTERN = re.compile(r"[A-Za-z]:[\\/]\S*")
POSIX_PATH_PATTERN = re.compile(r"(?<!\S)[~.]?/\S+")
EXCLUDED_PATTERNS = (
    CODE_BLOCK_PATTERN,
    INLINE_CODE_PATTERN,
    URL_PATTERN,
    WINDOWS_PATH_PATTERN,
    POSIX_PATH_PATTERN,
)
# Unicode 的 CJK 統一表意文字、擴充 A 區、相容表意文字
CJK_PATTERN = re.compile(r"[㐀-䶿一-鿿豈-﫿]")
LATIN_LETTER_PATTERN = re.compile(r"[A-Za-z]")
STOP_DECISION_BLOCK = "block"
BLOCK_REASON = (
    "這則回覆沒有用中文。照 rules/reply-in-chinese.md，用台灣繁體中文重寫這則回覆，"
    "內容不變；程式碼、指令、檔名、識別字維持原文。"
)


def text_parts(content):
    if isinstance(content, str):
        return [content]
    if not isinstance(content, list):
        return []
    return [
        part.get("text", "")
        for part in content
        if isinstance(part, dict) and part.get("type") == "text"
    ]


def read_records(transcript_path):
    records = []
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                records.append(record)
    return records


def last_reply_from_transcript(transcript_path):
    # 最後一則回覆是最後一筆 user 紀錄（使用者的訊息或工具結果）之後的 assistant 文字
    reply_parts = []
    for record in reversed(read_records(transcript_path)):
        record_type = record.get("type")
        if record_type == "user":
            break
        if record_type != "assistant":
            continue
        message = record.get("message")
        if isinstance(message, dict):
            reply_parts[:0] = text_parts(message.get("content"))
    return "\n".join(reply_parts)


def last_reply(hook_input):
    message = hook_input.get("last_assistant_message")
    if isinstance(message, str):
        return message
    transcript_path = hook_input.get("transcript_path")
    if not isinstance(transcript_path, str):
        return ""
    return last_reply_from_transcript(transcript_path)


def is_reply_without_chinese(reply):
    prose = reply
    for pattern in EXCLUDED_PATTERNS:
        prose = pattern.sub(" ", prose)
    if CJK_PATTERN.search(prose):
        return False
    return LATIN_LETTER_PATTERN.search(prose) is not None


def reply_needs_rewrite(hook_input):
    # 已經是被這個 hook 擋下後重寫的那一次：不再擋，避免一直重寫
    if hook_input.get("stop_hook_active"):
        return False
    return is_reply_without_chinese(last_reply(hook_input))


def read_hook_input():
    # stdin 是 UTF-8；Windows 預設用系統編碼解讀，回覆有中文時會解不開
    raw_input = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    return json.loads(raw_input)


def main():
    try:
        hook_input = read_hook_input()
        must_rewrite = isinstance(hook_input, dict) and reply_needs_rewrite(hook_input)
    except Exception:
        # 檢查本身出錯時放行：hook 的問題不應該擋住工作
        return
    if not must_rewrite:
        return
    decision = {"decision": STOP_DECISION_BLOCK, "reason": BLOCK_REASON}
    # ensure_ascii：Windows 的 stdout 預設不是 UTF-8，直接輸出中文會變亂碼或丟例外
    sys.stdout.write(json.dumps(decision, ensure_ascii=True))


if __name__ == "__main__":
    main()
