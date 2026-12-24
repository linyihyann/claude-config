"""check_headers.py 的測試。

執行：python -m unittest discover -s ~/.claude/skills/coding-rules/tools -p "test_check_headers.py"

依據：coding-rules-production 的「標頭檔只放對外的函式」與「函式的參數與行為」（對外函式參數不超過 4 個）。
解析類測試直接呼叫 header_findings()；選檔與結束碼的測試在暫存 git repo 裡執行 CLI。
預期的輸出字串都寫字面值。
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK_HEADERS = Path(__file__).resolve().parent / "check_headers.py"
HEADER_PATH = "fw/a.h"
EXIT_PASS = 0
EXIT_FOUND = 1
EXIT_ERROR = 2
CONFIG = {
    "cppcheck_projects": [{"project_dir": "fw", "build_configuration": "Debug"}],
    "exclude": ["fw/Drivers/*"],
    "test_dirs": ["fw/test/*"],
    "generated_headers": ["fw/Core/Inc/main.h"],
    "vendor_headers": ["fw/Core/radio/inc/radio.h"],
}
CLEAN_HEADER = "#ifndef X_H\n#define X_H\nvoid f(int a);\n#endif\n"
TYPEDEF_HEADER = "#ifndef X_H\n#define X_H\ntypedef uint8_t byte_t;\nvoid f(int a);\n#endif\n"
BASE_MOD_HEADER = (
    "#ifndef MOD_H\n#define MOD_H\ntypedef struct { uint8_t x; } untouched_t;\n"
    "void first(int a);\nvoid second(int a);\n#endif\n"
)
SUMMARY_NO_FINDINGS = "check_headers: 檢查 1 個 .h，FAIL 0，CHECK 0"
SUMMARY_NO_HEADERS = "check_headers: 檢查 0 個 .h，FAIL 0，CHECK 0"
INFO_CONSTANT_HEADER = "INFO fw/consts.h: 常數標頭: 確認每個常數有兩個以上的 .c 使用"

sys.path.insert(0, str(CHECK_HEADERS.parent))
import check_headers  # noqa: E402  要先把 tools/ 加進搜尋路徑


def guarded(*body_lines):
    """include guard 包住 body；body 的第 1 行是檔案的第 4 行。"""
    return "\n".join(["#ifndef A_H", "#define A_H", "", *body_lines, "", "#endif", ""])


def git(repo, *arguments):
    return subprocess.run(["git", *arguments], cwd=repo, capture_output=True,
                          text=True, check=True).stdout.strip()


def write_file(repo, relative_path, text):
    target = Path(repo) / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(text.encode("utf-8"))


def init_repo(repo, with_config=True):
    Path(repo).mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "test")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "core.autocrlf", "false")
    if with_config:
        write_file(repo, ".coding-rules.json", json.dumps(CONFIG))
    write_file(repo, "fw/mod.h", BASE_MOD_HEADER)
    write_file(repo, "fw/clean.h", CLEAN_HEADER)
    write_file(repo, "fw/old.h", TYPEDEF_HEADER)
    write_file(repo, "fw/gone.h", TYPEDEF_HEADER)
    write_file(repo, "fw/src.c", "void f(int a) { (void)a; }\n")
    for guarded_path in ("fw/Drivers/drv.h", "fw/test/t.h", "fw/Core/Inc/main.h", "other/out.h"):
        write_file(repo, guarded_path, CLEAN_HEADER)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "base")
    return git(repo, "rev-parse", "HEAD")


def run_check(repo, base):
    return subprocess.run([sys.executable, str(CHECK_HEADERS), "--repo", str(repo), "--base", base],
                          capture_output=True, text=True, encoding="utf-8", check=False)


class ParseTestCase(unittest.TestCase):
    def assert_findings(self, expected, text):
        self.assertEqual(expected, check_headers.header_findings(HEADER_PATH, text))


class CleanHeaderTest(ParseTestCase):
    def test_header_with_only_guard_include_comments_and_short_declarations_has_no_findings(self):
        text = guarded("#include <stdint.h>", "/* 說明 */", "// 說明", "uint8_t f(uint8_t a, uint8_t b);",
                       "void g(void);")
        self.assert_findings([], text)

    def test_declaration_with_exactly_four_parameters_is_not_listed(self):
        self.assert_findings([], guarded("void f(int a, int b, int c, int d);"))

    def test_void_and_empty_parameter_lists_are_not_listed(self):
        self.assert_findings([], guarded("void f(void);", "void g();"))

    def test_array_parameter_counts_as_one(self):
        self.assert_findings([], guarded("void f(uint8_t out[LEN], uint8_t in[LEN], int a, int b);"))

    def test_function_pointer_parameter_counts_as_one(self):
        self.assert_findings([], guarded("void f(void (*cb)(uint8_t a, uint8_t b), int p, int q, int r);"))


class ParameterCountTest(ParseTestCase):
    def test_declaration_with_five_parameters_fails(self):
        self.assert_findings(["FAIL fw/a.h:4: 參數超過 4 個: f (5 個)"],
                             guarded("void f(int a, int b, int c, int d, int e);"))

    def test_function_pointer_parameter_plus_four_plain_parameters_fails(self):
        text = guarded("void f(void (*cb)(uint8_t a, uint8_t b), int p, int q, int r, int s);")
        self.assert_findings(["FAIL fw/a.h:4: 參數超過 4 個: f (5 個)"], text)

    def test_multiline_declaration_reports_the_line_where_it_starts(self):
        text = guarded("void f(int a,", "       int b,", "       int c,", "       int d,", "       int e);")
        self.assert_findings(["FAIL fw/a.h:4: 參數超過 4 個: f (5 個)"], text)


class CommentTest(ParseTestCase):
    def test_comments_are_ignored_and_line_numbers_stay_correct_after_a_multiline_comment(self):
        text = guarded(
            "/* #define X 1",
            "   typedef struct { int a; } hidden_t;",
            "   void hidden(int a, int b, int c, int d, int e);",
            "*/",
            "// #define Y 2",
            "// typedef int hidden2_t;",
            "void ok(void); /* ; ( */",
            "void bad(int a, int b, int c, int d, int e);",
        )
        self.assert_findings(["FAIL fw/a.h:11: 參數超過 4 個: bad (5 個)"], text)


def comment_lines(count, prefix="/* "):
    """count 行的註解：預設是一個 /* */ 區塊，prefix 不是 "/* " 時是 count 行的 // 註解。"""
    if prefix != "/* ":
        return [f"// line {number}" for number in range(count)]
    lines = [f"   line {number}" for number in range(count)]
    lines[0] = "/* line 0"
    lines[-1] += " */"
    return lines


class CommentLengthTest(ParseTestCase):
    """依據：coding-rules 的「對外函式的說明」：4～6 行，內部步驟與模組說明放 .c（使用者 2026-12-17 決定上限 6 行）。"""

    def test_block_comment_of_six_lines_before_a_declaration_is_not_listed(self):
        self.assert_findings([], guarded(*comment_lines(6), "void f(void);"))

    def test_block_comment_of_seven_lines_before_a_declaration_is_listed_at_its_first_line(self):
        expected = ["CHECK fw/a.h:4: 註解: 7 行，超過 6 行（只寫呼叫者要知道的約定）"]
        self.assert_findings(expected, guarded(*comment_lines(7), "void f(void);"))

    def test_run_of_seven_line_comments_counts_as_one_block(self):
        expected = ["CHECK fw/a.h:4: 註解: 7 行，超過 6 行（只寫呼叫者要知道的約定）"]
        self.assert_findings(expected, guarded(*comment_lines(7, prefix="// "), "void f(void);"))

    def test_run_of_six_line_comments_is_not_listed(self):
        self.assert_findings([], guarded(*comment_lines(6, prefix="// "), "void f(void);"))

    def test_blank_lines_inside_one_block_comment_count_as_lines(self):
        text = guarded("/* a", "", "   b", "", "   c", "", "   d */", "void f(void);")
        expected = ["CHECK fw/a.h:4: 註解: 7 行，超過 6 行（只寫呼叫者要知道的約定）"]
        self.assert_findings(expected, text)

    def test_long_comment_before_an_include_is_listed(self):
        expected = ["CHECK fw/a.h:4: 註解: 7 行，超過 6 行（只寫呼叫者要知道的約定）"]
        self.assert_findings(expected, guarded(*comment_lines(7), "#include <stdint.h>", "void f(void);"))

    def test_two_line_comment_separated_from_the_next_line_by_a_blank_is_a_module_description(self):
        text = guarded("/* a", "   b */", "", "void f(void);")
        self.assert_findings(["CHECK fw/a.h:4: 註解: 模組說明（2 行，沒有接著宣告）放 .c"], text)

    def test_long_comment_separated_by_a_blank_is_listed_once_as_a_module_description(self):
        text = guarded(*comment_lines(17), "", "void f(void);")
        self.assert_findings(["CHECK fw/a.h:4: 註解: 模組說明（17 行，沒有接著宣告）放 .c"], text)

    def test_single_line_comment_separated_by_a_blank_is_not_listed(self):
        self.assert_findings([], guarded("/* section */", "", "void f(void);"))

    def test_trailing_comments_after_code_are_not_blocks(self):
        text = guarded("void f(void); /* a */", "void g(void); /* b", "               c */", "void h(void);")
        self.assert_findings([], text)

    def test_comment_findings_are_sorted_with_other_findings_by_line(self):
        text = guarded("void f(int a, int b, int c, int d, int e);", "", *comment_lines(7), "void g(void);")
        expected = ["FAIL fw/a.h:4: 參數超過 4 個: f (5 個)",
                    "CHECK fw/a.h:6: 註解: 7 行，超過 6 行（只寫呼叫者要知道的約定）"]
        self.assert_findings(expected, text)


class TypeDefinitionTest(ParseTestCase):
    def test_output_struct_used_only_by_non_const_pointer_fails(self):
        text = guarded("typedef struct {", "    uint8_t value;", "} parsed_t;",
                       "bool parse(const uint8_t *frame, parsed_t *out);")
        self.assert_findings(["FAIL fw/a.h:4: 型別定義: parsed_t"], text)

    def test_struct_used_as_const_pointer_parameter_is_check_with_function_name(self):
        text = guarded("typedef struct {", "    uint8_t value;", "} parsed_t;",
                       "bool parse(const parsed_t *input);")
        self.assert_findings(["CHECK fw/a.h:4: 型別定義: parsed_t (用在 const 指標參數: parse)"], text)

    def test_struct_used_as_trailing_const_pointer_parameter_is_check(self):
        text = guarded("typedef struct {", "    uint8_t value;", "} parsed_t;",
                       "bool parse(parsed_t const *input);")
        self.assert_findings(["CHECK fw/a.h:4: 型別定義: parsed_t (用在 const 指標參數: parse)"], text)

    def test_first_function_using_the_const_pointer_is_named(self):
        text = guarded("typedef struct {", "    uint8_t value;", "} parsed_t;",
                       "bool parse(const parsed_t *input);", "bool dump(const parsed_t *input);")
        self.assert_findings(["CHECK fw/a.h:4: 型別定義: parsed_t (用在 const 指標參數: parse)"], text)

    def test_enum_tagged_struct_function_pointer_and_alias_typedefs_each_fail_with_their_name(self):
        text = guarded(
            "typedef enum {",
            "    MODE_A,",
            "    MODE_B",
            "} run_mode_t;",
            "struct frame_tag {",
            "    uint8_t len;",
            "};",
            "typedef void (*callback_t)(uint8_t code);",
            "typedef uint8_t byte_alias_t;",
            "typedef union {",
            "    uint8_t bytes[4];",
            "} word_t;",
        )
        self.assert_findings([
            "FAIL fw/a.h:4: 型別定義: run_mode_t",
            "FAIL fw/a.h:8: 型別定義: frame_tag",
            "FAIL fw/a.h:11: 型別定義: callback_t",
            "FAIL fw/a.h:12: 型別定義: byte_alias_t",
            "FAIL fw/a.h:13: 型別定義: word_t",
        ], text)

    def test_typedef_struct_without_spaces_around_brace_fails_with_the_alias_name(self):
        text = guarded("typedef struct{", "    uint8_t ip_1;", "}MQTT_CONFG_t;")
        self.assert_findings(["FAIL fw/a.h:4: 型別定義: MQTT_CONFG_t"], text)

    def test_single_line_typedef_enum_without_spaces_fails_with_the_alias_name(self):
        text = guarded("typedef enum{A,B}Mode_t;")
        self.assert_findings(["FAIL fw/a.h:4: 型別定義: Mode_t"], text)

    def test_nested_enum_member_in_typedef_struct_is_not_listed_separately(self):
        text = guarded("typedef struct{", "    uint8_t id;", "    enum {", "        MODE_A,", "        MODE_B",
                       "    }mode;", "}Outer_t;")
        self.assert_findings(["FAIL fw/a.h:4: 型別定義: Outer_t"], text)

    def test_tagged_struct_without_typedef_and_without_space_before_brace_fails_with_the_tag(self):
        text = guarded("struct Tag{", "    uint8_t len;", "};")
        self.assert_findings(["FAIL fw/a.h:4: 型別定義: Tag"], text)

    def test_typedef_struct_with_tag_and_without_spaces_fails_with_the_alias_name(self):
        text = guarded("typedef struct Tag{", "    uint8_t len;", "}Name_t;")
        self.assert_findings(["FAIL fw/a.h:4: 型別定義: Name_t"], text)


class ConstantTest(ParseTestCase):
    def test_object_and_function_like_macros_in_a_function_header_fail(self):
        text = guarded("#define MAX_LEN 8", "#define SQUARE(x) ((x) * (x))", "void f(void);")
        self.assert_findings(["FAIL fw/a.h:4: 常數: MAX_LEN", "FAIL fw/a.h:5: 常數: SQUARE"], text)

    def test_continued_define_counts_once_and_later_line_numbers_stay_correct(self):
        text = guarded("#define LONG_MACRO(a, b) \\", "    ((a) + \\", "     (b))",
                       "void bad(int a, int b, int c, int d, int e);")
        self.assert_findings(["FAIL fw/a.h:4: 常數: LONG_MACRO",
                              "FAIL fw/a.h:7: 參數超過 4 個: bad (5 個)"], text)


class VariableTest(ParseTestCase):
    def test_extern_variable_fails(self):
        self.assert_findings(["FAIL fw/a.h:4: 變數: g_count"], guarded("extern uint8_t g_count;"))

    def test_array_variable_without_extern_fails(self):
        self.assert_findings(["FAIL fw/a.h:4: 變數: table"], guarded("uint8_t table[8];"))

    def test_function_pointer_variable_is_a_variable_not_a_declaration(self):
        self.assert_findings(["FAIL fw/a.h:4: 變數: hook"], guarded("extern void (*hook)(void);"))


class FunctionBodyTest(ParseTestCase):
    def test_static_inline_function_with_body_fails_once(self):
        text = guarded("static inline uint8_t twice(uint8_t value)", "{", "    uint8_t result = value * 2U;",
                       "    return result;", "}", "void ok(void);")
        self.assert_findings(["FAIL fw/a.h:4: 函式本體: twice"], text)


class PreprocessorTest(ParseTestCase):
    def test_cplusplus_wrapper_gives_two_directive_checks_and_one_extern_c(self):
        text = guarded("#ifdef __cplusplus", 'extern "C" {', "}", "#endif", "void ok(void);")
        self.assert_findings([
            "CHECK fw/a.h:4: 前置處理指令: #ifdef __cplusplus",
            'CHECK fw/a.h:5: 其他: extern "C"',
            "CHECK fw/a.h:7: 前置處理指令: #endif",
        ], text)

    def test_conditional_pragma_undef_and_error_directives_are_checks(self):
        text = guarded("#if defined(X)", "#elif defined(Y)", "#else", "#error no", "#endif", "#undef Z",
                       "#pragma pack(1)")
        self.assert_findings([
            "CHECK fw/a.h:4: 前置處理指令: #if defined(X)",
            "CHECK fw/a.h:5: 前置處理指令: #elif defined(Y)",
            "CHECK fw/a.h:6: 前置處理指令: #else",
            "CHECK fw/a.h:7: 前置處理指令: #error no",
            "CHECK fw/a.h:8: 前置處理指令: #endif",
            "CHECK fw/a.h:9: 前置處理指令: #undef Z",
            "CHECK fw/a.h:10: 前置處理指令: #pragma pack(1)",
        ], text)


class IncludeGuardTest(ParseTestCase):
    def test_header_without_any_directive_has_no_guard(self):
        self.assert_findings(["FAIL fw/a.h:1: 沒有 include guard"], "void f(void);\n")

    def test_header_starting_with_include_has_no_guard(self):
        self.assert_findings(["FAIL fw/a.h:1: 沒有 include guard"], "#include <stdint.h>\nvoid f(void);\n")

    def test_pragma_once_alone_is_no_guard_plus_pragma_check(self):
        self.assert_findings(["FAIL fw/a.h:1: 沒有 include guard", "CHECK fw/a.h:2: 前置處理指令: #pragma once"],
                             "/* x */\n#pragma once\nvoid f(void);\n")

    def test_mismatched_guard_names_are_no_guard_with_ifndef_check_and_define_fail(self):
        findings = check_headers.header_findings(
            HEADER_PATH, "/* x */\n#ifndef A_H\n#define B_H\nvoid f(void);\n#endif\n")
        self.assertIn("FAIL fw/a.h:1: 沒有 include guard", findings)
        self.assertIn("CHECK fw/a.h:2: 前置處理指令: #ifndef A_H", findings)
        self.assertIn("FAIL fw/a.h:3: 常數: B_H", findings)


class ConstantHeaderTest(ParseTestCase):
    def test_header_with_only_guard_defines_includes_and_comments_gets_only_info(self):
        text = ("#ifndef A_H\n#define A_H\n/* 常數 */\n#include <stdint.h>\n#define MAX_A 1\n"
                "#define MAX_B 2\n#endif\n")
        self.assert_findings(["INFO fw/a.h: 常數標頭: 確認每個常數有兩個以上的 .c 使用"], text)


class OrderTest(ParseTestCase):
    def test_findings_of_different_kinds_are_sorted_by_line(self):
        text = guarded("void bad(int a, int b, int c, int d, int e);", "#define X 1", "typedef uint8_t byte_t;",
                       "extern uint8_t g_value;", "#pragma pack(1)")
        self.assert_findings([
            "FAIL fw/a.h:4: 參數超過 4 個: bad (5 個)",
            "FAIL fw/a.h:5: 常數: X",
            "FAIL fw/a.h:6: 型別定義: byte_t",
            "FAIL fw/a.h:7: 變數: g_value",
            "CHECK fw/a.h:8: 前置處理指令: #pragma pack(1)",
        ], text)


class CliTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        self.base = init_repo(self.repo)

    def tearDown(self):
        self.temp_dir.cleanup()

    def check(self):
        return run_check(self.repo, self.base)

    def write(self, relative_path, text):
        write_file(self.repo, relative_path, text)

    def commit(self, message="branch change"):
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", message)


class SelectionTest(CliTestCase):
    def test_untouched_violations_in_a_changed_header_are_listed_too(self):
        self.write("fw/mod.h", BASE_MOD_HEADER.replace("void first(int a);", "void first(int a, int b);"))
        self.commit()
        result = self.check()
        self.assertEqual(["FAIL fw/mod.h:3: 型別定義: untouched_t",
                          "check_headers: 檢查 1 個 .h，FAIL 1，CHECK 0"], result.stdout.splitlines())
        self.assertEqual(EXIT_FOUND, result.returncode)

    def test_header_not_changed_by_the_branch_is_not_listed(self):
        self.write("fw/clean.h", CLEAN_HEADER.replace("void f(int a);", "void f(int a, int b);"))
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_FINDINGS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_deleted_header_is_not_listed_and_does_not_error(self):
        git(self.repo, "rm", "-q", "fw/gone.h")
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_HEADERS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)
        self.assertEqual("", result.stderr)

    def test_header_matching_exclude_is_not_checked(self):
        self.write("fw/Drivers/drv.h", TYPEDEF_HEADER)
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_HEADERS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_header_in_test_dirs_is_not_checked(self):
        self.write("fw/test/t.h", TYPEDEF_HEADER)
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_HEADERS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_generated_header_is_not_checked(self):
        self.write("fw/Core/Inc/main.h", TYPEDEF_HEADER)
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_HEADERS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_vendor_header_is_not_checked(self):
        self.write("fw/Core/radio/inc/radio.h", TYPEDEF_HEADER)
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_HEADERS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_team_header_beside_vendor_header_is_checked(self):
        self.write("fw/Core/radio/inc/radio.h", TYPEDEF_HEADER)
        self.write("fw/Core/radio/inc/lora_app.h", TYPEDEF_HEADER)
        self.commit()
        result = self.check()
        self.assertEqual(["FAIL fw/Core/radio/inc/lora_app.h:3: 型別定義: byte_t",
                          "check_headers: 檢查 1 個 .h，FAIL 1，CHECK 0"], result.stdout.splitlines())
        self.assertEqual(EXIT_FOUND, result.returncode)

    def test_header_outside_project_dir_is_not_checked(self):
        self.write("other/out.h", TYPEDEF_HEADER)
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_HEADERS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_changed_c_file_is_not_checked(self):
        self.write("fw/src.c", "typedef int c_type_t;\nvoid f(int a) { (void)a; }\n")
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_HEADERS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_uncommitted_working_tree_changes_are_not_read(self):
        self.write("fw/clean.h", CLEAN_HEADER.replace("void f(int a);", "void f(int a, int b);"))
        self.commit()
        self.write("fw/clean.h", TYPEDEF_HEADER)
        result = self.check()
        self.assertEqual([SUMMARY_NO_FINDINGS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_branch_without_header_changes_reports_zero_headers(self):
        result = self.check()
        self.assertEqual([SUMMARY_NO_HEADERS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_files_are_listed_in_path_order(self):
        self.write("fw/b.h", TYPEDEF_HEADER)
        self.commit("add b")
        self.write("fw/a.h", TYPEDEF_HEADER)
        self.commit("add a")
        result = self.check()
        self.assertEqual(["FAIL fw/a.h:3: 型別定義: byte_t", "FAIL fw/b.h:3: 型別定義: byte_t",
                          "check_headers: 檢查 2 個 .h，FAIL 2，CHECK 0"], result.stdout.splitlines())

    def test_repo_path_with_a_space_works(self):
        spaced_repo = self.repo / "a b"
        spaced_base = init_repo(spaced_repo)
        write_file(spaced_repo, "fw/new.h", TYPEDEF_HEADER)
        git(spaced_repo, "add", ".")
        git(spaced_repo, "commit", "-q", "-m", "add new")
        result = run_check(spaced_repo, spaced_base)
        self.assertEqual(["FAIL fw/new.h:3: 型別定義: byte_t",
                          "check_headers: 檢查 1 個 .h，FAIL 1，CHECK 0"], result.stdout.splitlines())
        self.assertEqual(EXIT_FOUND, result.returncode)


class ConstantUserTest(CliTestCase):
    HEADER = "#ifndef A_H\n#define A_H\n#define LIMIT_LEN 8\n#endif\n"
    TOO_FEW = "CHECK fw/a.h:3: 常數只有 {count} 個 .c 使用: LIMIT_LEN"

    def checked_lines(self, **sources):
        self.write("fw/a.h", self.HEADER)
        for name, body in sources.items():
            self.write(f"fw/{name}.c", body)
        self.commit()
        return [line for line in self.check().stdout.splitlines() if line.startswith("CHECK ")]

    def test_constant_used_by_one_source_is_check(self):
        lines = self.checked_lines(one="int f(void) { return LIMIT_LEN; }\n")
        self.assertEqual([self.TOO_FEW.format(count=1)], lines)

    def test_constant_used_by_no_source_is_check(self):
        self.assertEqual([self.TOO_FEW.format(count=0)], self.checked_lines())

    def test_constant_used_by_two_sources_is_not_listed(self):
        lines = self.checked_lines(one="int f(void) { return LIMIT_LEN; }\n",
                                   two="int g(void) { return LIMIT_LEN; }\n")
        self.assertEqual([], lines)

    def test_name_in_a_comment_is_not_a_use(self):
        lines = self.checked_lines(one="int f(void) { return LIMIT_LEN; }\n",
                                   two="/* LIMIT_LEN */\nint g(void) { return 8; }\n")
        self.assertEqual([self.TOO_FEW.format(count=1)], lines)

    def test_longer_name_is_not_a_use(self):
        lines = self.checked_lines(one="int f(void) { return LIMIT_LEN; }\n",
                                   two="int g(void) { return LIMIT_LEN_MAX; }\n")
        self.assertEqual([self.TOO_FEW.format(count=1)], lines)

    def test_source_in_a_test_dir_is_not_counted(self):
        self.write("fw/test/t.c", "int h(void) { return LIMIT_LEN; }\n")
        lines = self.checked_lines(one="int f(void) { return LIMIT_LEN; }\n")
        self.assertEqual([self.TOO_FEW.format(count=1)], lines)

    def test_constant_building_another_constant_is_not_listed(self):
        self.HEADER = "#ifndef A_H\n#define A_H\n#define LIMIT_LEN 8\n#define FULL_LEN (LIMIT_LEN + 2)\n#endif\n"
        lines = self.checked_lines(one="int f(void) { return FULL_LEN; }\n",
                                   two="int g(void) { return FULL_LEN; }\n")
        self.assertEqual([], lines)


class ExitCodeTest(CliTestCase):
    def test_no_findings_exits_zero(self):
        self.write("fw/new.h", CLEAN_HEADER)
        self.commit()
        result = self.check()
        self.assertEqual([SUMMARY_NO_FINDINGS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_info_only_exits_zero_and_is_not_counted(self):
        self.write("fw/consts.h",
                   "#ifndef CONSTS_H\n#define CONSTS_H\n#define LIMIT_A 1\n#define LIMIT_B 2\n#endif\n")
        for name in ("one", "two"):
            self.write(f"fw/{name}.c", f"int {name}(void) {{ return LIMIT_A + LIMIT_B; }}\n")
        self.commit()
        result = self.check()
        self.assertEqual([INFO_CONSTANT_HEADER, SUMMARY_NO_FINDINGS], result.stdout.splitlines())
        self.assertEqual(EXIT_PASS, result.returncode)

    def test_check_only_exits_one(self):
        self.write("fw/new.h", "#ifndef NEW_H\n#define NEW_H\n#pragma pack(1)\nvoid f(int a);\n#endif\n")
        self.commit()
        result = self.check()
        self.assertEqual(["CHECK fw/new.h:3: 前置處理指令: #pragma pack(1)",
                          "check_headers: 檢查 1 個 .h，FAIL 0，CHECK 1"], result.stdout.splitlines())
        self.assertEqual(EXIT_FOUND, result.returncode)

    def test_summary_counts_fail_and_check_separately(self):
        self.write("fw/new.h", "#ifndef NEW_H\n#define NEW_H\ntypedef uint8_t byte_t;\n#define LIMIT 1\n"
                               "#pragma pack(1)\nvoid f(void);\n#endif\n")
        self.commit()
        result = self.check()
        self.assertEqual(["FAIL fw/new.h:3: 型別定義: byte_t", "FAIL fw/new.h:4: 常數: LIMIT",
                          "CHECK fw/new.h:5: 前置處理指令: #pragma pack(1)",
                          "check_headers: 檢查 1 個 .h，FAIL 2，CHECK 1"], result.stdout.splitlines())
        self.assertEqual(EXIT_FOUND, result.returncode)


class ErrorExitTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_missing_config_file_exits_two_with_a_reason(self):
        base = init_repo(self.repo, with_config=False)
        result = run_check(self.repo, base)
        self.assertEqual(EXIT_ERROR, result.returncode)
        self.assertNotEqual("", result.stderr.strip())

    def test_unresolvable_base_exits_two_with_a_reason(self):
        init_repo(self.repo)
        result = run_check(self.repo, "no-such-ref")
        self.assertEqual(EXIT_ERROR, result.returncode)
        self.assertNotEqual("", result.stderr.strip())

    def test_folder_that_is_not_a_git_repo_exits_two_with_a_reason(self):
        write_file(self.repo, ".coding-rules.json", json.dumps(CONFIG))
        result = run_check(self.repo, "HEAD")
        self.assertEqual(EXIT_ERROR, result.returncode)
        self.assertNotEqual("", result.stderr.strip())


if __name__ == "__main__":
    unittest.main()
