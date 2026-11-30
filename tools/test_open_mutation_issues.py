"""open_mutation_issues.py 的測試：python -m unittest tools/test_open_mutation_issues.py

依據：firmware-workflow #18 的驗收條件。GitLab 用假的（FakeGitLab）。
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import open_mutation_issues as omi  # noqa: E402

PROJECT = "basestation"
JOB_URL = "https://rdgitlab.com/Enni/p/-/jobs/9940"


def entry(mid, status="SURVIVED", rerun=False):
    return {"id": mid, "status": status, "diff": "Core/Src/a.c\n- x > 1\n+ x >= 1",
            "kills": ["test_a", "test_b"], "note": "not caught by test_a", "rerun": rerun}


class FakeGitLab:
    """fetch／create 的假後端。issues 是這個專案已有的 issue。"""

    def __init__(self, entries, issues=None, create_fails=(), report_error=None):
        self.entries = entries
        self.issues = list(issues or [])
        self.create_fails = set(create_fails)
        self.report_error = report_error
        self.created = []

    def fetch(self, path):
        if "/artifacts/" in path:
            if self.report_error:
                raise RuntimeError(self.report_error)
            return {"mutants": self.entries}
        if "/issues" in path:
            return list(self.issues)
        if "/jobs/" in path:
            return {"id": 9940, "web_url": JOB_URL}
        if "/jobs" in path:
            return [{"id": 9940, "name": "test:mutation", "status": "failed", "web_url": JOB_URL}]
        if "pipelines?source=schedule" in path:
            return [{"id": 1590, "status": "failed"}]
        raise AssertionError("沒有預期這個路徑：" + path)

    def create(self, path, title, body):
        for mid in self.create_fails:
            if f"[{mid}]" in title:
                raise RuntimeError("500 Internal Server Error")
        number = 100 + len(self.created)
        self.issues.append({"iid": number, "title": title, "state": "opened"})
        self.created.append({"iid": number, "title": title, "body": body})
        return {"iid": number}


def run(fake, job_id=None, dry_run=False):
    return omi.run(PROJECT, fake.fetch, fake.create, job_id=job_id, dry_run=dry_run)


class ValidateTest(unittest.TestCase):
    def test_complete_report_is_accepted(self):
        self.assertEqual([entry("a")], omi.validate_report({"mutants": [entry("a")]}))

    def test_report_without_mutants_is_rejected(self):
        with self.assertRaises(omi.ReportError):
            omi.validate_report({})

    def test_mutants_not_a_list_is_rejected(self):
        with self.assertRaises(omi.ReportError):
            omi.validate_report({"mutants": "x"})

    def test_entry_missing_a_field_names_the_field(self):
        bad = entry("a")
        del bad["status"]
        with self.assertRaises(omi.ReportError) as raised:
            omi.validate_report({"mutants": [bad]})
        self.assertIn("status", str(raised.exception))

    def test_unknown_status_is_rejected(self):
        with self.assertRaises(omi.ReportError):
            omi.validate_report({"mutants": [entry("a", status="WEIRD")]})


class RunTest(unittest.TestCase):
    def test_all_killed_opens_nothing(self):
        fake = FakeGitLab([entry("a", "KILLED"), entry("b", "KILLED")])
        result = run(fake)
        self.assertEqual([], fake.created)
        self.assertEqual([], result["created"])

    def test_survived_collateral_and_timeout_each_get_an_issue(self):
        fake = FakeGitLab([entry("a", "SURVIVED"), entry("b", "COLLATERAL"),
                           entry("c", "TIMEOUT", rerun=True), entry("d", "KILLED")])
        result = run(fake)
        self.assertEqual(["a", "b", "c"], [item["id"] for item in result["created"]])
        self.assertEqual(3, len(fake.created))

    def test_title_carries_the_mutant_id_and_status(self):
        fake = FakeGitLab([entry("txq-put-null-unchecked", "TIMEOUT", rerun=True)])
        run(fake)
        self.assertIn("[txq-put-null-unchecked]", fake.created[0]["title"])
        self.assertIn("TIMEOUT", fake.created[0]["title"])

    def test_body_has_diff_kills_job_and_no_tool_names(self):
        fake = FakeGitLab([entry("a", "COLLATERAL")])
        run(fake)
        body = fake.created[0]["body"]
        for needle in ("- x > 1", "+ x >= 1", "test_a", "test_b", JOB_URL, "COLLATERAL"):
            self.assertIn(needle, body)
        for word in ("Claude", "AI", "agent"):
            self.assertNotIn(word, body)

    def test_timeout_body_says_it_was_run_twice(self):
        fake = FakeGitLab([entry("a", "TIMEOUT", rerun=True)])
        run(fake)
        self.assertIn("重跑", fake.created[0]["body"])

    def test_open_issue_with_the_same_id_is_not_opened_again(self):
        fake = FakeGitLab([entry("a")], issues=[
            {"iid": 7, "title": "mutation 不符合：[a] SURVIVED", "state": "opened"}])
        result = run(fake)
        self.assertEqual([], fake.created)
        self.assertEqual([("a", 7)], [(i["id"], i["iid"]) for i in result["existing"]])

    def test_similar_id_is_not_the_same_mutant(self):
        fake = FakeGitLab([entry("txq-put")], issues=[
            {"iid": 7, "title": "mutation 不符合：[txq-put-null-unchecked] SURVIVED", "state": "opened"}])
        run(fake)
        self.assertEqual(1, len(fake.created))

    def test_only_a_closed_issue_opens_a_new_one_that_names_the_old(self):
        fake = FakeGitLab([entry("a")], issues=[
            {"iid": 7, "title": "mutation 不符合：[a] SURVIVED", "state": "closed"}])
        run(fake)
        self.assertEqual(1, len(fake.created))
        self.assertIn("#7", fake.created[0]["body"])

    def test_running_twice_opens_each_issue_once(self):
        fake = FakeGitLab([entry("a"), entry("b", "COLLATERAL")])
        run(fake)
        run(fake)
        self.assertEqual(2, len(fake.created))

    def test_failed_create_is_reported_and_the_others_still_open(self):
        fake = FakeGitLab([entry("a"), entry("b"), entry("c")], create_fails={"b"})
        result = run(fake)
        self.assertEqual(["a", "c"], [i["id"] for i in result["created"]])
        self.assertEqual(["b"], [item["id"] for item in result["failed"]])
        self.assertIn("500", result["failed"][0]["error"])

    def test_failed_one_is_opened_by_the_next_run_without_repeating_the_rest(self):
        fake = FakeGitLab([entry("a"), entry("b")], create_fails={"b"})
        run(fake)
        fake.create_fails = set()
        result = run(fake)
        self.assertEqual(["b"], [i["id"] for i in result["created"]])
        self.assertEqual(2, len(fake.created))

    def test_build_and_error_are_listed_but_no_issue_is_opened(self):
        fake = FakeGitLab([entry("a", "BUILD"), entry("b", "ERROR")])
        result = run(fake)
        self.assertEqual([], fake.created)
        self.assertEqual(["a", "b"], result["not_judged"])

    def test_dry_run_opens_nothing_but_says_what_it_would_open(self):
        fake = FakeGitLab([entry("a")])
        result = run(fake, dry_run=True)
        self.assertEqual([], fake.created)
        self.assertEqual(["a"], [i["id"] for i in result["would_create"]])

    def test_unreadable_report_is_an_error_not_an_empty_result(self):
        fake = FakeGitLab([], report_error="404 Not Found")
        with self.assertRaises(omi.ReportError) as raised:
            run(fake)
        self.assertIn("404", str(raised.exception))

    def test_malformed_report_is_an_error(self):
        fake = FakeGitLab([{"id": "a"}])
        with self.assertRaises(omi.ReportError):
            run(fake)

    def test_given_job_id_is_used(self):
        fake = FakeGitLab([entry("a")])
        result = run(fake, job_id=9940)
        self.assertEqual(JOB_URL, result["job_url"])


if __name__ == "__main__":
    unittest.main()
