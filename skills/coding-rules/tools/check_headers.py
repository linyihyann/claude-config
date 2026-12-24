"""檢查分支改到的 C 標頭檔（.h）是否只放 coding-rules-production「標頭檔只放對外的函式」允許的內容。

用法：python check_headers.py --repo <repo> --base <ref>

只列機械可判斷的項目，給 fw-review 審查時執行：
- FAIL：一定違規（型別定義、常數、變數、函式本體、沒有 include guard、參數超過 4 個）
- CHECK：要人判斷（const 結構指標參數用的型別、guard 以外的前置處理指令、extern "C"、註解超過 6 行、
  沒有接著宣告的多行註解＝模組說明，應放 .c）
- INFO：只有常數的標頭，確認每個常數有兩個以上的 .c 使用（不計入結束碼）

結束碼：0 沒有 FAIL 與 CHECK；1 有；2 無法檢查（沒有 .coding-rules.json、--base 解析不了、不是 git repo）。
讀的是 HEAD 的內容，不讀工作目錄。
"""
import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

import check_changes

EXIT_PASS = 0
EXIT_FOUND = 1
EXIT_ERROR = 2
HEADER_EXTENSION = ".h"
MAX_PARAMETER_COUNT = 4
GUARD_DIRECTIVE_COUNT = 2
GUARD_MISSING_LINE = 1
MAX_COMMENT_LINES = 6
MODULE_COMMENT_MIN_LINES = 2
MIN_CONSTANT_USERS = 2
EXTERN_C_HEAD = 'extern "C"'
CONDITIONAL_OPENERS = ("if", "ifdef", "ifndef")
SEVERITY_FAIL = "FAIL"
SEVERITY_CHECK = "CHECK"
CONSTANT_HEADER_INFO = "INFO {path}: 常數標頭: 確認每個常數有兩個以上的 .c 使用"
SUMMARY_FORMAT = "check_headers: 檢查 {count} 個 .h，FAIL {fail}，CHECK {check}"

TYPEDEF_PATTERN = re.compile(r"^typedef\b")
TAG_DEFINITION_PATTERN = re.compile(r"^(?:struct|enum|union)\b[^;]*\{\}")
TAG_NAME_PATTERN = re.compile(r"^(?:struct|enum|union)\s+(\w+)")
FORWARD_TAG_PATTERN = re.compile(r"^(?:struct|enum|union)\s+\w+$")
FUNCTION_POINTER_PATTERN = re.compile(r"^[^(]*\(\s*\*\s*(\w+)\s*\)\s*\(")
STRUCT_WORD_PATTERN = re.compile(r"\bstruct\b")
DIRECTIVE_PATTERN = re.compile(r"#\s*(\w*)\s*(.*)")
WORD_PATTERN = re.compile(r"\w+")
ARRAY_SUFFIX_PATTERN = re.compile(r"\[[^\]]*\]")


class CheckError(Exception):
    pass


class Directive(NamedTuple):
    line: int
    keyword: str
    rest: str


class Declaration(NamedTuple):
    line: int
    head: str
    has_body: bool


class Classified(NamedTuple):
    declaration: Declaration
    kind: str
    name: str
    parameters: list


class Entry(NamedTuple):
    line: int
    severity: str
    message: str


def literal_end(text, start):
    """字串或字元常數的結尾位置（不跨行）。"""
    quote = text[start]
    index = start + 1
    while index < len(text) and text[index] not in (quote, "\n"):
        index += 2 if text[index] == "\\" else 1
    return min(index + 1, len(text))


def split_comments(text):
    """把文字切成 (是不是註解, 片段)；字串與字元常數裡的 /* 和 // 不算註解。"""
    pieces = []
    code_start = 0
    index = 0
    while index < len(text):
        pair = text[index:index + 2]
        if pair in ("/*", "//"):
            if pair == "/*":
                close = text.find("*/", index + 2)
                end = len(text) if close == -1 else close + 2
            else:
                newline = text.find("\n", index)
                end = len(text) if newline == -1 else newline
            pieces.append((False, text[code_start:index]))
            pieces.append((True, text[index:end]))
            code_start = index = end
        elif text[index] in "\"'":
            index = literal_end(text, index)
        else:
            index += 1
    pieces.append((False, text[code_start:]))
    return pieces


def strip_comments(text):
    """去掉註解；區塊註解的換行保留，行號才不會跑掉。"""
    pieces = []
    for is_comment, chunk in split_comments(text):
        if not is_comment:
            pieces.append(chunk)
        elif chunk.startswith("/*"):
            pieces.append(re.sub(r"[^\n]", " ", chunk))
    return "".join(pieces)


def comment_spans(text):
    """每則註解的 (起始行, 結束行)，行號從 1 起算。"""
    spans = []
    line = 1
    for is_comment, chunk in split_comments(text):
        if is_comment:
            spans.append((line, line + chunk.count("\n")))
        line += chunk.count("\n")
    return spans


def parse_directive(line_number, joined_text):
    match = DIRECTIVE_PATTERN.match(re.sub(r"\s+", " ", joined_text.strip()))
    return Directive(line_number, match.group(1), match.group(2).strip())


def extract_directives(text):
    """回傳 (前置處理指令的 list, 指令行換成空行後的程式文字)；\\ 續行的指令算一筆。"""
    lines = text.split("\n")
    code_lines = []
    directives = []
    index = 0
    while index < len(lines):
        start = index
        if lines[index].lstrip().startswith("#"):
            joined = lines[index]
            while joined.rstrip().endswith("\\") and index + 1 < len(lines):
                index += 1
                joined = joined.rstrip()[:-1] + " " + lines[index]
            directives.append(parse_directive(start + 1, joined))
            code_lines.extend([""] * (index - start + 1))
        else:
            code_lines.append(lines[index])
        index += 1
    return directives, "\n".join(code_lines)


def first_word(text):
    match = WORD_PATTERN.match(text)
    return match.group(0) if match else ""


def has_include_guard(directives):
    """第 1 筆是 #ifndef NAME、第 2 筆是 #define NAME，才算 include guard。"""
    if len(directives) < GUARD_DIRECTIVE_COUNT:
        return False
    opener, definition = directives[0], directives[1]
    if opener.keyword != "ifndef" or definition.keyword != "define":
        return False
    guard_name = first_word(opener.rest)
    return guard_name != "" and guard_name == first_word(definition.rest)


def display_directive(directive):
    return "#" + directive.keyword + (" " + directive.rest if directive.rest else "")


def classify_directives(directives, guard_present):
    """回傳 ([(行, 常數名稱)], [(行, 指令文字)])：define 與要人判斷的指令；include 與 guard 本身不列。"""
    defines = []
    checks = []
    open_conditionals = [True] if guard_present else []
    for position, directive in enumerate(directives):
        is_guard_directive = guard_present and position < GUARD_DIRECTIVE_COUNT
        if is_guard_directive or directive.keyword == "include":
            continue
        if directive.keyword == "define":
            defines.append((directive.line, first_word(directive.rest)))
            continue
        if directive.keyword in CONDITIONAL_OPENERS:
            open_conditionals.append(False)
        closes_guard = directive.keyword == "endif" and open_conditionals and open_conditionals.pop()
        if not closes_guard:
            checks.append((directive.line, display_directive(directive)))
    return defines, checks


class DeclarationScanner:
    """依頂層大括號深度與 ; 把程式文字切成宣告；extern "C" { } 的大括號不算一層。"""

    def __init__(self):
        self.declarations = []
        self.head = ""
        self.start_line = 1
        self.line = 1
        self.brace_depth = 0
        self.before_brace = ""
        self.extern_c_depth = 0

    def scan(self, code):
        for char in code:
            self.feed(char)
        self.finish(False)
        return self.declarations

    def feed(self, char):
        if char == "{":
            self.open_brace()
        elif char == "}":
            self.close_brace()
        elif self.brace_depth == 0 and char == ";":
            self.finish(False)
        elif self.brace_depth == 0:
            self.append(char)
        if char == "\n":
            self.line += 1

    def append(self, char):
        if not self.head and char.isspace():
            return
        if not self.head:
            self.start_line = self.line
        self.head += char

    def open_brace(self):
        if self.brace_depth == 0:
            if re.sub(r"\s+", "", self.head) == EXTERN_C_HEAD.replace(" ", ""):
                self.declarations.append(Declaration(self.start_line, EXTERN_C_HEAD, False))
                self.head = ""
                self.extern_c_depth += 1
                return
            self.before_brace = self.head
            self.head += "{}"
        self.brace_depth += 1

    def close_brace(self):
        if self.brace_depth == 0:
            self.extern_c_depth = max(self.extern_c_depth - 1, 0)
            self.head = ""
            return
        self.brace_depth -= 1
        if self.brace_depth == 0 and self.before_brace.rstrip().endswith(")"):
            self.head = self.before_brace
            self.finish(True)

    def finish(self, has_body):
        text = re.sub(r"\s+", " ", self.head).strip()
        if text:
            self.declarations.append(Declaration(self.start_line, text, has_body))
        self.head = ""


def function_name(head):
    prefix = head[:head.index("(")]
    words = WORD_PATTERN.findall(prefix)
    return words[-1] if words else head


def variable_name(head):
    declarator = ARRAY_SUFFIX_PATTERN.sub("", head.split("=")[0])
    words = WORD_PATTERN.findall(declarator)
    return words[-1] if words else head


def type_name(head):
    pointer = FUNCTION_POINTER_PATTERN.match(head)
    if pointer:
        return pointer.group(1)
    tag = TAG_NAME_PATTERN.match(head)
    if tag and not TYPEDEF_PATTERN.match(head):
        return tag.group(1)
    declarator = ARRAY_SUFFIX_PATTERN.sub("", head.replace("{}", " "))
    words = WORD_PATTERN.findall(declarator)
    return words[-1] if words else head


def split_parameters(head):
    """第一組括號裡的參數；巢狀括號與方括號裡的逗號不切（函式指標參數算 1 個）。"""
    open_index = head.index("(")
    depth = 0
    close_index = len(head)
    for index in range(open_index, len(head)):
        depth += {"(": 1, ")": -1}.get(head[index], 0)
        if depth == 0:
            close_index = index
            break
    parameters = []
    current = ""
    nested = 0
    for char in head[open_index + 1:close_index]:
        nested += {"(": 1, "[": 1, ")": -1, "]": -1}.get(char, 0)
        if char == "," and nested == 0:
            parameters.append(current.strip())
            current = ""
        else:
            current += char
    parameters.append(current.strip())
    return [] if parameters in ([""], ["void"]) else parameters


def is_function_declaration(head):
    open_index = head.find("(")
    equals_index = head.find("=")
    return open_index != -1 and (equals_index == -1 or open_index < equals_index)


def classify(declaration):
    head = declaration.head
    if head == EXTERN_C_HEAD:
        return Classified(declaration, "extern_c", head, [])
    if declaration.has_body:
        return Classified(declaration, "function_body", function_name(head), [])
    if TYPEDEF_PATTERN.match(head) or TAG_DEFINITION_PATTERN.match(head):
        return Classified(declaration, "type", type_name(head), [])
    if FORWARD_TAG_PATTERN.match(head):
        return Classified(declaration, "other", head, [])
    pointer = FUNCTION_POINTER_PATTERN.match(head)
    if pointer:
        return Classified(declaration, "variable", pointer.group(1), [])
    if is_function_declaration(head):
        return Classified(declaration, "function", function_name(head), split_parameters(head))
    return Classified(declaration, "variable", variable_name(head), [])


def const_pointer_user(type_name_text, functions):
    """第一個把這個型別當 const 指標參數的函式名稱；沒有時回傳 None。"""
    name = re.escape(type_name_text)
    pattern = re.compile(rf"\bconst\s+(?:struct\s+)?{name}\s*\*|\b(?:struct\s+)?{name}\s+const\s*\*")
    for function, parameters in functions:
        if any(pattern.search(parameter) for parameter in parameters):
            return function
    return None


def type_entry(item, functions):
    line = item.declaration.line
    if STRUCT_WORD_PATTERN.search(item.declaration.head):
        user = const_pointer_user(item.name, functions)
        if user:
            return Entry(line, SEVERITY_CHECK, f"型別定義: {item.name} (用在 const 指標參數: {user})")
    return Entry(line, SEVERITY_FAIL, f"型別定義: {item.name}")


def function_entries(item):
    count = len(item.parameters)
    if count <= MAX_PARAMETER_COUNT:
        return []
    message = f"參數超過 {MAX_PARAMETER_COUNT} 個: {item.name} ({count} 個)"
    return [Entry(item.declaration.line, SEVERITY_FAIL, message)]


def declaration_entries(declarations):
    items = [classify(declaration) for declaration in declarations]
    functions = [(item.name, item.parameters) for item in items if item.kind == "function"]
    entries = []
    for item in items:
        line = item.declaration.line
        if item.kind == "extern_c":
            entries.append(Entry(line, SEVERITY_CHECK, f"其他: {EXTERN_C_HEAD}"))
        elif item.kind == "function_body":
            entries.append(Entry(line, SEVERITY_FAIL, f"函式本體: {item.name}"))
        elif item.kind == "type":
            entries.append(type_entry(item, functions))
        elif item.kind == "variable":
            entries.append(Entry(line, SEVERITY_FAIL, f"變數: {item.name}"))
        elif item.kind == "function":
            entries.extend(function_entries(item))
        else:
            entries.append(Entry(line, SEVERITY_CHECK, f"其他: {item.name}"))
    return entries


def comment_blocks(text, cleaned):
    """整行都是註解的連續區塊 [(起始行, 結束行)]；程式後面的行尾註解不算。"""
    code_lines = cleaned.split("\n")

    def has_code(line):
        return 1 <= line <= len(code_lines) and code_lines[line - 1].strip() != ""

    blocks = []
    for start, end in comment_spans(text):
        if has_code(start) or has_code(end):
            continue
        if blocks and start <= blocks[-1][1] + 1:
            blocks[-1] = (blocks[-1][0], max(blocks[-1][1], end))
        else:
            blocks.append((start, end))
    return [(start, end, has_code(end + 1)) for start, end in blocks]


def comment_entries(text, cleaned):
    """對外函式的說明不超過 MAX_COMMENT_LINES 行；沒有接著宣告的多行註解是模組說明，放 .c。"""
    entries = []
    for start, end, attached in comment_blocks(text, cleaned):
        count = end - start + 1
        if count >= MODULE_COMMENT_MIN_LINES and not attached:
            entries.append(Entry(start, SEVERITY_CHECK, f"註解: 模組說明（{count} 行，沒有接著宣告）放 .c"))
        elif count > MAX_COMMENT_LINES:
            message = f"註解: {count} 行，超過 {MAX_COMMENT_LINES} 行（只寫呼叫者要知道的約定）"
            entries.append(Entry(start, SEVERITY_CHECK, message))
    return entries


def header_findings(relative_path, text):
    """回傳一個標頭檔的輸出行（FAIL、CHECK、INFO），不含摘要；FAIL／CHECK 依行號排序。"""
    text = text.replace("\r\n", "\n")
    cleaned = strip_comments(text)
    directives, code = extract_directives(cleaned)
    guard_present = has_include_guard(directives)
    defines, checks = classify_directives(directives, guard_present)
    declarations = DeclarationScanner().scan(code)

    entries = []
    if not guard_present:
        entries.append(Entry(GUARD_MISSING_LINE, SEVERITY_FAIL, "沒有 include guard"))
    entries.extend(Entry(line, SEVERITY_CHECK, f"前置處理指令: {directive_text}")
                   for line, directive_text in checks)
    entries.extend(declaration_entries(declarations))
    entries.extend(comment_entries(text, cleaned))
    is_constant_header = bool(defines) and not checks and not declarations
    if not is_constant_header:
        entries.extend(Entry(line, SEVERITY_FAIL, f"常數: {name}") for line, name in defines)

    lines = [f"{entry.severity} {relative_path}:{entry.line}: {entry.message}"
             for entry in sorted(entries, key=lambda entry: entry.line)]
    if is_constant_header:
        lines.append(CONSTANT_HEADER_INFO.format(path=relative_path))
    return lines


def source_users(repo_root, name, config):
    """HEAD 上程式碼（不含註解）用到 name 的 .c，不算 test_dirs。"""
    output = check_changes.run_git(repo_root, "grep", "-l", "-w", "-z", "-e", name, "HEAD", "--", "*.c")
    paths = [entry.split(":", 1)[1] for entry in (output or "").split("\0") if entry]
    test_dirs = config.get("test_dirs", [])
    used_word = re.compile(rf"\b{re.escape(name)}\b")
    return [path for path in paths
            if not any(fnmatch.fnmatchcase(path, pattern) for pattern in test_dirs)
            and used_word.search(strip_comments(check_changes.run_git(repo_root, "show", f"HEAD:{path}") or ""))]


def constant_user_lines(repo_root, relative_path, text, config):
    """常數標頭裡，使用的 .c 少於兩個的常數；同一標頭裡用來組成其他常數的不列。"""
    cleaned = strip_comments(text.replace("\r\n", "\n"))
    directives, _ = extract_directives(cleaned)
    defines, _ = classify_directives(directives, has_include_guard(directives))
    bodies = [directive.rest for directive in directives if directive.keyword == "define"]
    lines = []
    for line, name in defines:
        used_word = re.compile(rf"\b{re.escape(name)}\b")
        if sum(1 for body in bodies if used_word.search(body)) > 1:
            continue
        count = len(source_users(repo_root, name, config))
        if count < MIN_CONSTANT_USERS:
            lines.append(f"{SEVERITY_CHECK} {relative_path}:{line}: 常數只有 {count} 個 .c 使用: {name}")
    return lines


def is_header_to_check(relative_path, config):
    if not relative_path.lower().endswith(HEADER_EXTENSION):
        return False
    if not check_changes.is_checked_path(relative_path, config):
        return False
    skipped = (config.get("test_dirs", []) + config.get("generated_headers", [])
               + config.get("vendor_headers", []))
    return not any(fnmatch.fnmatchcase(relative_path, pattern) for pattern in skipped)


def load_checked_config(repo_root):
    try:
        config = check_changes.load_config(repo_root)
    except (OSError, ValueError) as error:
        raise CheckError(f"讀不了 {check_changes.CONFIG_FILE_NAME}: {error}") from error
    if config is None:
        raise CheckError(f"找不到 {check_changes.CONFIG_FILE_NAME}（{repo_root}）")
    return config


def changed_headers(repo_root, base, config):
    if check_changes.run_git(repo_root, "rev-parse", "--is-inside-work-tree") is None:
        raise CheckError(f"不是 git repo: {repo_root}")
    if check_changes.run_git(repo_root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}") is None:
        raise CheckError(f"--base 解析不了: {base}")
    output = check_changes.run_git(repo_root, "diff", "--name-only", "-z", "--diff-filter=AMR",
                                   f"{base}...HEAD")
    if output is None:
        raise CheckError(f"git diff 失敗: {base}...HEAD")
    return sorted(path for path in output.split("\0") if path and is_header_to_check(path, config))


def collect_findings(repo_root, base):
    config = load_checked_config(repo_root)
    paths = changed_headers(repo_root, base, config)
    lines = []
    for path in paths:
        text = check_changes.run_git(repo_root, "show", f"HEAD:{path}")
        if text is None:
            raise CheckError(f"讀不到 HEAD:{path}")
        findings = header_findings(path, text)
        lines.extend(findings)
        if CONSTANT_HEADER_INFO.format(path=path) in findings:
            lines.extend(constant_user_lines(repo_root, path, text, config))
    return paths, lines


def main(argv):
    parser = argparse.ArgumentParser(description="檢查分支改到的 .h 是否只放對外的函式宣告")
    parser.add_argument("--repo", required=True, help="repo 根目錄")
    parser.add_argument("--base", required=True, help="分支的基準（commit、分支或 tag）")
    arguments = parser.parse_args(argv)
    try:
        paths, lines = collect_findings(Path(arguments.repo).resolve(), arguments.base)
    except CheckError as error:
        print(f"check_headers: {error}", file=sys.stderr)
        return EXIT_ERROR
    fail_count = sum(1 for line in lines if line.startswith(SEVERITY_FAIL + " "))
    check_count = sum(1 for line in lines if line.startswith(SEVERITY_CHECK + " "))
    for line in lines:
        print(line)
    print(SUMMARY_FORMAT.format(count=len(paths), fail=fail_count, check=check_count))
    return EXIT_FOUND if fail_count + check_count > 0 else EXIT_PASS


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
