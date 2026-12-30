"""git pre-commit／pre-push hook：檢查這次改動的行有沒有違反 coding-rules skill 的規則。

只檢查 repo 根目錄有 .coding-rules.json 的專案（專案自己宣告要套用），範圍是 cppcheck_projects 列出的韌體目錄
扣掉 exclude 的檔案；只回報改動的行，既有程式不回報。

正本在 ci-common 的 toolkit/checks/，專案保留副本（tools/ci/check_changes.py），個人的 git hook 用的是本機另一份。
有設定檔的 repo 裡有副本時，一律改用副本檢查，沒有副本時用目前執行的這一支。

檢查的項目：
1. 禁用函式（sprintf、strcpy、malloc……）
2. cppcheck＋MISRA addon：只回報 skill 有採用的 MISRA 規則（MISRA_RULES），以及 cppcheck 本身的 error／warning。
   skill 沒有採用的規則不回報（例如 15.5：skill 允許提早 return；21.6：skill 要求用 snprintf），
   skill 和檢查才是同一套依據

include 路徑與巨集讀專案的建置設定，和實際建置一致：CubeIDE／S32DS 專案讀 .cproject 裡、.coding-rules.json
的 build_configuration 指定的建置設定；CMake 專案讀 .coding-rules.json 的 compile_commands 指定的
compile_commands.json（CMake 依 CMakeLists.txt 產生）；compile_commands.json 不存在時，專案寫了 cmake_preset 就
自己執行 cmake --preset <名稱> 產生，沒寫就提示要先建置一次。
cppcheck 的位置每台電腦不同，用 git config --global codingrules.cppcheck 指定；沒有指定、也不在 PATH 時略過 cppcheck。
改動的行是要送出的內容和基準版本的差異（commit 前：暫存區和 HEAD；push 前：要 push 的 commit 和遠端已有的版本）。
禁用函式與 cppcheck 讀的是工作目錄的檔案，所以要檢查的檔案在工作目錄和要送出的內容不同時（還沒 git add／commit
的修改、push 的不是目前的分支），擋下並列出這些檔案，不用和送出內容不同的檔案算出結果。
另外只警告、不擋：改動的行新增了 #define，值（整數，0 和 1 除外）和既有標頭的 #define 相同、名稱不同、
名稱又有共同的字詞（以 _ 分隔）時，列出兩邊，提醒改用既有的名稱或搬到共用標頭。
只改空白（縮排、行內空格）的舊行不算改動的行；斷行或併行（例如把大括號移到下一行）仍然算。
移動或改名的檔案和舊路徑比較，只算真的改動的行；是不是改名依 git 預設的改名偵測（內容相似度 50% 以上），
和 git status 顯示 R 的判斷相同。

手動檢查還沒 commit 的改動：python check_changes.py working-tree [--repo <路徑>]。--repo 是要檢查的 repo
裡的任何資料夾（檢查整個 repo），沒給時用目前目錄；給了但不是 git repo 裡的資料夾時結束碼不是 0。改動的行是工作目錄
（含已暫存與未暫存的修改）和 HEAD 的差異，加上沒有被 .gitignore 忽略的未追蹤檔案（整個檔案都算新的行）；
這個模式讀的就是工作目錄，所以不擋工作目錄和暫存區不同的檔案。
結束碼 0 時在 stdout 印一行結果（通過、沒有要檢查的變更、或沒有設定檔而沒檢查），結果行寫出檢查的 repo 根目錄；
hook 模式通過時不輸出。

CI 檢查整條分支：python check_changes.py branch。目標分支讀 .coding-rules.json 的 target_branch，先從 origin 取最新的
目標分支，改動的行是它和 HEAD 的共同祖先到 HEAD 的差異（目標分支合併進來的內容不算）。這個模式是最後一關，
做不成檢查就失敗、不放行：沒有設定檔或 target_branch、取不到目標分支或共同祖先、沒有 cppcheck、產生不出編譯設定、
cppcheck 沒能完成分析或結束碼不是 0、檢查程式本身出錯。

啟用（每個 repo 一次）：git config core.hooksPath ~/.claude/skills/coding-rules/githooks
"""
import argparse
import fnmatch
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import NamedTuple

CONFIG_FILE_NAME = ".coding-rules.json"
REPO_COPY_PATH = "tools/ci/check_changes.py"
GUARDED_EXTENSIONS = (".c", ".h")
HOOK_PRE_COMMIT = "pre-commit"
HOOK_PRE_PUSH = "pre-push"
MODE_WORKING_TREE = "working-tree"
MODE_BRANCH = "branch"
MANUAL_MODES = (MODE_WORKING_TREE, MODE_BRANCH)
TARGET_BRANCH_KEY = "target_branch"
REMOTE_NAME = "origin"
REPO_OPTION = "--repo"
CPPCHECK_GIT_CONFIG_KEY = "codingrules.cppcheck"
ZERO_SHA = "0" * 40
# git 的空樹物件：沒有基準版本（第一個 commit）時拿來比較，所有行都算新的
EMPTY_TREE_SHA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
PRE_PUSH_FIELD_COUNT = 4
EXIT_PASS = 0
EXIT_BLOCK = 1

BANNED_FUNCTIONS = (
    "malloc", "calloc", "realloc", "free",
    "strcpy", "strcat", "sprintf", "vsprintf", "gets",
)
BANNED_CALL_PATTERN = re.compile(r"\b(" + "|".join(BANNED_FUNCTIONS) + r")\s*\(")
BANNED_RULE = "禁用函式"
BANNED_MESSAGE = "{name}：字串改用 snprintf 或指定長度的 memcpy，記憶體改用固定大小的陣列"
# 註解和字串裡出現的函式名稱不是呼叫；換成空白時保留換行，行號才不會跑掉
COMMENT_OR_STRING_PATTERN = re.compile(
    r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S
)
NOT_NEWLINE_PATTERN = re.compile(r"[^\n]")
# git diff -U0 的段落標頭：@@ -舊起點[,舊行數] +新起點[,新行數] @@，行數省略時是 1
HUNK_HEADER_PATTERN = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.M)
HUNK_DEFAULT_LINE_COUNT = 1
# git diff --name-status -z 的每一筆是「狀態、路徑」；改名（R）多一個舊路徑：「狀態、舊路徑、新路徑」
RENAME_STATUS_PREFIX = "R"
NAME_STATUS_FIELD_COUNT = 2
RENAME_STATUS_FIELD_COUNT = 3

# skill 有採用的 MISRA C:2012 規則 → skill 的章節與規則。skill 有採用但這裡不檢查的：
# - 7.3：cppcheck 2.21 的 misra.py 用 ^(0[xX])?[0-9a-fA-FpP.]+[Uu]*l+[Uu]*$ 比對所有 token，
#   all、call 這類名稱也會比對到（a、c 是十六進位數字），誤報
# - 8.7：要看整個專案的呼叫關係；這裡只分析改動的檔案，呼叫端在沒有分析的檔案時會誤報
MISRA_RULES = {
    "8.2": "函式宣告與格式：沒有參數的函式寫 (void)",
    "8.13": "函式宣告與格式：不修改的指標參數加 const",
    "10.1": "型別與記憶體：位元運算只用在無號數",
    "15.6": "函式宣告與格式：if／else／for／while／do 一律加大括號",
    "16.3": "switch 的寫法：每個 case 以 break 結束",
    "16.4": "switch 的寫法：一定要有 default",
    "16.5": "switch 的寫法：default 放在最後",
    "17.2": "型別與記憶體：不用遞迴",
    "17.7": "錯誤處理：回傳值一定要用到，刻意不用時寫 (void)",
    "18.8": "型別與記憶體：不用可變長度陣列",
    "21.2": "變數名稱要看得懂：不用底線開頭的名稱",
    "21.3": "型別與記憶體：不用動態配置記憶體",
}
MISRA_ID_PREFIX = "misra-c2012-"
CPPCHECK_BLOCKING_SEVERITIES = ("error", "warning")
# cppcheck 沒能完成分析：放行等於沒有檢查，要擋下並修正設定
CPPCHECK_INCOMPLETE_IDS = (
    "preprocessorErrorDirective", "syntaxError", "unknownMacro",
    "internalAstError", "internalError", "cppcheckError",
)
# 提示設定不完整、可能有漏報，不是程式本身的問題
CPPCHECK_NOTICE_IDS = ("misra-config",)
CPPCHECK_TEMPLATE = "{file}\t{line}\t{severity}\t{id}\t{message}"
CPPCHECK_FIELD_COUNT = 5
# AAPCS（Arm 程序呼叫標準）：int、long、指標都是 32 位元
CPPCHECK_PLATFORM = "unix32"
CPPCHECK_STANDARD = "c11"

CPROJECT_FILE_NAME = ".cproject"
CPROJECT_C_COMPILER_MARK = "c.compiler"
CPROJECT_INCLUDE_OPTION_SUFFIX = "compiler.option.includepaths"
CPROJECT_DEFINE_OPTION_SUFFIX = "compiler.option.definedsymbols"
CPROJECT_VARIABLE_MARK = "${"

# CMake 專案：.coding-rules.json 的 cppcheck_projects 寫 compile_commands（相對於 project_dir 的路徑）
COMPILE_COMMANDS_KEY = "compile_commands"
# 寫了 cmake_preset 的專案，compile_commands.json 不存在時由檢查程式執行 cmake --preset <名稱> 產生
CMAKE_PRESET_KEY = "cmake_preset"
CMAKE_EXECUTABLE = "cmake"
CMAKE_PRESET_OPTION = "--preset"
C_SOURCE_EXTENSION = ".c"
INCLUDE_OPTION = "-I"
DEFINE_OPTION = "-D"
# JSON Compilation Database 規格：command 依平台的慣例加引號，只有 " 和 \ 是特殊字元。
# Windows 的慣例裡 \ 只在 \" 時是跳脫（CMake 寫的編譯器、輸出路徑用 \ 分隔），所以不能用 shlex 拆
COMMAND_ARGUMENT_PATTERN = re.compile(r'(?:\\"|"(?:\\"|[^"])*"|[^\s"])+')
COMMAND_QUOTE_PATTERN = re.compile(r'\\"|"')
ESCAPED_QUOTE = '\\"'

CPPCHECK_MISSING_MESSAGE = (
    "{hook}：找不到 cppcheck，這次沒有做 MISRA 檢查。"
    "指定位置：git config --global " + CPPCHECK_GIT_CONFIG_KEY + " <cppcheck.exe 的路徑>"
)
DEFINE_PATTERN = re.compile(r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)[ \t]+(.+?)[ \t]*$")
INTEGER_LITERAL_PATTERN = re.compile(r"^(?:\(\s*)?(0[xX][0-9a-fA-F]+|\d+)[uUlL]*(?:\s*\))?$")
HEX_PREFIXES = ("0x", "0X")
HEX_BASE = 16
DECIMAL_BASE = 10
TRIVIAL_VALUES = (0, 1)
NAME_WORD_MIN_LENGTH = 3
NAME_SEPARATOR = "_"
DUPLICATE_HEADER = "{hook}：重複常數（只警告，不擋）：新增的 #define 和既有標頭的值相同，確認是否改用既有的名稱："
DUPLICATE_LINE = "  {path}:{line}  {name} = {value}，和 {other_path}:{other_line} 的 {other_name} 相同"

BLOCK_HEADER = "{hook}：這次改動的行違反 coding-rules skill 的規則，修正後再重新執行："
INCOMPLETE_HEADER = "{hook}：cppcheck 沒有完成分析，結果不可信（{config} 或建置設定可能不完整）："
BLOCK_FOOTER = (
    "確實需要例外時，在那一行的上一行加 // cppcheck-suppress <規則 ID>，並寫明理由；"
    "不要用 --no-verify 略過檢查。"
)
INTERNAL_ERROR_MESSAGE = "{hook}：檢查程式出錯，這次沒有檢查：{error}"
BAD_REPO_MESSAGE = "{hook}：" + REPO_OPTION + " 指到的不是 git repo 裡的資料夾，這次沒有檢查：{path!r}"
NO_CONFIG_MESSAGE = "找不到 " + CONFIG_FILE_NAME + "，沒有檢查"
NO_CHANGES_MESSAGE = "沒有要檢查的 .c／.h 變更"
WRONG_FOLDER_HINT = f"沒有給 {REPO_OPTION}，檢查的是目前目錄所在的 repo；要檢查的不是它時，用 {REPO_OPTION} <路徑> 重跑"
PASS_MESSAGE = "沒有要擋下的項目（改動的 .c／.h 共 {count} 個檔案）"
DIFFERS_HEADERS = {
    HOOK_PRE_COMMIT: (
        "pre-commit：下面的檔案有還沒 git add 的修改。檢查讀的是工作目錄，會和要 commit 的內容不同；"
        "先 git add，或用 git stash --keep-index 暫時收起沒有要 commit 的修改，再重新 commit："
    ),
    HOOK_PRE_PUSH: (
        "pre-push：下面的檔案在工作目錄和要 push 的 commit 不同（有還沒 commit 的修改，或 push 的不是目前的分支）。"
        "檢查讀的是工作目錄；先 commit 或用 git stash 收起修改、切到要 push 的分支，再重新 push："
    ),
    MODE_BRANCH: (
        "branch：下面的檔案在工作目錄和 HEAD 不同。檢查讀的是工作目錄，結果會和 HEAD 的內容不同；"
        "先 commit 或用 git stash 收起修改，再重新執行："
    ),
}
BRANCH_ERROR_HEADER = "{hook}：沒有做成檢查："
BRANCH_BASE_MESSAGE = "和 {remote}/{target} 的共同祖先 {base} 比較"
NO_BRANCH_CONFIG_MESSAGE = "找不到 " + CONFIG_FILE_NAME + "，不知道要檢查哪些檔案、和哪個分支比"
NO_TARGET_BRANCH_MESSAGE = CONFIG_FILE_NAME + " 沒有寫 " + TARGET_BRANCH_KEY + "，不知道和哪個分支比"
FETCH_FAILED_MESSAGE = "取不到 {remote} 上的目標分支 {target}（分支不存在，或連不到 {remote}）：{error}"
NO_MERGE_BASE_MESSAGE = (
    "取不到 HEAD 和 {remote}/{target} 的共同祖先（兩者沒有共同歷史，或 clone 太淺，CI 要設 GIT_DEPTH: 0）"
)
CPPCHECK_FAILED_MESSAGE = "cppcheck 結束碼 {code}：\n{output}"


class ConfigError(Exception):
    pass


class Finding(NamedTuple):
    path: str
    line: int
    rule: str
    message: str


class CppcheckResult(NamedTuple):
    path: str
    line: int
    severity: str
    check_id: str
    message: str


def run_git(repo_root, *arguments):
    result = subprocess.run(["git", *arguments], cwd=repo_root, capture_output=True, check=False)
    if result.returncode != 0:
        return None
    return result.stdout.decode("utf-8", errors="replace")


def load_config(repo_root):
    config_path = repo_root / CONFIG_FILE_NAME
    if not config_path.is_file():
        return None
    return json.loads(config_path.read_text(encoding="utf-8"))


def is_in_firmware_project(relative_path, config):
    # tools/ 的主機端測試在 PC 上執行，不受 MCU 的記憶體限制；只檢查列出的韌體專案目錄
    projects = config.get("cppcheck_projects", [])
    return any(relative_path.startswith(project["project_dir"] + "/") for project in projects)


def is_checked_path(relative_path, config):
    if not relative_path.lower().endswith(GUARDED_EXTENSIONS):
        return False
    if not is_in_firmware_project(relative_path, config):
        return False
    # fnmatch 的 * 也比對 /，所以 **/Drivers/** 比對任何深度的 Drivers 目錄
    # 工作目錄沒有這個檔案時不在這裡略過：working_tree_differences 會把它列為和送出內容不同
    return not any(fnmatch.fnmatchcase(relative_path, pattern) for pattern in config.get("exclude", []))


def changed_paths(name_status_output):
    """回傳 [(路徑, 改名前的路徑；不是改名時為 None)]。"""
    fields = (name_status_output or "").split("\0")
    paths = []
    field_index = 0
    while field_index < len(fields) and fields[field_index]:
        is_rename = fields[field_index].startswith(RENAME_STATUS_PREFIX)
        field_count = RENAME_STATUS_FIELD_COUNT if is_rename else NAME_STATUS_FIELD_COUNT
        if field_index + field_count > len(fields):
            break
        old_path = fields[field_index + 1] if is_rename else None
        paths.append((fields[field_index + field_count - 1], old_path))
        field_index += field_count
    return paths


def changed_lines(repo_root, diff_range, relative_path, old_path):
    """diff_range：commit 前是 ("--cached", 基準)，push 前是 (基準, 要 push 的 commit)。"""
    # 改名的檔案要把舊路徑一起交給 -M 配對；只給新路徑時，基準版本沒有這個檔案，整個檔案都會算成新加入的行
    pathspecs = [relative_path] if old_path is None else [old_path, relative_path]
    # --ignore-all-space：改縮排、行內空格的舊行不算改動行，不然排版會迫使作者順手修無關的舊違規
    diff = run_git(repo_root, "diff", "-M", "-U0", "--ignore-all-space", "--no-color", "--no-ext-diff",
                   *diff_range, "--", *pathspecs)
    lines = set()
    for header in HUNK_HEADER_PATTERN.finditer(diff or ""):
        first_line = int(header.group(1))
        has_line_count = header.group(2) is not None
        line_count = int(header.group(2)) if has_line_count else HUNK_DEFAULT_LINE_COUNT
        lines.update(range(first_line, first_line + line_count))
    return lines


def add_changes(changes, repo_root, diff_range, name_status_output, config):
    """回傳這次加進 changes 的路徑。"""
    added_paths = []
    for relative_path, old_path in changed_paths(name_status_output):
        if not is_checked_path(relative_path, config):
            continue
        lines = changed_lines(repo_root, diff_range, relative_path, old_path)
        changes.setdefault(relative_path, set()).update(lines)
        added_paths.append(relative_path)
    return added_paths


def working_tree_differences(repo_root, compared_to, relative_paths):
    """compared_to：() 和暫存區比，(commit,) 和那個 commit 比。回傳工作目錄內容不同（含已刪除）的路徑。"""
    # 沒有路徑時 git diff 會比整個 repo，所以直接回傳
    if not relative_paths:
        return set()
    names = run_git(repo_root, "diff", "--name-only", "-z", *compared_to, "--", *relative_paths)
    return {name for name in (names or "").split("\0") if name}


def head_or_empty_tree(repo_root):
    if run_git(repo_root, "rev-parse", "--verify", "-q", "HEAD") is None:
        return EMPTY_TREE_SHA
    return "HEAD"


def pre_commit_changes(repo_root, config):
    """回傳 (改動的行, 工作目錄和暫存區不同的路徑)。"""
    base = head_or_empty_tree(repo_root)
    names = run_git(repo_root, "diff", "--cached", "-M", "--name-status", "--diff-filter=ACMR", "-z")
    changes = {}
    checked_paths = add_changes(changes, repo_root, ("--cached", base), names, config)
    return changes, working_tree_differences(repo_root, (), checked_paths)


def untracked_lines(repo_root, relative_path):
    code = (repo_root / relative_path).read_text(encoding="utf-8", errors="replace")
    return set(range(1, len(code.split("\n")) + 1))


def working_tree_changes(repo_root, config):
    """回傳 (改動的行, 空集合)：工作目錄和 HEAD 的差異，加上沒有被 .gitignore 忽略的未追蹤檔案。
    這個模式檢查的就是工作目錄，所以不擋工作目錄和暫存區不同的檔案。"""
    base = head_or_empty_tree(repo_root)
    names = run_git(repo_root, "diff", "-M", "--name-status", "--diff-filter=ACMR", "-z", base)
    changes = {}
    add_changes(changes, repo_root, (base,), names, config)
    untracked = run_git(repo_root, "ls-files", "--others", "--exclude-standard", "-z")
    for relative_path in (untracked or "").split("\0"):
        if relative_path and is_checked_path(relative_path, config):
            changes.setdefault(relative_path, set()).update(untracked_lines(repo_root, relative_path))
    return changes, set()


def new_branch_base(repo_root, local_sha, remote_name):
    commits = run_git(repo_root, "rev-list", "--reverse", local_sha, "--not", f"--remotes={remote_name}")
    not_pushed = (commits or "").split()
    if not not_pushed:
        return None
    parent = run_git(repo_root, "rev-parse", "--verify", "-q", not_pushed[0] + "^")
    return parent.strip() if parent else EMPTY_TREE_SHA


def pre_push_changes(repo_root, config, remote_name, push_lines):
    """回傳 (改動的行, 工作目錄和要 push 的 commit 不同的路徑)。"""
    changes = {}
    differing_paths = set()
    for push_line in push_lines:
        fields = push_line.split()
        if len(fields) != PRE_PUSH_FIELD_COUNT:
            continue
        _local_ref, local_sha, _remote_ref, remote_sha = fields
        if local_sha == ZERO_SHA:
            continue
        is_new_branch = remote_sha == ZERO_SHA
        base = new_branch_base(repo_root, local_sha, remote_name) if is_new_branch else remote_sha
        if base is None:
            continue
        names = run_git(repo_root, "diff", "-M", "--name-status", "--diff-filter=ACMR", "-z", base, local_sha)
        checked_paths = add_changes(changes, repo_root, (base, local_sha), names, config)
        differing_paths |= working_tree_differences(repo_root, (local_sha,), checked_paths)
    return changes, differing_paths


def fetched_merge_base(repo_root, target_branch):
    """CI 的 clone 只有要建置的分支，目標分支要自己取；本機的目標分支可能落後，所以一律用 origin 上的。"""
    remote_ref = f"refs/remotes/{REMOTE_NAME}/{target_branch}"
    fetch = subprocess.run(["git", "fetch", "--quiet", "--no-tags", REMOTE_NAME,
                            f"+refs/heads/{target_branch}:{remote_ref}"],
                           cwd=repo_root, capture_output=True, check=False)
    if fetch.returncode != 0:
        error = fetch.stderr.decode("utf-8", errors="replace").strip()
        raise ConfigError(FETCH_FAILED_MESSAGE.format(remote=REMOTE_NAME, target=target_branch, error=error))
    base = run_git(repo_root, "merge-base", "HEAD", remote_ref)
    if base is None:
        raise ConfigError(NO_MERGE_BASE_MESSAGE.format(remote=REMOTE_NAME, target=target_branch))
    return base.strip()


def branch_changes(repo_root, config, label):
    """回傳 (改動的行, 工作目錄和 HEAD 不同的路徑)。只刪除行的檔案沒有要檢查的行，不列入。"""
    target_branch = config.get(TARGET_BRANCH_KEY)
    if not target_branch:
        raise ConfigError(NO_TARGET_BRANCH_MESSAGE)
    base = fetched_merge_base(repo_root, target_branch)
    print(f"{label}：" + BRANCH_BASE_MESSAGE.format(remote=REMOTE_NAME, target=target_branch, base=base[:8]))
    names = run_git(repo_root, "diff", "-M", "--name-status", "--diff-filter=ACMR", "-z", base, "HEAD")
    changes = {}
    checked_paths = add_changes(changes, repo_root, (base, "HEAD"), names, config)
    differing_paths = working_tree_differences(repo_root, ("HEAD",), checked_paths)
    return {path: lines for path, lines in changes.items() if lines}, differing_paths


def blank_comments_and_strings(code):
    return COMMENT_OR_STRING_PATTERN.sub(lambda match: NOT_NEWLINE_PATTERN.sub(" ", match.group(0)), code)


def banned_findings(repo_root, relative_path, lines_to_check):
    code = (repo_root / relative_path).read_text(encoding="utf-8", errors="replace")
    findings = []
    for line_number, line_text in enumerate(blank_comments_and_strings(code).split("\n"), start=1):
        if line_number not in lines_to_check:
            continue
        for match in BANNED_CALL_PATTERN.finditer(line_text):
            message = BANNED_MESSAGE.format(name=match.group(1))
            findings.append(Finding(relative_path, line_number, BANNED_RULE, message))
    return findings


class Definition(NamedTuple):
    path: str
    line: int
    name: str
    value: int


def integer_value(text):
    match = INTEGER_LITERAL_PATTERN.match(text)
    if match is None:
        return None
    digits = match.group(1)
    return int(digits, HEX_BASE) if digits.startswith(HEX_PREFIXES) else int(digits, DECIMAL_BASE)


def file_definitions(repo_root, relative_path):
    code = blank_comments_and_strings((repo_root / relative_path).read_text(encoding="utf-8", errors="replace"))
    definitions = []
    for line_number, line_text in enumerate(code.split("\n"), start=1):
        match = DEFINE_PATTERN.match(line_text)
        value = integer_value(match.group(2)) if match else None
        if value is not None and value not in TRIVIAL_VALUES:
            definitions.append(Definition(relative_path, line_number, match.group(1), value))
    return definitions


def name_words(name):
    return {word for word in name.lower().split(NAME_SEPARATOR) if len(word) >= NAME_WORD_MIN_LENGTH}


def existing_header_definitions(repo_root, config, changes):
    definitions = []
    for project in config.get("cppcheck_projects", []):
        for header in sorted((repo_root / project["project_dir"]).rglob("*.h")):
            relative_path = header.relative_to(repo_root).as_posix()
            if is_checked_path(relative_path, config):
                definitions += [definition for definition in file_definitions(repo_root, relative_path)
                                if definition.line not in changes.get(relative_path, ())]
    return definitions


def duplicate_define_lines(repo_root, config, changes, hook_name):
    existing = existing_header_definitions(repo_root, config, changes)
    lines = []
    for relative_path, changed in changes.items():
        for added in file_definitions(repo_root, relative_path):
            if added.line not in changed:
                continue
            for other in existing:
                if (other.value == added.value and other.name != added.name
                        and name_words(other.name) & name_words(added.name)):
                    lines.append(DUPLICATE_LINE.format(path=added.path, line=added.line, name=added.name,
                                                       value=added.value, other_path=other.path,
                                                       other_line=other.line, other_name=other.name))
    if not lines:
        return []
    return [DUPLICATE_HEADER.format(hook=hook_name), *sorted(set(lines))]


def find_cppcheck(repo_root):
    configured = (run_git(repo_root, "config", CPPCHECK_GIT_CONFIG_KEY) or "").strip()
    if configured:
        return configured if Path(configured).is_file() else None
    return shutil.which("cppcheck")


def c_compiler_option_values(configuration, option_suffix):
    values = []
    for tool in configuration.iter("tool"):
        if CPROJECT_C_COMPILER_MARK not in (tool.get("superClass") or ""):
            continue
        for option in tool.iter("option"):
            if (option.get("superClass") or "").endswith(option_suffix):
                values.extend(item.get("value") for item in option.iter("listOptionValue"))
    return values


def build_configuration(repo_root, project):
    cproject_path = repo_root / project["project_dir"] / CPROJECT_FILE_NAME
    for configuration in ElementTree.parse(cproject_path).getroot().iter("cconfiguration"):
        settings = configuration.find(".//configuration")
        if settings is not None and settings.get("name") == project["build_configuration"]:
            return configuration
    raise ConfigError(f"{cproject_path} 沒有建置設定 {project['build_configuration']}")


def cproject_settings(repo_root, project):
    configuration = build_configuration(repo_root, project)
    include_values = c_compiler_option_values(configuration, CPROJECT_INCLUDE_OPTION_SUFFIX)
    define_values = c_compiler_option_values(configuration, CPROJECT_DEFINE_OPTION_SUFFIX)
    unresolved = [value for value in include_values if CPROJECT_VARIABLE_MARK in value]
    if unresolved:
        raise ConfigError(f".cproject 的 include 路徑有變數，檢查程式不會展開：{unresolved}")
    # CubeIDE 在 <專案>/<建置設定>/ 目錄建置，include 路徑相對於那個目錄
    include_dirs = [posixpath.normpath(posixpath.join(project["build_configuration"], value)) for value in include_values]
    return include_dirs, define_values


def unquote(quote_match):
    return '"' if quote_match.group(0) == ESCAPED_QUOTE else ""


def split_command(command):
    return [COMMAND_QUOTE_PATTERN.sub(unquote, match.group(0)) for match in COMMAND_ARGUMENT_PATTERN.finditer(command)]


def option_values(arguments, option):
    """GCC 的 -I、-D 可以連著值寫（-DDEBUG），也可以分開寫（-D DEBUG）。"""
    values = []
    for position, argument in enumerate(arguments):
        if argument == option and position + 1 < len(arguments):
            values.append(arguments[position + 1])
        elif argument.startswith(option) and argument != option:
            values.append(argument[len(option):])
    return values


def entry_settings(project_root, entry):
    arguments = entry.get("arguments") or split_command(entry["command"])
    # 相對的 include 路徑相對於 entry 的 directory；換成相對於專案目錄，和 cppcheck 執行的目錄一致
    include_dirs = tuple(Path(os.path.relpath(Path(entry["directory"]) / value, project_root)).as_posix()
                         for value in option_values(arguments, INCLUDE_OPTION))
    return include_dirs, tuple(option_values(arguments, DEFINE_OPTION))


def run_cmake(arguments, cwd):
    return subprocess.run(arguments, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=False)


def configure_with_preset(project, project_root, database_path, runner):
    """新 worktree 沒有建置資料夾，compile_commands.json 要 configure 一次才有。"""
    preset = project[CMAKE_PRESET_KEY]
    try:
        result = runner([CMAKE_EXECUTABLE, CMAKE_PRESET_OPTION, preset], project_root)
    except FileNotFoundError as error:
        raise ConfigError(f"找不到 cmake，無法依 cmake_preset 產生 {database_path}：{error}") from error
    if result.returncode != 0:
        raise ConfigError(f"cmake --preset {preset} 失敗，沒有產生 {database_path}：\n{result.stdout}{result.stderr}")


def compile_commands_settings(repo_root, project, runner=run_cmake):
    project_root = repo_root / project["project_dir"]
    database_path = project_root / project[COMPILE_COMMANDS_KEY]
    if not database_path.is_file() and CMAKE_PRESET_KEY in project:
        configure_with_preset(project, project_root, database_path, runner)
    if not database_path.is_file():
        raise ConfigError(f"找不到 {database_path}：先建置一次（例如 cmake --preset Debug），CMake 才會產生它")
    entries = json.loads(database_path.read_text(encoding="utf-8"))
    # 組譯檔（.s）的選項和 C 不同，cppcheck 只分析 C
    settings = {entry_settings(project_root, entry) for entry in entries
                if entry["file"].lower().endswith(C_SOURCE_EXTENSION)}
    # cppcheck 對整個專案只用一組選項，所以每個 C 檔的 include 路徑與巨集要相同
    if len(settings) != 1:
        raise ConfigError(f"{database_path} 裡 C 檔的 include 路徑與巨集要剛好一組，現在是 {len(settings)} 組")
    include_dirs, defines = settings.pop()
    return list(include_dirs), list(defines)


def compiler_settings(repo_root, project, runner=run_cmake):
    if COMPILE_COMMANDS_KEY in project:
        include_dirs, define_values = compile_commands_settings(repo_root, project, runner)
    else:
        include_dirs, define_values = cproject_settings(repo_root, project)
    return include_dirs, define_values + project.get("compiler_defines", [])


def parse_cppcheck_output(output, project_dir):
    results = []
    for output_line in output.splitlines():
        fields = output_line.split("\t")
        if len(fields) != CPPCHECK_FIELD_COUNT:
            continue
        file_text, line_text, severity, check_id, message = fields
        relative_path = posixpath.normpath(posixpath.join(project_dir, file_text.replace("\\", "/")))
        results.append(CppcheckResult(relative_path, int(line_text), severity, check_id, message))
    return results


def run_cppcheck(cppcheck_path, repo_root, project, relative_paths, is_strict):
    project_dir = project["project_dir"]
    include_dirs, defines = compiler_settings(repo_root, project)
    arguments = [
        cppcheck_path, "--addon=misra", f"--addon-python={sys.executable}",
        f"--platform={CPPCHECK_PLATFORM}", f"--std={CPPCHECK_STANDARD}", "--language=c",
        "--enable=warning,style", "--inline-suppr", "--suppress=missingIncludeSystem",
        f"--template={CPPCHECK_TEMPLATE}", f"-j{os.cpu_count() or 1}",
    ]
    arguments += [f"-D{define}" for define in defines]
    arguments += [f"-I{include_dir}" for include_dir in include_dirs]
    arguments += [posixpath.relpath(relative_path, project_dir) for relative_path in relative_paths]
    result = subprocess.run(arguments, cwd=repo_root / project_dir, capture_output=True, check=False)
    remove_dump_files(repo_root, relative_paths)
    # 有回報項目時 cppcheck 的結束碼仍是 0（沒有用 --error-exitcode），不是 0 代表它沒有跑完
    if is_strict and result.returncode != 0:
        output = (result.stdout + result.stderr).decode("utf-8", errors="replace").strip()
        raise ConfigError(CPPCHECK_FAILED_MESSAGE.format(code=result.returncode, output=output))
    return parse_cppcheck_output(result.stderr.decode("utf-8", errors="replace"), project_dir)


def remove_dump_files(repo_root, relative_paths):
    """The MISRA addon reads <file>.<pid>.dump that cppcheck writes next to each
    checked file. With -j cppcheck now and then leaves some behind (2026-10-12:
    of two checks of the same commits the first left 2), and they show up as
    untracked files in the repository; only names of that exact form are
    removed."""
    for relative_path in relative_paths:
        source = repo_root / relative_path
        dump_pattern = re.compile(re.escape(source.name) + r"\.\d+\.dump")
        for candidate in source.parent.glob(source.name + ".*.dump"):
            if dump_pattern.fullmatch(candidate.name):
                candidate.unlink(missing_ok=True)


def is_misra(result):
    return result.check_id.startswith(MISRA_ID_PREFIX)


def finding_message(result):
    # MISRA addon 沒有規則全文時，訊息固定是「misra violation (use --rule-texts...)」，只留規則 ID
    if is_misra(result):
        return result.check_id
    return f"{result.check_id}：{result.message}"


def reported_rule(result):
    if is_misra(result):
        rule_number = result.check_id[len(MISRA_ID_PREFIX):]
        return MISRA_RULES.get(rule_number)
    if result.check_id in CPPCHECK_NOTICE_IDS:
        return None
    if result.severity in CPPCHECK_BLOCKING_SEVERITIES:
        return f"cppcheck {result.severity}"
    return None


def cppcheck_findings(repo_root, config, changes, hook_name, is_strict):
    cppcheck_path = find_cppcheck(repo_root)
    if cppcheck_path is None:
        if is_strict:
            raise ConfigError(CPPCHECK_MISSING_MESSAGE.format(hook=hook_name))
        print(CPPCHECK_MISSING_MESSAGE.format(hook=hook_name), file=sys.stderr)
        return [], []
    findings = []
    incomplete = []
    for project in config.get("cppcheck_projects", []):
        project_prefix = project["project_dir"] + "/"
        project_paths = [path for path in changes if path.startswith(project_prefix)]
        if not project_paths:
            continue
        for result in run_cppcheck(cppcheck_path, repo_root, project, project_paths, is_strict):
            rule = reported_rule(result)
            if result.check_id in CPPCHECK_INCOMPLETE_IDS:
                incomplete.append(result)
            elif rule is not None and result.line in changes.get(result.path, ()):
                findings.append(Finding(result.path, result.line, rule, finding_message(result)))
    return findings, incomplete


def report(hook_name, findings, incomplete):
    if not findings and not incomplete:
        return EXIT_PASS
    if findings:
        print(BLOCK_HEADER.format(hook=hook_name), file=sys.stderr)
        for finding in sorted(set(findings)):
            print(f"  {finding.path}:{finding.line}  [{finding.rule}] {finding.message}", file=sys.stderr)
    if incomplete:
        print(INCOMPLETE_HEADER.format(hook=hook_name, config=CONFIG_FILE_NAME), file=sys.stderr)
        for result in incomplete:
            print(f"  {result.path}:{result.line}  {result.check_id}：{result.message}", file=sys.stderr)
    print(BLOCK_FOOTER, file=sys.stderr)
    return EXIT_BLOCK


def report_differing_paths(hook_name, differing_paths):
    print(DIFFERS_HEADERS[hook_name], file=sys.stderr)
    for relative_path in sorted(differing_paths):
        print(f"  {relative_path}", file=sys.stderr)
    return EXIT_BLOCK


def collect_changes(hook_name, repo_root, config, label, hook_arguments):
    if hook_name == MODE_BRANCH:
        return branch_changes(repo_root, config, label)
    if hook_name == HOOK_PRE_COMMIT:
        return pre_commit_changes(repo_root, config)
    if hook_name == MODE_WORKING_TREE:
        return working_tree_changes(repo_root, config)
    remote_name = hook_arguments[0] if hook_arguments else ""
    return pre_push_changes(repo_root, config, remote_name, sys.stdin.read().splitlines())


def print_manual_result(hook_name, label, message):
    """只有 MANUAL_MODES（不是 git hook 的模式）印結果，讓人分得出檢查過和沒檢查；git hook 通過時不輸出。"""
    if hook_name in MANUAL_MODES:
        print(f"{label}：{message}")


def requested_repo(mode, arguments):
    """回傳手動模式的 --repo 值；沒給時是 None。其他引數、缺值都由 argparse 結束程式（結束碼 2）：
    打錯的選項被忽略時，檢查的會是目前目錄。"""
    parser = argparse.ArgumentParser(prog=f"check_changes.py {mode}", allow_abbrev=False)
    parser.add_argument(REPO_OPTION)
    return parser.parse_args(arguments).repo


def find_repo_root(requested):
    """requested 是 None 時從目前目錄找。不在 git repo 裡、或 requested 不是資料夾時回傳 None。"""
    # Path("") 就是目前目錄，空字串要先擋掉
    if requested is not None and (not requested or not Path(requested).is_dir()):
        return None
    folder = Path.cwd() if requested is None else Path(requested)
    top_level = run_git(folder, "rev-parse", "--show-toplevel")
    return Path(top_level.strip()) if top_level else None


def find_repo_copy(repo_root):
    """回傳 repo 自己的副本；沒有、或就是目前執行的這一支時是 None。"""
    repo_copy = repo_root / REPO_COPY_PATH
    if not repo_copy.is_file() or repo_copy.samefile(__file__):
        return None
    return repo_copy


def main(argv):
    hook_name = argv[1]
    is_manual = hook_name in MANUAL_MODES
    is_branch = hook_name == MODE_BRANCH
    requested = requested_repo(hook_name, argv[2:]) if is_manual else None
    found_root = find_repo_root(requested)
    if requested is not None and found_root is None:
        print(BAD_REPO_MESSAGE.format(hook=hook_name, path=requested), file=sys.stderr)
        return EXIT_BLOCK
    repo_root = found_root or Path()
    label = f"{hook_name}（{found_root.as_posix()}）" if is_manual and found_root else hook_name
    config = load_config(repo_root)
    if config is None:
        if is_branch:
            raise ConfigError(NO_BRANCH_CONFIG_MESSAGE)
        print_manual_result(hook_name, label, NO_CONFIG_MESSAGE)
        return EXIT_PASS
    repo_copy = find_repo_copy(repo_root) if found_root else None
    if repo_copy:
        # 要在讀 stdin 之前轉交：pre-push 的內容由副本自己讀
        return subprocess.run([sys.executable, str(repo_copy), *argv[1:]], check=False).returncode
    changes, differing_paths = collect_changes(hook_name, repo_root, config, label, argv[2:])
    if differing_paths:
        return report_differing_paths(hook_name, differing_paths)
    if not changes:
        print_manual_result(hook_name, label, NO_CHANGES_MESSAGE)
        if hook_name == MODE_WORKING_TREE and requested is None:
            print(WRONG_FOLDER_HINT, file=sys.stderr)
        return EXIT_PASS
    findings = []
    for relative_path, lines in changes.items():
        findings += banned_findings(repo_root, relative_path, lines)
    for warning_line in duplicate_define_lines(repo_root, config, changes, label):
        print(warning_line, file=sys.stderr)
    found_by_cppcheck, incomplete = cppcheck_findings(repo_root, config, changes, label, is_branch)
    exit_code = report(label, findings + found_by_cppcheck, incomplete)
    if exit_code == EXIT_PASS:
        print_manual_result(hook_name, label, PASS_MESSAGE.format(count=len(changes)))
    return exit_code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    hook = sys.argv[1] if len(sys.argv) > 1 else HOOK_PRE_COMMIT
    try:
        sys.exit(main(sys.argv))
    except ConfigError as error:
        header = BRANCH_ERROR_HEADER if hook == MODE_BRANCH else INCOMPLETE_HEADER
        print(header.format(hook=hook, config=CONFIG_FILE_NAME), file=sys.stderr)
        print(f"  {error}", file=sys.stderr)
        sys.exit(EXIT_BLOCK)
    except Exception as error:
        # 檢查程式本身的錯誤不擋住 commit／push，但要讓人看到這次沒有檢查；branch 模式是 CI，沒檢查就是失敗
        print(INTERNAL_ERROR_MESSAGE.format(hook=hook, error=repr(error)), file=sys.stderr)
        sys.exit(EXIT_BLOCK if hook == MODE_BRANCH else EXIT_PASS)
