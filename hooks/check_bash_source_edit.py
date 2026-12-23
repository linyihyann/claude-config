"""PreToolUse hook（matcher Bash|PowerShell）：韌體 subagent 不用 Bash／PowerShell 改 .c／.h。

依據：rules/coding-rules-skill.md「改 .c／.h 一律用 Edit／Write，不用 Bash（sed、腳本）改」。
require_coding_rules.py 只在 Edit／Write 之前檢查有沒有載入 coding-rules、tdd 和該檔案種類的那一份，
用 Bash 改檔會繞過它（使用者 2026-12-17 決定擴充）。

規則：
  - 只管 agent_type 是 fw-code-writer、fw-test-writer、fw-mutant-writer、fw-reviewer 的 Bash、PowerShell；
    主對話與其他 subagent 放行
  - 擋下明確的寫檔寫法，目標是 .c／.h（副檔名要剛好是 c 或 h，.cpp、.hex 不算）：
    sed／perl 的就地修改（-i）、重新導向（>、>>）、tee，PowerShell 的 Set-Content、Add-Content、
    Out-File、Tee-Object、[IO.File]::Write*
  - 目標在 scratchpad 底下時放行（暫存的探測程式、紅燈用的墊片不是 repo 的程式）；同一個指令裡先指定的
    變數（S=...、$s = ...）與 `cd <路徑>` 會代進去再判斷，變數不知道內容時照樣擋下
  - 只涵蓋上面這些寫法：用 python、awk 等程式在指令裡自己寫檔的情況，無法逐一列舉，這個 hook 不處理，
    由審查看 diff
hook 本身出錯時放行：這個檢查只是擋下已知的繞路，不能因為 hook 壞了讓工作做不了。
"""
import json
import os
import re
import sys

from check_scratch_location import CD_COMMAND

AGENTS = ("fw-code-writer", "fw-test-writer", "fw-mutant-writer", "fw-reviewer")
TOOLS = ("Bash", "PowerShell")
BLOCK_EXIT = 2
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n]")
# 檔名剛好以 .c 或 .h 結尾：後面接引號、空白、指令分隔字元或字串結尾
SOURCE_TOKEN = re.compile(r"""([^\s"'<>|;&()=]+\.[ch])(?=["'\s;&|)]|$)""", re.IGNORECASE)
SED_IN_PLACE = re.compile(r"\bsed\b[^|;&\n]*?\s-[a-zA-Z]*i")
PERL_IN_PLACE = re.compile(r"\bperl\b[^|;&\n]*?\s-[a-zA-Z]*i")
# > 與 >>：前面不是數字（2>&1）或 &，後面不是 &；目標可加引號（路徑含空白）
REDIRECT = re.compile(r"""(?<![0-9&])>>?(?!&)\s*("[^"]+"|'[^']+'|[^\s;&|]+)""")
TEE_COMMAND = re.compile(r"\btee\b", re.IGNORECASE)
POWERSHELL_WRITERS = re.compile(
    r"\b(Set-Content|Add-Content|Out-File|Tee-Object)\b|\[(?:System\.)?IO\.File\]::Write", re.IGNORECASE)
SCRATCHPAD_PARTS = ("scratchpad", "claude")


# S=路徑（bash，可加 export）或 $s = 路徑（PowerShell），整段只有這個指定
ASSIGNMENT = re.compile(r"""^\s*(?:export\s+|\$)?([A-Za-z_]\w*)\s*=\s*("[^"]*"|'[^']*'|\S+)\s*$""")
VARIABLE = re.compile(r"\$\{(\w+)\}|\$(\w+)")
ABSOLUTE = re.compile(r"^(?:[A-Za-z]:)?[\\/]")


def in_scratchpad(path, directory=""):
    if directory and not ABSOLUTE.match(path) and "$" not in path:
        path = directory + "/" + path
    parts = [part.lower() for part in re.split(r"[\\/]", os.path.normpath(path))]
    return all(mark in parts for mark in SCRATCHPAD_PARTS)


def fill_variables(text, variables):
    """-> 把知道內容的變數代進去；不知道的保留原文。"""
    return VARIABLE.sub(lambda found: variables.get(found.group(1) or found.group(2), found.group(0)), text)


def source_targets(text, directory):
    return [token for token in SOURCE_TOKEN.findall(text) if not in_scratchpad(token, directory)]


def written_sources(segment, directory=""):
    """-> 這一段指令寫入的 .c／.h 路徑（原文）。"""
    found = []
    for redirect in REDIRECT.finditer(segment):
        found += source_targets(redirect.group(1).strip("\"'"), directory)
    if SED_IN_PLACE.search(segment) or PERL_IN_PLACE.search(segment):
        found += source_targets(segment, directory)
    if TEE_COMMAND.search(segment) or POWERSHELL_WRITERS.search(segment):
        found += source_targets(segment, directory)
    return found


def find_violations(command):
    found = []
    variables = {}
    directory = ""
    for raw_segment in SEGMENT_SPLIT.split(command):
        segment = fill_variables(raw_segment, variables)
        assignment = ASSIGNMENT.match(raw_segment)
        if assignment:
            variables[assignment.group(1)] = fill_variables(assignment.group(2).strip("\"'"), variables)
            continue
        cd = CD_COMMAND.match(segment)
        if cd:
            target = cd.group(1).strip("\"'")
            directory = target if ABSOLUTE.match(target) else directory + "/" + target
            continue
        found += written_sources(segment, directory)
    return sorted(set(found))


def decide(hook_input):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") not in TOOLS or hook_input.get("agent_type") not in AGENTS:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    violations = find_violations(tool_input["command"])
    if not violations:
        return None
    return (
        f"指令用 Bash／PowerShell 寫 {', '.join(violations)}。"
        "改 .c／.h 一律用 Edit／Write：Edit／Write 之前的 hook 才會檢查有沒有載入 coding-rules、tdd 和該檔案種類的規則，"
        "用 sed、重新導向會繞過它。改用 Edit／Write 重新執行。（rules/coding-rules-skill.md）"
    )


def main():
    try:
        message = decide(json.load(sys.stdin))
    except Exception:
        return 0
    if message is None:
        return 0
    print(message, file=sys.stderr)
    return BLOCK_EXIT


if __name__ == "__main__":
    sys.exit(main())
