"""issue_status.py 的測試：python -m unittest discover -s tools -p "test_issue_status.py"

依據：label 與前置的意思見 repos/*/issue-tracker.md（Labels、Blocking）；
情境來自 2026-12-27 basestation 的 #8、#23、#24、#28。GitLab 用假的 fetch。
"""
import contextlib
import io
import os
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import issue_status as status  # noqa: E402

BOOT = "Enni/smart-road-active-warning-system_bootloader"
BOOT_ISSUES = "projects/Enni%2Fsmart-road-active-warning-system_bootloader/issues"


def issue(iid, labels=(), description="", state="opened"):
    return {"iid": iid, "title": f"標題 {iid}", "labels": list(labels),
            "description": description, "state": state}


class FakeGitLab:
    def __init__(self, issues, others=None, branches=("main", "AB_Bank", "LoRa_Security", "Auto_Update")):
        self.issues = issues
        self.others = dict(others or {})
        self.branches = [{"name": name} for name in branches]
        self.paths = []

    def fetch(self, path):
        self.paths.append(path)
        url = urlsplit(path)
        page = int(parse_qs(url.query).get("page", ["1"])[0])
        window = slice((page - 1) * 100, page * 100)
        asked = parse_qs(url.query).get("iids[]")
        if asked:
            if url.path not in self.others:
                raise RuntimeError("404 Not Found")
            return [found for found in self.others[url.path] if str(found["iid"]) in asked][window]
        if url.path == "projects/:id/issues":
            return self.issues[window]
        if url.path == "projects/:id/repository/branches":
            return self.branches[window]
        raise RuntimeError("404 Not Found")


def rows(issues, **kwargs):
    fake = FakeGitLab(issues, **kwargs)
    return {row.iid: row for row in status.collect(":id", fake.fetch)}


def one(*args, others=None, **kwargs):
    return rows([issue(1, *args, **kwargs)], others=others)[1]


class CategoryTest(unittest.TestCase):
    def test_ready_with_branch_and_no_blocker_can_start(self):
        self.assertEqual(one(["AB_Bank", "ready"]).category, "可開工")

    def test_without_ready_needs_triage(self):
        row = one(["AB_Bank"])
        self.assertEqual(row.category, "要整理")
        self.assertIn("缺 ready", row.notes)

    def test_without_branch_label_needs_triage_even_when_ready(self):
        row = one(["P3", "ready"])
        self.assertEqual(row.category, "要整理")
        self.assertIn("缺分支 label", row.notes)

    def test_two_branch_labels_need_triage(self):
        row = one(["AB_Bank", "LoRa_Security", "ready"])
        self.assertEqual(row.category, "要整理")
        self.assertIn("分支 label 有 2 個", row.notes)

    def test_label_written_with_space_matches_branch(self):
        self.assertEqual(one(["Auto Update", "ready"]).branches, ["Auto_Update"])

    def test_labels_of_work_under_way(self):
        self.assertEqual(one(["AB_Bank", "integrated"]).category, "進行中")
        self.assertEqual(one(["AB_Bank", "bench"]).category, "進行中")
        self.assertEqual(one(["AB_Bank", "external"]).category, "進行中")

    def test_parent_is_shown(self):
        self.assertIn("屬於 #204", one(["AB_Bank", "ready"], "## Parent\n\n#204\n").notes)

    def test_order_section_asks_for_reading(self):
        row = one(["AB_Bank", "ready"], "## 先後順序\n排在 #81 之後\n")
        self.assertEqual(row.category, "可開工")
        self.assertIn("有先後順序，要讀內文", row.notes)


class BlockerTest(unittest.TestCase):
    TEXT = f"## 背景\n字\n\n## Blocked by\n- {BOOT}#45\n"

    def test_open_blocker_blocks(self):
        row = one(["AB_Bank", "ready"], self.TEXT, others={BOOT_ISSUES: [issue(45)]})
        self.assertEqual(row.category, "前置未完成")
        self.assertIn(f"前置 {BOOT}#45 開著", row.notes)

    def test_closed_blocker_is_reported_as_done(self):
        row = one(["AB_Bank"], self.TEXT, others={BOOT_ISSUES: [issue(45, state="closed")]})
        self.assertEqual(row.category, "要整理")
        self.assertIn("前置都已完成", row.notes)

    def test_integrated_blocker_counts_as_done(self):
        row = one(["AB_Bank", "ready"], self.TEXT, others={BOOT_ISSUES: [issue(45, ["integrated"])]})
        self.assertEqual(row.category, "可開工")

    def test_unreadable_blocker_is_not_done(self):
        row = one(["AB_Bank", "ready"], self.TEXT)
        self.assertEqual(row.category, "要整理")
        self.assertIn(f"前置 {BOOT}#45 查不到", row.notes)
        self.assertNotIn("前置都已完成", row.notes)

    def test_chinese_heading_is_read(self):
        row = one(["LoRa_Security", "ready"], f"## 前置\n{BOOT}#45 先把規格寫好。",
                  others={BOOT_ISSUES: [issue(45)]})
        self.assertEqual(row.category, "前置未完成")

    def test_crlf_description_is_read(self):
        row = one(["AB_Bank", "ready"], f"## Blocked by\r\n- {BOOT}#45\r\n\r\n## 背景\r\n字",
                  others={BOOT_ISSUES: [issue(45)]})
        self.assertEqual(row.category, "前置未完成")

    def test_blocker_in_same_project(self):
        found = rows([issue(1, ["AB_Bank", "ready"], "## Blocked by\n- #2\n"), issue(2)],
                     others={"projects/:id/issues": [issue(2)]})
        self.assertEqual(found[1].category, "前置未完成")

    def test_none_and_empty_mean_no_blocker(self):
        self.assertEqual(one(["AB_Bank", "ready"], "## Blocked by\n\n- None (can start immediately)\n").category,
                         "可開工")
        self.assertEqual(one(["AB_Bank", "ready"], "## 前置\n無\n").category, "可開工")
        self.assertEqual(one(["AB_Bank", "ready"], "## Blocked by\n\n## 其他\n字\n").category, "可開工")

    def test_condition_in_words_asks_for_reading(self):
        row = one(["AB_Bank", "ready"], "## Blocked by\n\nPoleTool 負責人的答覆\n")
        self.assertEqual(row.category, "要整理")
        self.assertIn("前置是文字，要讀內文", row.notes)

    def test_words_beside_a_done_blocker_still_ask_for_reading(self):
        row = one(["AB_Bank", "ready"], f"## 前置\n- {BOOT}#45\n- 等出貨\n",
                  others={BOOT_ISSUES: [issue(45, state="closed")]})
        self.assertEqual(row.category, "要整理")
        self.assertIn("前置是文字，要讀內文", row.notes)

    def test_not_ready_without_blocker_section_asks_for_reading(self):
        self.assertIn("沒寫前置，要讀內文", one(["AB_Bank"], "bootloader 發行後更新").notes)


class QueryCountTest(unittest.TestCase):
    def test_blockers_of_one_project_take_one_query(self):
        text = f"## Blocked by\n- {BOOT}#45\n- {BOOT}#46\n- {BOOT}#47\n"
        fake = FakeGitLab([issue(1, ["AB_Bank", "ready"], text)],
                          others={BOOT_ISSUES: [issue(45, state="closed"), issue(46)]})
        row = status.collect(":id", fake.fetch)[0]
        self.assertEqual(sum(path.startswith(BOOT_ISSUES) for path in fake.paths), 1)
        self.assertEqual(row.notes, [f"前置 {BOOT}#46 開著", f"前置 {BOOT}#47 查不到"])


class PagingTest(unittest.TestCase):
    def test_second_page_is_read(self):
        many = [issue(number, ["AB_Bank"]) for number in range(1, 120)]
        self.assertEqual(len(rows(many)), 119)

    def test_exactly_one_full_page(self):
        many = [issue(number, ["AB_Bank"]) for number in range(1, 101)]
        self.assertEqual(len(rows(many)), 100)


class OutputTest(unittest.TestCase):
    ISSUES = [issue(8), issue(23, ["AB_Bank"]), issue(28, ["LoRa_Security", "ready"])]

    def run_main(self, argv, fetch):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = status.main(argv, fetch=fetch)
        return code, out.getvalue(), err.getvalue()

    def test_branch_filter_keeps_unlabelled_and_counts_the_rest(self):
        code, out, _ = self.run_main(["--branch", "AB_Bank"], FakeGitLab(self.ISSUES).fetch)
        self.assertEqual(code, 0)
        self.assertIn("#8 ", out)
        self.assertIn("#23 ", out)
        self.assertNotIn("#28 ", out)
        self.assertIn("開著 3 張；其他分支 1 張沒有列出", out)

    def test_every_issue_is_listed_without_filter(self):
        _, out, _ = self.run_main([], FakeGitLab(self.ISSUES).fetch)
        self.assertIn("#8 ", out)
        self.assertIn("#23 ", out)
        self.assertIn("#28 ", out)

    def test_unknown_branch_is_an_error(self):
        code, out, err = self.run_main(["--branch", "AB_Bnak"], FakeGitLab(self.ISSUES).fetch)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("AB_Bnak", err)

    PRIORITISED = [issue(1, ["AB_Bank", "ready", "P1"]), issue(2, ["AB_Bank", "ready", "P2"]),
                   issue(3, ["LoRa_Security", "ready", "P1"]), issue(4, ["AB_Bank", "ready"])]

    def test_priority_filter_lists_only_that_priority_on_every_branch(self):
        code, out, _ = self.run_main(["--priority", "P1"], FakeGitLab(self.PRIORITISED).fetch)
        self.assertEqual(code, 0)
        self.assertIn("#1 ", out)
        self.assertIn("#3 ", out)
        self.assertNotIn("#2 ", out)
        self.assertNotIn("#4 ", out)
        self.assertIn("開著 4 張；其他優先 1 張沒有列出", out)

    def test_priority_filter_names_issues_without_priority(self):
        _, out, _ = self.run_main(["--priority", "P1"], FakeGitLab(self.PRIORITISED).fetch)
        self.assertIn("沒有 P label 1 張：#4", out)

    def test_unknown_priority_is_rejected(self):
        with self.assertRaises(SystemExit) as raised:
            self.run_main(["--priority", "P5"], FakeGitLab(self.PRIORITISED).fetch)
        self.assertEqual(raised.exception.code, 2)

    def test_gitlab_failure_is_an_error_not_an_empty_list(self):
        def broken(path):
            raise RuntimeError("timeout")
        code, out, err = self.run_main([], broken)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("timeout", err)


def untriaged(issues, **kwargs):
    return status.find_untriaged(FakeGitLab(issues).fetch("projects/:id/issues"),
                                 ["main", "AB_Bank", "LoRa_Security"], **kwargs)


class CheckTriagedTest(unittest.TestCase):
    """依據：skills/issue-triage 第 4 步的完成條件（使用者 2027-01-02：不允許未決）。"""

    def test_one_next_step_branch_and_priority_passes(self):
        for next_step in ("ready", "bench", "external"):
            with self.subTest(next_step=next_step):
                self.assertEqual(untriaged([issue(1, ["AB_Bank", "P2", next_step])]), {})

    def test_missing_labels_are_listed(self):
        self.assertEqual(untriaged([issue(1)]),
                         {1: ["缺下一步 label", "缺分支 label", "缺 P label"]})

    def test_two_of_a_kind_are_listed(self):
        found = untriaged([issue(1, ["AB_Bank", "LoRa_Security", "P1", "P2", "ready", "external"])])
        self.assertEqual(found, {1: ["下一步 label 有 2 個", "分支 label 有 2 個", "P label 有 2 個"]})

    def test_integrated_spec_and_ticket_are_exempt(self):
        found = untriaged([issue(1, ["integrated"]), issue(2),
                           issue(3, description="## Parent\r\n\r\n#2\r\n")])
        self.assertEqual(found, {})

    def test_parent_in_another_project_does_not_exempt_same_number(self):
        found = untriaged([issue(2), issue(3, description=f"## Parent\n{BOOT}#2\n")])
        self.assertEqual(list(found), [2])

    def test_skip_and_only_limit_the_scope(self):
        issues = [issue(1), issue(2), issue(3)]
        self.assertEqual(list(untriaged(issues, skip={2})), [1, 3])
        self.assertEqual(list(untriaged(issues, only={2})), [2])


class CheckTriagedCommandTest(unittest.TestCase):
    def run_check(self, issues, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = status.main(["--check-triaged", *extra], fetch=FakeGitLab(issues).fetch)
        return code, out.getvalue()

    def test_untriaged_issue_fails(self):
        code, text = self.run_check([issue(7, ["AB_Bank", "P1"])])
        self.assertEqual(code, 1)
        self.assertIn("#7 缺下一步 label", text)

    def test_all_triaged_passes(self):
        code, text = self.run_check([issue(7, ["AB_Bank", "P1", "ready"]), issue(8)], "--skip", "8")
        self.assertEqual(code, 0)
        self.assertIn("沒有漏標", text)


if __name__ == "__main__":
    unittest.main()
