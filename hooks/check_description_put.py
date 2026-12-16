"""PreToolUse hook（matcher Bash|PowerShell）：改 issue／MR 內文要走 tools/put_description.py。

依據：2026-12-16 bootloader #35 的內文被 glab PUT 清空（描述檔 0 byte 照樣 PUT）。
記憶裡的提醒只在一個專案的對話載入，規則文字也擋不住忘了執行（errors-once.md），所以用 hook。

擋下的指令（逐段判斷，段落以 && || ; | 換行分開）：
  - `glab api` 對 issues/<iid> 或 merge_requests/<iid>（路徑到 iid 結束，不含 /merge、/notes）
    帶 description 欄位，或用 PUT／PATCH 搭配 --input
  - `glab issue update`、`glab mr update` 帶 --description／-d
放行：合併（/merge）、留言（/notes）、關閉與改 label（沒有 description）、開新的 issue／MR
（路徑沒有 iid，內文由 open_mr.py 檢查）、tools/put_description.py 本身。
hook 本身出錯時放行：這個檢查只擋已知的錯，不能因為 hook 壞了讓工作做不了。
"""
import json
import re
import sys

TOOLS = ("Bash", "PowerShell")
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n]")
GLAB_API = re.compile(r"(?:^|[\s/\\])glab(?:\.exe)?\s+api\b")
ITEM_PATH = re.compile(r"""projects/[^\s"']+/(?:issues|merge_requests)/\d+(?=["']?(?:\s|$|\?))""")
DESCRIPTION_FIELD = re.compile(r"""(?:-f|-F|--field|--raw-field)\s*["']?description=""")
WRITE_METHOD = re.compile(r"(?:-X|--method)\s*=?\s*(?:PUT|PATCH)\b", re.IGNORECASE)
INPUT_FLAG = re.compile(r"(?:^|\s)--input\b")
GLAB_UPDATE = re.compile(r"(?:^|[\s/\\])glab(?:\.exe)?\s+(?:issue|mr)\s+update\b")
DESCRIPTION_FLAG = re.compile(r"(?:^|\s)(?:--description|-d)(?:[=\s]|$)")

MESSAGE = (
    "改 issue／MR 內文不直接用 glab：python D:/claude-config/tools/put_description.py "
    "<專案 id> <issues|merge_requests> <iid> <UTF-8 描述檔>。"
    "它拒絕空檔與大幅變短的內文、PUT 前備份原內文、PUT 後讀回比對"
    "（2026-12-16 #35 內文被空檔清空，GitLab 14.6 沒有內文版本可以還原）。"
)


def risky(segment):
    if GLAB_API.search(segment) and ITEM_PATH.search(segment):
        if DESCRIPTION_FIELD.search(segment):
            return True
        return bool(WRITE_METHOD.search(segment) and INPUT_FLAG.search(segment))
    return bool(GLAB_UPDATE.search(segment) and DESCRIPTION_FLAG.search(segment))


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") not in TOOLS:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    if any(risky(segment) for segment in SEGMENT_SPLIT.split(tool_input["command"])):
        return MESSAGE
    return None


def main():
    try:
        message = decide(json.load(sys.stdin))
    except Exception:  # noqa: BLE001
        return 0
    if message is None:
        return 0
    print(message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
