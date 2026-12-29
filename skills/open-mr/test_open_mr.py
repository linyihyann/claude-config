"""open_mr.py 的測試：python -m unittest skills/open-mr/test_open_mr.py

用真的 git repo（暫存資料夾）測，不連 GitLab。
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import open_mr  # noqa: E402

CHECKLIST = """# 開 MR 前的前置檢查

| 檢查 | 指令 | 什麼時候跑 |
|---|---|---|
| 工具版本 | `python tools/ci/checks.py toolchain` | 每個 MR |
| 主機端測試 | `python tools/ci/checks.py test` | 改 `.c`／`.h` |
| 每個測試都有 mutant | `python tools/ci/checks.py mutate --coverage` | 新增或改測試、mutant |
"""


PATH_CHECKLIST = """| 檢查 | 指令 | 什麼時候跑 |
|---|---|---|
| hook | `python -m unittest discover -s hooks` | 改路徑 `hooks/` |
| 工具 | `python -m unittest discover -s tools` | 改路徑 `tools/`、`install.ps1` |
"""
HOOKS_COMMAND = "python -m unittest discover -s hooks"
TOOLS_COMMAND = "python -m unittest discover -s tools"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(repo, *args):
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def commit(repo, path, text, message):
    full = os.path.join(repo, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)
    run(repo, "add", path)
    run(repo, "commit", "-q", "-m", message)
    return run(repo, "rev-parse", "HEAD")


def make_repo(tmp):
    run(tmp, "init", "-q", "-b", "main")
    run(tmp, "config", "user.name", "t")
    run(tmp, "config", "user.email", "t@example.com")
    commit(tmp, "README.md", "x\n", "chore: init")
    run(tmp, "checkout", "-q", "-b", "feat/x")
    return tmp


def review_block(sha, must="無", advice="無", manual="無"):
    return f"""<!-- fw-review:start -->
## 審查紀錄（fw-review）

- 審查到的 commit：`{sha}`

### 必須修正

{must}

### 建議修正

{advice}

### 需人工對照手冊

{manual}
<!-- fw-review:end -->
"""


def body(evidence="- 測試 test_a 通過：1 passed", danger="**Door:** 雙向\n\n**Blast Radius:** 小", extra=""):
    return f"""## 改動說明

修正某個判斷。

Closes #7

## Evidence

{evidence}

## Merge Danger

{danger}

{extra}"""


def levels(results, name):
    return [lv for lv, n, _ in results if n == name]


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = make_repo(self._tmp.name)

    def check(self, text):
        return open_mr.run_checks(self.repo, "main", text)


class BranchAndCommitTest(Base):
    def test_docs_only_branch_with_good_body_has_no_fail(self):
        commit(self.repo, "docs/a.md", "a\n", "docs: 補說明")
        results, merge = self.check(body())
        self.assertNotIn("FAIL", [lv for lv, _, _ in results])
        self.assertEqual(merge, "pipeline 通過後由 Claude 合併")

    def test_on_protected_branch_fails(self):
        run(self.repo, "checkout", "-q", "main")
        commit(self.repo, "docs/a.md", "a\n", "docs: 補說明")
        results, _ = self.check(body())
        self.assertEqual(levels(results, "分支"), ["FAIL"])

    def test_on_security_branch_fails(self):
        run(self.repo, "checkout", "-q", "-b", "LoRa_Security")
        commit(self.repo, "docs/a.md", "a\n", "docs: 補說明")
        results, _ = self.check(body())
        self.assertEqual(levels(results, "分支"), ["FAIL"])

    def test_on_auto_update_branch_fails(self):
        run(self.repo, "checkout", "-q", "-b", "Auto_Update")
        commit(self.repo, "docs/a.md", "a\n", "docs: 補說明")
        results, _ = self.check(body())
        self.assertEqual(levels(results, "分支"), ["FAIL"])

    def test_no_commits_fails(self):
        results, _ = self.check(body())
        self.assertEqual(levels(results, "commit"), ["FAIL"])

    def test_commit_message_with_forbidden_word_fails(self):
        commit(self.repo, "docs/a.md", "a\n", "docs: Claude 補說明")
        results, _ = self.check(body())
        self.assertEqual(levels(results, "commit 訊息用語"), ["FAIL"])

    def test_dirty_tracked_file_warns_and_untracked_is_info(self):
        commit(self.repo, "docs/a.md", "a\n", "docs: 補說明")
        with open(os.path.join(self.repo, "docs", "a.md"), "w", encoding="utf-8") as f:
            f.write("changed\n")
        with open(os.path.join(self.repo, "scratch.txt"), "w", encoding="utf-8") as f:
            f.write("s\n")
        results, _ = self.check(body())
        self.assertEqual(levels(results, "工作樹"), ["WARN", "INFO"])


class BodyTest(Base):
    def setUp(self):
        super().setUp()
        commit(self.repo, "docs/a.md", "a\n", "docs: 補說明")

    def test_missing_evidence_section_fails(self):
        results, _ = self.check("## 改動說明\n\nx\n\n## Merge Danger\n\ny\n")
        self.assertEqual(levels(results, "描述結構"), ["FAIL"])

    def test_leftover_template_placeholder_fails(self):
        results, _ = self.check(body(danger="**Door:** <單向或雙向>"))
        self.assertEqual(levels(results, "範本佔位"), ["FAIL"])

    def test_placeholder_inside_html_comment_is_ignored(self):
        results, _ = self.check(body(extra="<!-- 填 <單向或雙向> -->"))
        self.assertEqual(levels(results, "範本佔位"), ["PASS"])

    def test_claude_and_ai_words_fail_but_lookalikes_pass(self):
        self.assertEqual(levels(self.check(body(extra="Claude Code 產生"))[0], "描述用語"), ["FAIL"])
        self.assertEqual(levels(self.check(body(extra="由 AI 寫"))[0], "描述用語"), ["FAIL"])
        self.assertEqual(levels(self.check(body(extra="用AI做"))[0], "描述用語"), ["FAIL"])
        ok = self.check(body(extra="claude-config 的 CLAUDE.md 與 AIN 腳位"))[0]
        self.assertEqual(levels(ok, "描述用語"), ["PASS"])

    def test_bare_closes_in_ci_common_fails(self):
        # ci-common（project 130）沒有 issue：Closes #N 連不到 ci/firmware-workflow 的 issue，
        # GitLab 不會關（ci-common !91，2026-12-05）
        results, _ = open_mr.run_checks(self.repo, "main", body(), project="130")
        self.assertEqual(levels(results, "Closes"), ["FAIL"])

    def test_qualified_closes_in_ci_common_passes(self):
        text = body().replace("Closes #7", "Closes ci/firmware-workflow#7")
        results, _ = open_mr.run_checks(self.repo, "main", text, project="130")
        self.assertEqual(levels(results, "Closes"), ["PASS"])

    def test_bare_closes_in_other_project_passes(self):
        results, _ = open_mr.run_checks(self.repo, "main", body(), project=":id")
        self.assertEqual(levels(results, "Closes"), ["PASS"])

    def test_no_closes_is_info_for_docs_work(self):
        text = body().replace("Closes #7\n", "")
        self.assertEqual(levels(self.check(text)[0], "Closes"), ["INFO"])


class ReviewShaAfterCommentChangeTest(Base):
    """審查之後只改註解或 .md 不用補審（使用者 2026-12-24 決定），其他改動都要。"""

    def sha_level(self, before, after, path="src/a.c"):
        reviewed = commit(self.repo, path, before, "feat: 新增 a")
        commit(self.repo, path, after, "docs: 改 a")
        results, _ = self.check(body(extra=review_block(reviewed)))
        return levels(results, "審查 SHA")

    def test_comment_text_changed_passes(self):
        self.assertEqual(self.sha_level("int a; /* old */\n// x\n", "int a; // new\n"), ["PASS"])

    def test_multi_line_comment_added_to_header_passes(self):
        self.assertEqual(self.sha_level("int a(void);\n", "/* one\n * two\n */\nint a(void);\n", "src/a.h"), ["PASS"])

    def test_comment_between_code_removed_passes(self):
        self.assertEqual(open_mr.strip_comments("int a(void) /* x */ {\n"), open_mr.strip_comments("int a(void) {\n"))

    def test_code_changed_fails(self):
        self.assertEqual(self.sha_level("int a = 1; // x\n", "int a = 2; // x\n"), ["FAIL"])

    def test_code_commented_out_fails(self):
        self.assertEqual(self.sha_level("a();\nb();\n", "a();\n// b();\n"), ["FAIL"])

    def test_comment_mark_inside_string_is_code(self):
        self.assertEqual(self.sha_level('char* a = "http://x";\n', 'char* a = "http://y";\n'), ["FAIL"])

    def test_space_inside_string_is_code(self):
        self.assertEqual(self.sha_level('char* a = "x y";\n', 'char* a = "x  y";\n'), ["FAIL"])

    def test_comment_ending_with_backslash_hides_next_line_fails(self):
        self.assertEqual(self.sha_level("// x\na();\n", "// x \\\na();\n"), ["FAIL"])

    def test_blank_line_ending_a_macro_is_code(self):
        self.assertEqual(self.sha_level("#define A 1 \\\n\n+ 2\n", "#define A 1 \\\n+ 2\n"), ["FAIL"])

    def test_suppression_comment_added_fails(self):
        self.assertEqual(self.sha_level("a();\n", "// cppcheck-suppress misra-c2012-17.7\na();\n"), ["FAIL"])

    def test_non_utf8_string_changed_fails(self):
        path = os.path.join(self.repo, "a.c")
        for raw in (b'char* a = "\xa4\xa4";\n', b'char* a = "\xa4\xe5";\n'):
            with open(path, "wb") as f:
                f.write(raw)
            run(self.repo, "add", "a.c")
            run(self.repo, "commit", "-q", "-m", "feat: 改 a")
        results, _ = self.check(body(extra=review_block(run(self.repo, "rev-parse", "HEAD~1"))))
        self.assertEqual(levels(results, "審查 SHA"), ["FAIL"])

    def test_md_added_after_review_passes(self):
        reviewed = commit(self.repo, "src/a.c", "int a;\n", "feat: 新增 a")
        commit(self.repo, "docs/說明.md", "a\n", "docs: 補說明")
        results, _ = self.check(body(extra=review_block(reviewed)))
        self.assertEqual(levels(results, "審查 SHA"), ["PASS"])

    def test_new_c_file_with_only_comment_fails(self):
        reviewed = commit(self.repo, "src/a.c", "int a;\n", "feat: 新增 a")
        commit(self.repo, "src/b.c", "// b\n", "feat: 新增 b")
        results, _ = self.check(body(extra=review_block(reviewed)))
        self.assertEqual(levels(results, "審查 SHA"), ["FAIL"])

    def test_mutant_changed_fails(self):
        commit(self.repo, "src/a.c", "int a;\n", "feat: 新增 a")
        self.assertEqual(self.sha_level("[]\n", "[1]\n", "src/a.json"), ["FAIL"])

    def test_reviewed_commit_not_ancestor_fails(self):
        reviewed = commit(self.repo, "src/a.c", "int a; // x\n", "feat: 新增 a")
        run(self.repo, "reset", "-q", "--hard", "HEAD~1")
        commit(self.repo, "src/a.c", "int a; // y\n", "feat: 新增 a 重做")
        results, _ = self.check(body(extra=review_block(reviewed)))
        self.assertEqual(levels(results, "審查 SHA"), ["FAIL"])


class ReviewTest(Base):
    def setUp(self):
        super().setUp()
        self.head = commit(self.repo, "src/a.c", "int a;\n", "feat: 新增 a")

    def check_review(self, block, **kw):
        return self.check(body(extra=block, **kw))

    def test_firmware_change_without_review_block_fails(self):
        results, _ = self.check(body())
        self.assertEqual(levels(results, "審查紀錄"), ["FAIL"])

    def test_review_sha_equal_to_head_passes(self):
        results, merge = self.check_review(review_block(self.head))
        self.assertEqual(levels(results, "審查 SHA"), ["PASS"])
        self.assertEqual(merge, "pipeline 通過後由 Claude 合併")

    def test_review_sha_of_older_commit_fails(self):
        results, _ = self.check_review(review_block("a" * 40))
        self.assertEqual(levels(results, "審查 SHA"), ["FAIL"])

    def test_short_review_sha_fails(self):
        results, _ = self.check_review(review_block(self.head[:8]))
        self.assertEqual(levels(results, "審查 SHA"), ["FAIL"])

    def test_must_fix_row_without_handling_fails(self):
        must = "| # | 位置 | 問題 | 處理 | 防止再犯 |\n|---|---|---|---|---|\n| 1 | a.c:3 | 錯 | 未處理 | 一次性 |"
        results, _ = self.check_review(review_block(self.head, must=must))
        self.assertEqual(levels(results, "必須修正"), ["FAIL"])

    def test_must_fix_row_handled_with_prevention_passes(self):
        must = "| # | 位置 | 問題 | 處理 | 防止再犯 |\n|---|---|---|---|---|\n| 1 | a.c:3 | 錯 | 已修正 `abc1234` | 一次性：只有重現測試 |"
        results, _ = self.check_review(review_block(self.head, must=must))
        self.assertEqual(levels(results, "必須修正"), ["PASS"])

    def test_advice_row_unhandled_fails_and_other_issue_passes(self):
        head = "| # | 位置 | 問題 | 處理 |\n|---|---|---|---|\n"
        bad, _ = self.check_review(review_block(self.head, advice=head + "| 1 | a.c:3 | 小 | 未處理 |"))
        good, _ = self.check_review(review_block(self.head, advice=head + "| 1 | a.c:3 | 小 | 另開 #12 |"))
        self.assertEqual(levels(bad, "建議修正"), ["FAIL"])
        self.assertEqual(levels(good, "建議修正"), ["PASS"])

    def test_manual_review_items_block_merge_and_need_danger_text(self):
        manual = "| # | 位置 | 要對照的內容 | 文件與章節 |\n|---|---|---|---|\n| 1 | a.c:3 | 逾時值 | 手冊 §4 |"
        results, merge = self.check_review(review_block(self.head, manual=manual))
        self.assertEqual(merge, "不合併：1 項需人工對照手冊")
        self.assertEqual(levels(results, "Merge Danger"), ["FAIL"])

    def test_manual_review_items_with_explained_danger_pass(self):
        manual = "| # | 位置 | 要對照的內容 | 文件與章節 |\n|---|---|---|---|\n| 1 | a.c:3 | 逾時值 | 手冊 §4 |"
        danger = "**Door:** 雙向\n\n逾時值要人對照手冊，所以通過後不合併。"
        results, merge = self.check_review(review_block(self.head, manual=manual), danger=danger)
        self.assertEqual(levels(results, "Merge Danger"), [])
        self.assertTrue(merge.startswith("不合併"))

    def test_skipped_must_fix_blocks_merge(self):
        must = "| # | 位置 | 問題 | 處理 | 防止再犯 |\n|---|---|---|---|---|\n| 1 | a.c:3 | 錯 | 不修：已有設計 | — |"
        _, merge = self.check_review(review_block(self.head, must=must))
        self.assertEqual(merge, "不合併：必須修正 #1 決定不修")

    def test_skipped_must_fix_with_follow_up_issue_does_not_block_merge(self):
        must = "| # | 位置 | 問題 | 處理 | 防止再犯 |\n|---|---|---|---|---|\n| 1 | a.c:3 | 既有問題 | 不修：既有問題，另開 #172 | 一次性：已記在 #172 |"
        results, merge = self.check_review(review_block(self.head, must=must))
        self.assertEqual(levels(results, "必須修正"), ["PASS"])
        self.assertEqual(merge, "pipeline 通過後由 Claude 合併")

    def test_skipped_must_fix_with_issue_number_missing_still_blocks_merge(self):
        must = "| # | 位置 | 問題 | 處理 | 防止再犯 |\n|---|---|---|---|---|\n| 1 | a.c:3 | 錯 | 不修：之後再說，另開 # | — |"
        _, merge = self.check_review(review_block(self.head, must=must))
        self.assertEqual(merge, "不合併：必須修正 #1 決定不修")

    def test_firmware_change_without_closes_warns(self):
        text = body(extra=review_block(self.head)).replace("Closes #7\n", "")
        self.assertEqual(levels(self.check(text)[0], "Closes"), ["WARN"])


class ChecklistTest(Base):
    def setUp(self):
        super().setUp()
        commit(self.repo, "docs/agents/pr-checklist.md", CHECKLIST, "docs: 清單")
        self.head = commit(self.repo, "src/a.c", "int a;\n", "feat: 新增 a")
        self.tool = "python tools/ci/checks.py toolchain"
        self.test = "python tools/ci/checks.py test"

    def checks(self, evidence, stamp=True):
        suffix = f"\n\n前置檢查執行於：`{self.head[:8]}`" if stamp else ""
        text = body(evidence=evidence + suffix, extra=review_block(self.head))
        return open_mr.run_checks(self.repo, "main", text)[0]

    def test_applicable_check_without_output_fails(self):
        results = self.checks(f"`{self.tool}`\n輸出：toolchain OK")
        fails = [d for lv, n, d in results if n == "前置檢查" and lv == "FAIL"]
        self.assertEqual(len(fails), 1)
        self.assertIn("checks.py test", fails[0])

    def test_all_applicable_checks_with_output_pass(self):
        results = self.checks(f"`{self.tool}`\n輸出：toolchain OK\n`{self.test}`\n輸出：12 passed")
        self.assertEqual(levels(results, "前置檢查"), ["PASS", "PASS", "INFO"])
        self.assertEqual(levels(results, "前置檢查的版本"), ["PASS"])

    def test_command_without_summary_line_fails(self):
        results = self.checks(f"`{self.tool}`\n`{self.test}`\n輸出：12 passed")
        self.assertEqual(levels(results, "前置檢查")[0], "FAIL")

    def test_not_run_is_a_warning(self):
        results = self.checks(f"`{self.tool}` 輸出：OK\n`{self.test}` 未跑：沒有主機端測試環境")
        self.assertIn("WARN", levels(results, "前置檢查"))

    def test_conditional_check_not_decidable_is_info(self):
        results = self.checks(f"`{self.tool}` 輸出：OK\n`{self.test}` 輸出：12 passed")
        self.assertEqual(levels(results, "前置檢查")[-1], "INFO")

    def test_missing_stamp_fails(self):
        results = self.checks(f"`{self.tool}` 輸出：OK\n`{self.test}` 輸出：12 passed", stamp=False)
        self.assertEqual(levels(results, "前置檢查的版本"), ["FAIL"])

    def test_code_changed_after_checks_fails(self):
        evidence = f"`{self.tool}` 輸出：OK\n`{self.test}` 輸出：12 passed"
        stamped = self.head[:8]
        self.head = commit(self.repo, "src/b.c", "int b;\n", "fix: 再改")
        text = body(evidence=evidence + f"\n\n前置檢查執行於：`{stamped}`", extra=review_block(self.head))
        results, _ = open_mr.run_checks(self.repo, "main", text)
        self.assertEqual(levels(results, "前置檢查的版本"), ["FAIL"])

    def test_doc_change_after_checks_is_allowed(self):
        evidence = f"`{self.tool}` 輸出：OK\n`{self.test}` 輸出：12 passed"
        stamped = self.head[:8]
        new_head = commit(self.repo, "docs/b.md", "b\n", "docs: 補")
        text = body(evidence=evidence + f"\n\n前置檢查執行於：`{stamped}`", extra=review_block(new_head))
        results, _ = open_mr.run_checks(self.repo, "main", text)
        self.assertEqual(levels(results, "前置檢查的版本"), ["PASS"])

    def test_repo_without_checklist_gets_info(self):
        run(self.repo, "rm", "-q", "docs/agents/pr-checklist.md")
        run(self.repo, "commit", "-q", "-m", "docs: 拿掉清單")
        results = self.checks("輸出：OK")
        self.assertEqual(levels(results, "前置檢查"), ["INFO"])
        self.assertEqual(levels(results, "前置檢查的版本"), [])


class ChecklistLocationTest(Base):
    """清單的位置：repo 內的 docs/agents 優先；沒有時讀 claude-config 的 repos/<repo>/<目標分支>/。

    依據：2026-12-15 使用者決定這四個韌體 repo 的 docs/agents 不進版控，清單改放 claude-config，
    新的 worktree 才讀得到（只有使用者一個人使用）。
    """

    def setUp(self):
        super().setUp()
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        patcher = unittest.mock.patch.dict(os.environ, {open_mr.CHECKLIST_HOME_ENV: self.home.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.head = commit(self.repo, "src/a.c", "int a;\n", "feat: 新增 a")
        self.tool = "python tools/ci/checks.py toolchain"

    def put(self, repo_name, branch, text=CHECKLIST):
        path = os.path.join(self.home.name, repo_name, branch, "pr-checklist.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def results_of(self, repo, evidence="輸出：OK"):
        text = body(evidence=evidence, extra=review_block(run(repo, "rev-parse", "HEAD")))
        return open_mr.run_checks(repo, "main", text)[0]

    def test_checklist_in_claude_config_is_used_when_repo_has_none(self):
        self.put(os.path.basename(self.repo), "main")
        # 分支改了 .c：清單的「每個 MR」與「改 .c／.h」兩項都適用，Evidence 都沒有輸出
        fails = [d for lv, n, d in self.results_of(self.repo) if n == "前置檢查" and lv == "FAIL"]
        self.assertEqual(len(fails), 2)
        self.assertIn(self.tool, fails[0])

    def test_worktree_finds_the_checklist_of_its_main_repo(self):
        self.put(os.path.basename(self.repo), "main")
        wt = os.path.join(self.home.name, "wt-with-another-name")
        run(self.repo, "worktree", "add", "-q", "-b", "feat/y", wt)
        self.addCleanup(lambda: run(self.repo, "worktree", "remove", "--force", wt))
        fails = [d for lv, n, d in self.results_of(wt) if n == "前置檢查" and lv == "FAIL"]
        self.assertEqual(len(fails), 2)

    def test_checklist_of_another_target_branch_is_not_used(self):
        self.put(os.path.basename(self.repo), "AB_Bank")
        self.assertEqual(levels(self.results_of(self.repo), "前置檢查"), ["INFO"])

    def test_checklist_of_another_repo_is_not_used(self):
        self.put("some-other-repo", "main")
        self.assertEqual(levels(self.results_of(self.repo), "前置檢查"), ["INFO"])

    def test_repo_checklist_wins_over_claude_config(self):
        only_one = "| 只有一項 | `python only_in_repo.py` | 每個 MR |\n"
        commit(self.repo, "docs/agents/pr-checklist.md", "| 檢查 | 指令 | 什麼時候跑 |\n|---|---|---|\n" + only_one, "docs: 清單")
        self.put(os.path.basename(self.repo), "main")
        fails = [d for lv, n, d in self.results_of(self.repo) if n == "前置檢查" and lv == "FAIL"]
        self.assertEqual(len(fails), 1)
        self.assertIn("only_in_repo.py", fails[0])

    def test_missing_everywhere_tells_where_to_put_the_checklist(self):
        results = self.results_of(self.repo)
        info = [d for lv, n, d in results if n == "前置檢查" and lv == "INFO"]
        self.assertEqual(len(info), 1)
        self.assertIn(os.path.join(os.path.basename(self.repo), "main", "pr-checklist.md"), info[0])


class PathConditionTest(Base):
    """claude-config #2：清單的條件寫「改路徑 `資料夾/`、`檔案`」時，分支改到列出的路徑才要求那一項。
    只改 .md 不要求任何測試（issue 的驗收條件）。"""

    def setUp(self):
        super().setUp()
        commit(self.repo, "docs/agents/pr-checklist.md", PATH_CHECKLIST, "docs: 清單")

    def results_of(self, evidence="輸出：OK"):
        return open_mr.run_checks(self.repo, "main", body(evidence=evidence))[0]

    def required(self):
        """Evidence 沒有任何指令時，被要求的指令。"""
        fails = [d for lv, n, d in self.results_of() if n == "前置檢查" and lv == "FAIL"]
        return [command for command in (HOOKS_COMMAND, TOOLS_COMMAND) if any(command in d for d in fails)]

    def commit_on_main(self, path):
        run(self.repo, "checkout", "-q", "main")
        commit(self.repo, path, "x = 1\n", "chore: 既有檔案")
        run(self.repo, "checkout", "-q", "feat/x")
        run(self.repo, "merge", "-q", "--no-edit", "main")

    def test_change_in_a_listed_folder_requires_only_that_item(self):
        commit(self.repo, "hooks/sub/a.py", "x = 1\n", "feat: a")
        self.assertEqual(self.required(), [HOOKS_COMMAND])

    def test_change_of_a_listed_file_requires_its_item(self):
        commit(self.repo, "install.ps1", "x\n", "feat: a")
        self.assertEqual(self.required(), [TOOLS_COMMAND])

    def test_lookalike_paths_require_nothing(self):
        commit(self.repo, "hooksx/a.py", "x = 1\n", "feat: a")
        commit(self.repo, "docs/install.ps1", "x\n", "feat: b")
        self.assertEqual(self.required(), [])

    def test_markdown_only_change_requires_nothing_and_no_stamp(self):
        commit(self.repo, "hooks/README.md", "x\n", "docs: a")
        results = self.results_of()
        self.assertEqual(levels(results, "前置檢查"), [])
        self.assertEqual(levels(results, "前置檢查的版本"), [])

    def test_file_moved_out_of_a_listed_folder_still_requires_the_item(self):
        self.commit_on_main("hooks/a.py")
        os.makedirs(os.path.join(self.repo, "other"))
        run(self.repo, "mv", "hooks/a.py", "other/a.py")
        run(self.repo, "commit", "-q", "-m", "refactor: 搬走")
        self.assertEqual(self.required(), [HOOKS_COMMAND])

    def test_non_ascii_file_name_requires_the_item(self):
        commit(self.repo, "hooks/檢查.py", "x = 1\n", "feat: a")
        self.assertEqual(self.required(), [HOOKS_COMMAND])

    def test_output_for_the_required_item_passes_and_asks_for_the_stamp(self):
        commit(self.repo, "hooks/a.py", "x = 1\n", "feat: a")
        results = self.results_of(f"`{HOOKS_COMMAND}` 輸出：Ran 3 tests OK")
        self.assertEqual(levels(results, "前置檢查"), ["PASS"])
        self.assertEqual(levels(results, "前置檢查的版本"), ["FAIL"])


class ChecklistFormatTest(Base):
    """claude-config #3：清單寫成編號清單時讀到 0 項，原本沒有任何訊息。找得到清單卻讀不到項目要 FAIL。"""

    def results_of(self, checklist, evidence="輸出：OK"):
        commit(self.repo, "docs/agents/pr-checklist.md", checklist, "docs: 清單")
        head = commit(self.repo, "src/a.c", "int a;\n", "feat: 新增 a")
        text = body(evidence=evidence, extra=review_block(head))
        return open_mr.run_checks(self.repo, "main", text)[0]

    def details(self, results, level):
        return [d for lv, n, d in results if n == "前置檢查" and lv == level]

    def test_numbered_list_fails_and_names_the_file(self):
        results = self.results_of("# PR checklist\n\n1. **Tests**: `python t.py`\n")
        fails = self.details(results, "FAIL")
        self.assertEqual(len(fails), 1)
        self.assertIn(os.path.join("docs", "agents", "pr-checklist.md"), fails[0])

    def test_table_with_header_only_fails(self):
        results = self.results_of("| 檢查 | 指令 | 什麼時候跑 |\n|---|---|---|\n")
        self.assertEqual(len(self.details(results, "FAIL")), 1)

    def test_longer_command_does_not_count_for_its_prefix(self):
        checklist = ("| 檢查 | 指令 | 什麼時候跑 |\n|---|---|---|\n"
                     "| 測試 | `ctest --preset host-test` | 每個 MR |\n")
        results = self.results_of(checklist, "`ctest --preset host-test-coverage` 輸出：100% tests passed")
        self.assertEqual(len(self.details(results, "FAIL")), 1)

    def test_shorter_command_after_the_longer_one_counts(self):
        checklist = ("| 檢查 | 指令 | 什麼時候跑 |\n|---|---|---|\n"
                     "| 測試 | `ctest --preset host-test` | 每個 MR |\n")
        evidence = ("`ctest --preset host-test-coverage` 輸出：100% tests passed\n"
                    "`ctest --preset host-test` 輸出：100% tests passed")
        results = self.results_of(checklist, evidence)
        self.assertEqual(len(self.details(results, "PASS")), 1)


class RepoChecklistTest(unittest.TestCase):
    """claude-config #2：repos/claude-config/main/pr-checklist.md 要讓每個有測試的資料夾都被要求到。"""

    def setUp(self):
        path = os.path.join(REPO_ROOT, "repos", "claude-config", "main", "pr-checklist.md")
        with open(path, encoding="utf-8") as f:
            self.items = open_mr.checklist_items(f.read())
        tracked = run(REPO_ROOT, "ls-files", "-z").split("\0")
        self.tests = [p for p in tracked if os.path.basename(p).startswith("test_") and p.endswith(".py")]

    def commands_for(self, path):
        return [command for command, when in self.items if open_mr.applies(when, False, [path])]

    def test_every_test_file_is_run_by_the_item_it_triggers(self):
        missed = [p for p in self.tests
                  if not any(f"-s {os.path.dirname(p)} " in command for command in self.commands_for(p))]
        self.assertEqual((len(self.tests) > 0, missed), (True, []))

    def test_markdown_change_triggers_nothing(self):
        self.assertEqual(self.commands_for("hooks/README.md"), [])


class AllRepoChecklistsTest(unittest.TestCase):
    """claude-config #3：repos/ 底下每一份清單，編號列出的每一項都要在表格裡（只由排程跑的 Mutants 除外），
    條件要是腳本判斷得了的寫法。"""

    def setUp(self):
        self.lists = {}
        for folder, _, names in os.walk(os.path.join(REPO_ROOT, "repos")):
            if "pr-checklist.md" in names:
                with open(os.path.join(folder, "pr-checklist.md"), encoding="utf-8") as f:
                    self.lists[os.path.relpath(folder, REPO_ROOT).replace(os.sep, "/")] = f.read()

    def numbered(self, text):
        found = re.findall(r"^(\d+)\. \*\*(.+?)\*\*", text, re.M)
        return {number for number, title in found if title != "Mutants"}

    def in_table(self, text):
        return {m.group(1) for m in (re.match(r"(\d+) ", cells[0]) for cells in open_mr.table_rows(text)) if m}

    def test_every_numbered_item_has_a_table_row(self):
        missing = {name: sorted(self.numbered(text) - self.in_table(text))
                   for name, text in self.lists.items() if self.numbered(text) - self.in_table(text)}
        self.assertEqual((len(self.lists) > 1, missing), (True, {}))

    def test_every_condition_can_be_judged(self):
        unknown = [(name, when) for name, text in self.lists.items()
                   for _, when in open_mr.checklist_items(text)
                   if open_mr.applies(when, True, ["a.c"]) is None]
        self.assertEqual(unknown, [])

    def test_firmware_lists_require_tests_for_c_change_only(self):
        for name, text in self.lists.items():
            if not name.startswith("repos/smart-road"):
                continue
            with self.subTest(name):
                items = open_mr.checklist_items(text)
                for_c = [c for c, when in items if open_mr.applies(when, True, ["a/b.c"])]
                for_md = [c for c, when in items if open_mr.applies(when, False, ["a/b.md"])]
                self.assertTrue(any(c.startswith("ctest --preset host-test") for c in for_c), for_c)
                self.assertTrue(any("crap.py" in c for c in for_c), for_c)
                self.assertFalse(any("ctest" in c or "crap.py" in c for c in for_md), for_md)


class ParsingTest(unittest.TestCase):
    def test_applies(self):
        self.assertTrue(open_mr.applies("每個 MR", False))
        self.assertTrue(open_mr.applies("改 `.c`／`.h`", True))
        self.assertFalse(open_mr.applies("改 `.c`／`.h`", False))
        self.assertIsNone(open_mr.applies("新增或改測試、mutant", True))

    def test_path_condition_without_a_path_cannot_be_judged(self):
        self.assertIsNone(open_mr.applies("改路徑 hooks", False, ["hooks/a.py"]))

    def test_star_means_any_change_except_markdown(self):
        self.assertTrue(open_mr.applies("改路徑 `*`", False, ["a/b.py"]))
        self.assertFalse(open_mr.applies("改路徑 `*`", False, ["a/b.md"]))

    def test_extension_entry(self):
        self.assertTrue(open_mr.applies("改路徑 `*.c`、`tools/test/`", False, ["a/b.c"]))
        self.assertTrue(open_mr.applies("改路徑 `*.c`、`tools/test/`", False, ["tools/test/m.json"]))
        self.assertFalse(open_mr.applies("改路徑 `*.c`、`tools/test/`", False, ["a/b.h"]))

    def test_escaped_pipe_stays_in_the_command(self):
        text = "| 檢查 | 指令 | 什麼時候跑 |\n|---|---|---|\n| 目錄 | `git diff \\| sort -u` | 每個 MR |\n"
        self.assertEqual(open_mr.checklist_items(text), [("git diff | sort -u", "每個 MR")])

    def test_checklist_items(self):
        self.assertEqual(open_mr.checklist_items(CHECKLIST)[0],
                         ("python tools/ci/checks.py toolchain", "每個 MR"))

    def test_template_placeholders_skip_comments(self):
        found = open_mr.template_placeholders("<!-- <a> -->\n欄位 <b> 與 `<c d>`")
        self.assertEqual(found, {"<b>", "<c d>"})


if __name__ == "__main__":
    unittest.main()
