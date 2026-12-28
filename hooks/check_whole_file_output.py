"""PreToolUse hook（matcher Bash|PowerShell|Read）：不把整份大檔案印進對話。

掛在 agents/fw-mutant-writer.md 的 frontmatter，只在這個 subagent 執行時觸發，不寫進 settings.json：
掛在那裡時，每個對話的每次 Read 都要多等一個行程。

依據：fw-mutant-writer 一次印出太多內容記錄過 12 次（log_failure.py 的 too-much-output），方案都是
紀錄與規則文字，照 errors-once 升級成 hook（使用者 2026-12-28 同意）。mutant 的 json、--reach 的
輸出常超過 5 萬個字元，之後每一輪都重送。

規則：
  - cat、type、gc、Get-Content 印出的檔案，同一個指令合計超過 MAX_CHARS 個字元時擋下（結束碼 2）
  - Read 超過 MAX_CHARS 個字元的檔案而沒帶 limit 時擋下
  - 接管線、導到檔案、只取前後幾行（-TotalCount、-Head、-Tail）時放行
  - 路徑含變數、檔案不存在時判斷不了，放行
擋不到的：python 腳本、grep、git diff 自己印出的大量內容，執行前看不出會印多少，靠定義檔的文字。
hook 本身出錯時放行。
"""
import json
import os
import re
import sys

from check_ctest_filter import SEPARATORS, SHELL_PIECE, WORD, program_name
from check_scratch_location import CD_COMMAND, to_native

SHELL_TOOLS = ("Bash", "PowerShell")
# Bash、PowerShell 的輸出超過 30000 個字元會被截斷（Claude Code 的工具說明），整份印出也看不完
MAX_CHARS = 30000
PRINTERS = ("cat", "type", "gc", "get-content")
PARTIAL_OPTIONS = ("-totalcount", "-head", "-first", "-tail", "-last")
QUOTED = re.compile(r""""[^"]*"|'[^']*'""")
ERROR_REDIRECT = re.compile(r"2>(?:&1|\s*\S+)")
ADVICE = ("mutant 的 json 用 python 依檔案或函式篩選後，只印 id、find、replace 與 kills 的數量；"
          "--reach 的輸出只取這次的 mutant 的區塊，每行接 cut -c1-300；其他檔案用 Grep 找到位置，"
          "再用 Read 的 offset、limit 讀那一段")


def split_with_separator(command):
    """-> [(指令片段, 後面的分隔符號)]，最後一段的分隔符號是空字串。"""
    pieces = [""]
    separators = []
    for piece in SHELL_PIECE.findall(command):
        if piece in SEPARATORS:
            separators.append(piece)
            pieces.append("")
        else:
            pieces[-1] += piece
    return list(zip(pieces, separators + [""]))


def printed_paths(segment):
    """-> 這個片段整份印到畫面的檔案路徑。"""
    words = WORD.findall(ERROR_REDIRECT.sub(" ", segment))
    if not words or program_name(words[0]) not in PRINTERS or ">" in QUOTED.sub("", ERROR_REDIRECT.sub(" ", segment)):
        return []
    if any(word.lower() in PARTIAL_OPTIONS for word in words):
        return []
    return [word.strip("\"'") for word in words[1:] if not word.startswith("-")]


def length_of(path):
    """-> 檔案的字元數，讀不到或不是文字檔時回 0。"""
    if path is None or not os.path.isfile(path):
        return 0
    try:
        with open(path, encoding="utf-8") as handle:
            return len(handle.read())
    except (OSError, UnicodeDecodeError):
        return 0


def files_printed_by(command, base):
    """-> 指令整份印出的檔案的絕對路徑。"""
    paths = []
    for segment, separator in split_with_separator(command):
        cd = CD_COMMAND.match(segment)
        if cd:
            base = to_native(cd.group(1).strip("\"'"), base)
        elif separator != "|":
            paths += [to_native(path, base) for path in printed_paths(segment)]
    return paths


def files_shown(hook_input):
    """-> 這次工具呼叫整份放進對話的檔案。"""
    tool_input = hook_input["tool_input"]
    cwd = hook_input.get("cwd")
    base = to_native(cwd, os.getcwd()) if isinstance(cwd, str) else None
    if hook_input.get("tool_name") == "Read" and tool_input.get("limit") is None:
        return [to_native(tool_input["file_path"], base)]
    if hook_input.get("tool_name") in SHELL_TOOLS:
        return files_printed_by(tool_input["command"], base)
    return []


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    lengths = [(path, length_of(path)) for path in files_shown(hook_input)]
    total = sum(length for _, length in lengths)
    if total <= MAX_CHARS:
        return None
    names = "、".join(os.path.basename(path) for path, length in lengths if length)
    return f"整份印出 {names} 共 {total} 個字元，超過 {MAX_CHARS}。{ADVICE}"


def main():
    try:
        message = decide(json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace")))
    except Exception:
        return 0
    if message is None:
        return 0
    sys.stderr.buffer.write(message.encode("utf-8"))
    return 2


if __name__ == "__main__":
    sys.exit(main())
