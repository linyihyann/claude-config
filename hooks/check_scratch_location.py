"""PreToolUse hook（matcher Bash|PowerShell）：fw-code-writer 不把 scratch_* 暫存檔寫到 repo 與 scratchpad 以外。

依據：agents/fw-code-writer.md 第 4 條「暫存檔放 scratchpad，不寫到 repo 外的相對路徑」。
2026-12-07 統計 89 次紀錄，42 個指令把 scratch_*.log、scratch_done*.txt 寫在 D:/01. Project
（所有專案的上層資料夾，不是 repo）：不同 worktree 的工作會讀到彼此的檔案，也沒有人清。
規則文字已有仍發生（忘了執行），所以照 errors-once 改成 hook（firmware-workflow #39）。

規則：
  - 只管 agent_type 是 fw-code-writer 的 Bash、PowerShell；主對話與其他 subagent 放行
  - 指令裡檔名含 scratch_ 的路徑，解析出所在資料夾（相對路徑以 hook 的 cwd 為起點，
    並跟著指令裡的 `cd <路徑>` 走）；資料夾在 scratchpad 底下，或在任何 git 工作樹
    （祖先有 .git，含 repo 的 build 目錄）裡才放行，其他擋下（結束碼 2）
  - 路徑含變數（$S）、~ 或解析不了的 cd 目標時，判斷不了，放行
  - 只認 scratch_ 開頭的檔名：這是 subagent 實際用的寫法，其他名稱的暫存檔不在這個 hook 範圍
hook 本身出錯時放行：這個檢查只是擋下已知的錯，不能因為 hook 壞了讓工作做不了。
"""
import json
import os
import re
import sys

AGENT = "fw-code-writer"
TOOLS = ("Bash", "PowerShell")
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n]")
CD_COMMAND = re.compile(r"""^\s*(?:cd|Set-Location|sl)\s+(?:-Path\s+)?("[^"]*"|'[^']*'|\S+)\s*$""", re.IGNORECASE)
# 加引號的路徑（可含空白）或沒加引號、檔名含 scratch_ 的路徑
SCRATCH_PATH = re.compile(
    r"""["']([^"']*scratch_[^"']*)["']|([^\s"'<>|;&()=]*scratch_[\w.\-]+)"""
)
MSYS_DRIVE = re.compile(r"^/([a-zA-Z])(?:/|$)")


def to_native(path, base):
    """-> 絕對路徑；判斷不了（變數、~、這台電腦對不到的 POSIX 路徑）回 None。"""
    path = path.strip()
    if not path or any(mark in path for mark in ("$", "`", "~", "%")):
        return None
    msys = MSYS_DRIVE.match(path)
    if msys and os.name == "nt":
        path = msys.group(1).upper() + ":" + path[2:]
        if len(path) == 2:
            path += "/"
    elif os.name == "nt" and path.startswith("/"):
        return None
    if os.path.isabs(path):
        return os.path.normpath(path)
    if base is None:
        return None
    return os.path.normpath(os.path.join(base, path))


def in_scratchpad(directory):
    parts = [part.lower() for part in re.split(r"[\\/]", directory)]
    return "scratchpad" in parts and "claude" in parts


def in_git_tree(directory):
    current = directory
    while True:
        if os.path.exists(os.path.join(current, ".git")):
            return True
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent


def find_violations(command, cwd):
    """-> 指令裡寫到 scratchpad 與 git 工作樹以外的 scratch_ 路徑（原文）。"""
    base = to_native(cwd, os.getcwd()) if isinstance(cwd, str) else None
    violations = []
    for segment in SEGMENT_SPLIT.split(command):
        cd = CD_COMMAND.match(segment)
        if cd:
            base = to_native(cd.group(1).strip("\"'"), base)
            continue
        for found in SCRATCH_PATH.finditer(segment):
            raw = found.group(1) or found.group(2)
            target = to_native(raw, base)
            if target is None:
                continue
            directory = os.path.dirname(target)
            if not (in_scratchpad(directory) or in_git_tree(directory)):
                violations.append(raw)
    return violations


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") not in TOOLS or hook_input.get("agent_type") != AGENT:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    violations = find_violations(tool_input["command"], hook_input.get("cwd"))
    if not violations:
        return None
    return (
        f"暫存檔 {', '.join(violations)} 在 repo 與 scratchpad 以外。"
        "暫存檔（log、完成旗標）放進 scratchpad 目錄，檔名帶用途；"
        "不寫到所有專案的上層資料夾，不同 worktree 的工作會讀到彼此的檔案。"
        "（agents/fw-code-writer.md 第 4 條）"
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
