"""本機這一份 check_changes.py 要和 ci-common 的正本相同（firmware-workflow #56）。

行為的測試在 ci-common 的 tests/toolkit/test_check_changes.py。要改檢查邏輯時先改 ci-common，
合併後把 toolkit/checks/check_changes.py 複製過來。要連得到公司的 GitLab（glab 已登入），連不到算失敗。

    python -m unittest discover -s skills/coding-rules/tools -p "test_check_changes.py"
"""
import subprocess
import unittest
from pathlib import Path

LOCAL_COPY = Path(__file__).resolve().parent / "check_changes.py"
# 130 是 ci-common 的專案 id
SOURCE_API_PATH = "projects/130/repository/files/toolkit%2Fchecks%2Fcheck_changes.py/raw?ref=main"


def lines_of(content):
    return content.decode("utf-8").splitlines()


class SameAsCiCommonTest(unittest.TestCase):
    def test_local_copy_is_the_same_as_ci_common_main(self):
        # 在這個 repo 裡執行，glab 才會連到它 remote 的那一台 GitLab
        fetched = subprocess.run(["glab", "api", SOURCE_API_PATH], cwd=LOCAL_COPY.parent,
                                 capture_output=True, check=False)
        error = fetched.stderr.decode("utf-8", errors="replace")
        self.assertEqual(0, fetched.returncode, f"抓不到 ci-common 的正本：{error}")
        self.assertEqual(lines_of(fetched.stdout), lines_of(LOCAL_COPY.read_bytes()),
                         "和 ci-common main 的 toolkit/checks/check_changes.py 不同")


if __name__ == "__main__":
    unittest.main()
