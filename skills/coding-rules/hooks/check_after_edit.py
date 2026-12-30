"""PostToolUse hook：用 Edit／Write 改 .c／.h 之後，檢查這次新加入的禁用函式，並排版這次改動的行。

禁用函式只比對這次加入的內容（Edit 的新舊字串、Write 的內容和 HEAD 版本），既有程式裡的不回報：
coding-rules 規定既有程式碼不整批改。repo 有 .coding-rules.json 時，只檢查它列出的韌體目錄（扣掉 exclude），
和 commit／push 前的檢查（tools/check_changes.py）範圍相同。排版只在專案有 .clang-format 時進行（--fallback-style=none），
專案在 .clang-format-ignore 列出的檔案不排，而且只排和 HEAD 不同的行，不動既有的程式。
改 tools/test/mutants/*.json 之後，檢查這個檔每個 mutant 的 find 剛好對到一處（tools/check_mutant_find.py）：
原本要等 mutate.py --coverage 才發現（2026-12-23 統計 14 筆）。改 .c／.h 之後也檢查指向這個檔的 mutant：
改正式程式弄壞既有 mutant 的 find，只靠「改完記得跑檢查」仍一再發生。
hook 本身出錯時一律放行，檢查失敗不應該擋住工作。
"""
import fnmatch
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import check_mutant_find  # noqa: E402

GUARDED_EXTENSIONS = (".c", ".h")
BANNED_FUNCTIONS = (
    "malloc", "calloc", "realloc", "free",
    "strcpy", "strcat", "sprintf", "vsprintf", "gets",
)
BANNED_CALL_PATTERN = re.compile(r"\b(" + "|".join(BANNED_FUNCTIONS) + r")\s*\(")
# 註解和字串裡出現的函式名稱不是呼叫，比對前先換成空白
COMMENT_OR_STRING_PATTERN = re.compile(
    r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S
)
# git diff -U0 的段落標頭：@@ -舊起點[,舊行數] +新起點[,新行數] @@，行數省略時是 1
HUNK_HEADER_PATTERN = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.M)
HUNK_DEFAULT_LINE_COUNT = 1
WRITE_CONTENT_KEY = "content"
CODING_RULES_CONFIG_NAME = ".coding-rules.json"
CLANG_FORMAT_COMMAND = "clang-format"
GIT_TIMEOUT_S = 10
CLANG_FORMAT_TIMEOUT_S = 30
EXIT_ALLOW = 0
EXIT_REPORT_TO_CLAUDE = 2
HOOK_EVENT_NAME = "PostToolUse"
NAME_SEPARATOR = "、"
MAX_MUTANT_PROBLEMS = 10
BANNED_MESSAGE = (
    "{path} 這次加入了禁用的函式：{names}（coding-rules「型別與記憶體」「邊界檢查」）。"
    "字串改用 snprintf 或指定長度的 memcpy，記憶體改用固定大小的陣列，修正後再繼續。"
)
FORMATTED_MESSAGE = "{path} 這次改動的行已依專案的 .clang-format 排版，再修改前以檔案目前的內容為準。"
BROKEN_FIND_MESSAGE = (
    "{path} 目前有 {count} 個既有 mutant 的 find 對不到或不唯一。同一段還沒改完就先改完；改完仍是這樣時，"
    "更新 mutant json 的 find，不能改 mutant 檔的（只改正式程式的 subagent）在回報列出 id：\n{problems}"
)


def run_command(arguments, working_dir, timeout_s):
    result = subprocess.run(
        arguments, cwd=working_dir, capture_output=True, timeout=timeout_s, check=False
    )
    if result.returncode != 0:
        return None
    return result.stdout.decode("utf-8", errors="replace")


def run_git(repo_root, *arguments):
    return run_command(["git", *arguments], repo_root, GIT_TIMEOUT_S)


def find_repo_root(file_path):
    output = run_git(file_path.parent, "rev-parse", "--show-toplevel")
    if output is None:
        return None
    return Path(output.strip())


def repo_relative_path(repo_root, file_path):
    try:
        return file_path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return None


def is_tracked(repo_root, relative_path):
    return run_git(repo_root, "ls-files", "--error-unmatch", "--", relative_path) is not None


def head_version(repo_root, relative_path):
    if not is_tracked(repo_root, relative_path):
        return ""
    return run_git(repo_root, "show", "HEAD:" + relative_path) or ""


def is_firmware_source(repo_root, relative_path):
    config_path = repo_root / CODING_RULES_CONFIG_NAME
    if not config_path.is_file():
        return True
    config = json.loads(config_path.read_text(encoding="utf-8"))
    # fnmatch 的 * 也比對 /，所以 **/Drivers/** 比對任何深度的 Drivers 目錄
    for pattern in config.get("exclude", []):
        if fnmatch.fnmatchcase(relative_path, pattern):
            return False
    projects = config.get("cppcheck_projects", [])
    return any(relative_path.startswith(project["project_dir"] + "/") for project in projects)


def banned_call_counts(code):
    code_without_comments = COMMENT_OR_STRING_PATTERN.sub(" ", code)
    return Counter(match.group(1) for match in BANNED_CALL_PATTERN.finditer(code_without_comments))


def code_before_and_after(tool_input, repo_root, relative_path):
    if WRITE_CONTENT_KEY not in tool_input:
        return tool_input.get("old_string") or "", tool_input.get("new_string") or ""
    if relative_path is None:
        return "", tool_input[WRITE_CONTENT_KEY]
    return head_version(repo_root, relative_path), tool_input[WRITE_CONTENT_KEY]


def introduced_banned_calls(tool_input, repo_root, relative_path):
    code_before, code_after = code_before_and_after(tool_input, repo_root, relative_path)
    introduced = banned_call_counts(code_after) - banned_call_counts(code_before)
    return sorted(introduced)


def changed_line_ranges(repo_root, relative_path):
    diff = run_git(repo_root, "diff", "-U0", "--no-color", "--no-ext-diff", "HEAD", "--", relative_path)
    if diff is None:
        return []
    ranges = []
    for header in HUNK_HEADER_PATTERN.finditer(diff):
        first_line = int(header.group(1))
        has_line_count = header.group(2) is not None
        line_count = int(header.group(2)) if has_line_count else HUNK_DEFAULT_LINE_COUNT
        if line_count == 0:
            continue
        ranges.append((first_line, first_line + line_count - 1))
    return ranges


def clang_format_line_options(repo_root, relative_path):
    # 新檔案的每一行都是這次加的，排整個檔案（不加 --lines）
    if not is_tracked(repo_root, relative_path):
        return []
    ranges = changed_line_ranges(repo_root, relative_path)
    if not ranges:
        return None
    return [f"--lines={first_line}:{last_line}" for first_line, last_line in ranges]


def format_changed_lines(repo_root, file_path, relative_path):
    if shutil.which(CLANG_FORMAT_COMMAND) is None:
        return False
    line_options = clang_format_line_options(repo_root, relative_path)
    if line_options is None:
        return False
    content_before = file_path.read_bytes()
    arguments = [
        CLANG_FORMAT_COMMAND, "--style=file", "--fallback-style=none", "-i",
        *line_options, relative_path,
    ]
    if run_command(arguments, repo_root, CLANG_FORMAT_TIMEOUT_S) is None:
        return False
    return file_path.read_bytes() != content_before


def shown_problems(problems):
    return "\n".join(problems[:MAX_MUTANT_PROBLEMS])


def report(display_path, banned_names, is_formatted, broken_finds):
    messages = []
    errors = []
    if is_formatted:
        messages.append(FORMATTED_MESSAGE.format(path=display_path))
    if banned_names:
        names = NAME_SEPARATOR.join(banned_names)
        errors.append(BANNED_MESSAGE.format(path=display_path, names=names))
    if broken_finds:
        errors.append(BROKEN_FIND_MESSAGE.format(
            path=display_path, count=len(broken_finds), problems=shown_problems(broken_finds)))
    if errors:
        print("\n".join(messages + errors), file=sys.stderr)
        return EXIT_REPORT_TO_CLAUDE
    if messages:
        context = {"hookEventName": HOOK_EVENT_NAME, "additionalContext": "\n".join(messages)}
        print(json.dumps({"hookSpecificOutput": context}, ensure_ascii=False))
    return EXIT_ALLOW


def report_mutant_file(file_path):
    repo_root = file_path.resolve().parents[len(check_mutant_find.CATALOG.parts)]
    problems = check_mutant_find.problems_in(repo_root, [file_path])[1]
    if not problems:
        return EXIT_ALLOW
    print(f"{file_path.name} 有 {len(problems)} 個問題，修正後再繼續：\n" + shown_problems(problems), file=sys.stderr)
    return EXIT_REPORT_TO_CLAUDE


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    tool_input = payload.get("tool_input") or {}
    file_path_text = tool_input.get("file_path") or ""
    file_path = Path(file_path_text)
    is_mutant_file = check_mutant_find.is_catalog_file(file_path)
    if not is_mutant_file and not file_path_text.lower().endswith(GUARDED_EXTENSIONS):
        return EXIT_ALLOW
    if not file_path.is_file():
        return EXIT_ALLOW
    if is_mutant_file:
        return report_mutant_file(file_path)
    repo_root = find_repo_root(file_path)
    relative_path = repo_relative_path(repo_root, file_path) if repo_root else None
    checks_banned = relative_path is None or is_firmware_source(repo_root, relative_path)
    banned_names = introduced_banned_calls(tool_input, repo_root, relative_path) if checks_banned else []
    is_formatted = relative_path is not None and format_changed_lines(repo_root, file_path, relative_path)
    # 排版會改到 find 含的行，所以排版之後才檢查
    broken_finds = check_mutant_find.problems_for_source(repo_root, relative_path) if relative_path else []
    return report(file_path_text, banned_names, is_formatted, broken_finds)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(EXIT_ALLOW)
