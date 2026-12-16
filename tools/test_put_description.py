"""put_description.py 的測試：python -m unittest tools/test_put_description.py

依據：2026-12-16 bootloader #35 的內文被 glab PUT 清空（描述檔 0 byte 照樣 PUT）。
GitLab 14.6 沒有內文版本，所以 PUT 前要檢查、先備份，PUT 後要讀回比對。glab 用假的（FakeGlab）。
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import put_description as pd  # noqa: E402

OLD = "## 現象\n" + "舊內文第一行\n" * 20


class FakeGlab:
    """glab(args) -> bytes。內文存在 self.body；PUT 會把 -F description=@檔 的內容存進去。"""

    def __init__(self, body=OLD, get_fails=False, drop_on_put=False, crlf=False):
        self.body = body
        self.get_fails = get_fails
        self.drop_on_put = drop_on_put
        self.crlf = crlf
        self.calls = []

    def __call__(self, args):
        self.calls.append(list(args))
        if "PUT" in args:
            field = next(a for a in args if a.startswith("description=@"))
            with open(field[len("description=@"):], "rb") as handle:
                text = handle.read().decode("utf-8")
            if not self.drop_on_put:
                self.body = text
            return json.dumps({"description": self.body}).encode("utf-8")
        if self.get_fails:
            raise RuntimeError("404 Not Found")
        body = self.body.replace("\n", "\r\n") if self.crlf else self.body
        return json.dumps({"description": body}, ensure_ascii=False).encode("utf-8")

    def puts(self):
        return [call for call in self.calls if "PUT" in call]


class PutDescriptionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.backups = os.path.join(self.dir, "backups")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, data, name="new.md"):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as handle:
            handle.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def run_put(self, glab, path, kind="issues", allow_shrink=False):
        return pd.put_description("137", kind, 35, path, glab, self.backups, allow_shrink)

    def test_puts_then_reads_back_and_saves_old_body(self):
        new = OLD + "- [x] 實機驗收\n"
        glab = FakeGlab()
        result = self.run_put(glab, self.write(new))
        self.assertEqual(glab.body, new)
        self.assertEqual(len(glab.puts()), 1)
        self.assertEqual(glab.puts()[0][:4], ["api", "-X", "PUT", "projects/137/issues/35"])
        with open(result.backup, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), OLD)

    def test_put_uses_the_issue_path(self):
        glab = FakeGlab()
        self.run_put(glab, self.write(OLD + "加一行\n"), kind="merge_requests")
        self.assertIn("projects/137/merge_requests/35", glab.puts()[0])

    def test_empty_file_is_refused_without_put(self):
        glab = FakeGlab()
        with self.assertRaises(pd.PutError) as caught:
            self.run_put(glab, self.write(b""))
        self.assertIn("空", str(caught.exception))
        self.assertEqual(glab.puts(), [])
        self.assertEqual(glab.body, OLD)

    def test_whitespace_only_file_is_refused(self):
        glab = FakeGlab()
        with self.assertRaises(pd.PutError):
            self.run_put(glab, self.write("  \n\r\n"))
        self.assertEqual(glab.puts(), [])

    def test_missing_file_is_refused(self):
        glab = FakeGlab()
        with self.assertRaises(pd.PutError):
            self.run_put(glab, os.path.join(self.dir, "nope.md"))
        self.assertEqual(glab.puts(), [])

    def test_non_utf8_file_is_refused(self):
        glab = FakeGlab()
        with self.assertRaises(pd.PutError) as caught:
            self.run_put(glab, self.write("中文".encode("cp950")))
        self.assertIn("UTF-8", str(caught.exception))
        self.assertEqual(glab.puts(), [])

    def test_shrink_below_half_is_refused(self):
        glab = FakeGlab()
        short = OLD[: len(OLD) // 2 - 1]
        with self.assertRaises(pd.PutError) as caught:
            self.run_put(glab, self.write(short))
        self.assertIn("--allow-shrink", str(caught.exception))
        self.assertEqual(glab.puts(), [])

    def test_shrink_to_exactly_half_is_allowed(self):
        glab = FakeGlab()
        half = OLD[: len(OLD) // 2]
        self.run_put(glab, self.write(half))
        self.assertEqual(glab.body, half)

    def test_shrink_allowed_with_flag(self):
        glab = FakeGlab()
        self.run_put(glab, self.write("短\n"), allow_shrink=True)
        self.assertEqual(glab.body, "短\n")

    def test_empty_old_body_has_no_shrink_check(self):
        glab = FakeGlab(body="")
        self.run_put(glab, self.write("第一次寫內文\n"))
        self.assertEqual(glab.body, "第一次寫內文\n")

    def test_get_failure_blocks_put(self):
        glab = FakeGlab(get_fails=True)
        with self.assertRaises(pd.PutError) as caught:
            self.run_put(glab, self.write(OLD + "x\n"))
        self.assertIn("讀不到", str(caught.exception))
        self.assertEqual(glab.puts(), [])

    def test_readback_mismatch_reports_backup(self):
        glab = FakeGlab(drop_on_put=True)
        with self.assertRaises(pd.PutError) as caught:
            self.run_put(glab, self.write(OLD + "x\n"))
        message = str(caught.exception)
        self.assertIn("讀回", message)
        self.assertIn(self.backups, message)

    def test_crlf_in_readback_is_equal(self):
        glab = FakeGlab(crlf=True)
        new = OLD + "加一行\n"
        result = self.run_put(glab, self.write(new))
        self.assertTrue(result.verified)

    def test_unknown_kind_is_refused(self):
        glab = FakeGlab()
        with self.assertRaises(pd.PutError):
            self.run_put(glab, self.write(OLD + "x\n"), kind="notes")
        self.assertEqual(glab.calls, [])


if __name__ == "__main__":
    unittest.main()
