"""install.ps1 的 settings.json 步驟：用暫存的 repo 與 ~/.claude 實際執行腳本。"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TEMPLATE = {"theme": "dark", "model": "opus", "language": "台灣繁體中文"}
LOCAL = {"theme": "dark", "model": "sonnet", "language": "台灣繁體中文", "autoMode": {"allow": ["x"]}}


class InstallSettingsTest(unittest.TestCase):
    shell = "pwsh"

    def setUp(self):
        if shutil.which(self.shell) is None:
            self.skipTest(self.shell + " 不在 PATH")

        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.repo = os.path.join(workspace.name, "repo")
        self.claude_home = os.path.join(workspace.name, "claude-home")
        os.makedirs(self.repo)
        os.makedirs(self.claude_home)
        shutil.copy(os.path.join(REPO_ROOT, "install.ps1"), self.repo)
        # 腳本最後會改 $PSScriptRoot 的 git 設定，給暫存目錄自己的 repo
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.template_path = os.path.join(self.repo, "settings.json")
        self.local_path = os.path.join(self.claude_home, "settings.json")
        self.write(self.template_path, TEMPLATE)

    @staticmethod
    def write(path, settings):
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(settings, handle, ensure_ascii=False, indent=2)

    @staticmethod
    def read_bytes(path):
        with open(path, "rb") as handle:
            return handle.read()

    def install(self, *switches):
        result = subprocess.run(
            [self.shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             os.path.join(self.repo, "install.ps1"), "-ClaudeHome", self.claude_home, *switches],
            capture_output=True, timeout=180)
        output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
        self.assertEqual(result.returncode, 0, output)
        return output

    def backups(self):
        return [name for name in os.listdir(self.claude_home) if name.startswith("settings.json.bak.")]

    def listed(self, output, key):
        return re.search(r"^\s+" + key + r"\b", output, re.MULTILINE) is not None

    def test_missing_local_settings_are_copied(self):
        self.install()

        self.assertEqual(self.read_bytes(self.local_path), self.read_bytes(self.template_path))

    def test_different_local_settings_are_kept_and_differences_listed(self):
        self.write(self.local_path, LOCAL)
        before = self.read_bytes(self.local_path)

        output = self.install()

        self.assertEqual(self.read_bytes(self.local_path), before)
        self.assertEqual(self.backups(), [])
        self.assertTrue(self.listed(output, "model"), output)
        self.assertTrue(self.listed(output, "autoMode"), output)
        self.assertFalse(self.listed(output, "theme"), output)
        self.assertFalse(self.listed(output, "language"), output)
        self.assertIn("-OverwriteSettings", output)

    def test_overwrite_switch_backs_up_then_copies(self):
        self.write(self.local_path, LOCAL)
        before = self.read_bytes(self.local_path)

        self.install("-OverwriteSettings")

        self.assertEqual(self.read_bytes(self.local_path), self.read_bytes(self.template_path))
        self.assertEqual(len(self.backups()), 1)
        self.assertEqual(self.read_bytes(os.path.join(self.claude_home, self.backups()[0])), before)

    def test_dry_run_with_overwrite_changes_nothing(self):
        self.write(self.local_path, LOCAL)
        before = self.read_bytes(self.local_path)

        self.install("-DryRun", "-OverwriteSettings")

        self.assertEqual(self.read_bytes(self.local_path), before)
        self.assertEqual(self.backups(), [])

    def test_key_order_alone_is_not_listed_as_difference(self):
        self.write(self.template_path, {"nested": {"first": "中文", "second": [1]}})
        self.write(self.local_path, {"nested": {"second": [1], "first": "中文"}})

        output = self.install()

        self.assertFalse(self.listed(output, "nested"), output)

    def test_unparsable_local_settings_are_kept_and_install_continues(self):
        with open(self.local_path, "w", encoding="utf-8") as handle:
            handle.write("{ not json")

        output = self.install()

        self.assertEqual(self.read_bytes(self.local_path), b"{ not json")
        self.assertIn("[2/5]", output)


class InstallSettingsWindowsPowerShellTest(InstallSettingsTest):
    shell = "powershell"


if __name__ == "__main__":
    unittest.main()
