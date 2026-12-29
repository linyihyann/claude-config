import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from guard_git import find_risk  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard_git.py")


def on_branch(name):
    return lambda _directory: name


def risk(command, branch="feat/x"):
    return find_risk(command, "D:/repo", on_branch(branch))


class ForcePush(unittest.TestCase):
    def test_force_flag_asks(self):
        self.assertIsNotNone(risk("git push --force origin feat/x"))

    def test_short_force_flag_asks(self):
        self.assertIsNotNone(risk("git push -f origin feat/x"))

    def test_force_inside_short_flag_cluster_asks(self):
        self.assertIsNotNone(risk("git push -uf origin feat/x"))

    def test_force_with_lease_asks(self):
        self.assertIsNotNone(risk("git push --force-with-lease origin feat/x"))

    def test_plus_refspec_asks(self):
        self.assertIsNotNone(risk("git push origin +feat/x"))


class PushToProtectedBranch(unittest.TestCase):
    def test_explicit_protected_branch_asks(self):
        for branch in ("main", "master", "AB_Bank", "LoRa_Collision",
                       "LoRa_Security", "Auto_Update"):
            self.assertIsNotNone(risk(f"git push origin {branch}"), branch)

    def test_refspec_destination_protected_asks(self):
        self.assertIsNotNone(risk("git push origin HEAD:AB_Bank"))

    def test_full_ref_destination_protected_asks(self):
        self.assertIsNotNone(risk("git push origin feat/x:refs/heads/main"))

    def test_bare_push_on_protected_branch_asks(self):
        self.assertIsNotNone(risk("git push", branch="main"))

    def test_push_head_on_protected_branch_asks(self):
        self.assertIsNotNone(risk("git push origin HEAD", branch="AB_Bank"))

    def test_bare_push_with_unknown_branch_asks(self):
        self.assertIsNotNone(risk("git push origin", branch=None))

    def test_push_all_asks(self):
        self.assertIsNotNone(risk("git push --all origin"))

    def test_delete_protected_branch_asks(self):
        self.assertIsNotNone(risk("git push origin --delete main"))


class AllowedPush(unittest.TestCase):
    def test_feature_branch_push_passes(self):
        self.assertIsNone(risk("git push -u origin feat/x"))

    def test_bare_push_on_feature_branch_passes(self):
        self.assertIsNone(risk("git push"))

    def test_delete_feature_branch_passes(self):
        self.assertIsNone(risk("git push origin --delete feat/old"))

    def test_branch_name_containing_protected_word_passes(self):
        self.assertIsNone(risk("git push origin fix/main-loop"))

    def test_push_option_value_is_not_a_refspec(self):
        self.assertIsNone(risk("git push -o ci.skip origin feat/x"))


class OtherRiskyCommands(unittest.TestCase):
    def test_reset_hard_asks(self):
        self.assertIsNotNone(risk("git reset --hard origin/main"))

    def test_soft_reset_passes(self):
        self.assertIsNone(risk("git reset --soft HEAD~1"))

    def test_branch_force_delete_asks(self):
        self.assertIsNotNone(risk("git branch -D feat/old"))

    def test_branch_delete_with_force_flag_asks(self):
        self.assertIsNotNone(risk("git branch --delete --force feat/old"))

    def test_branch_safe_delete_passes(self):
        self.assertIsNone(risk("git branch -d feat/old"))


class CommandShapes(unittest.TestCase):
    def test_risky_command_after_and_operator_asks(self):
        self.assertIsNotNone(risk("git fetch origin && git reset --hard origin/main"))

    def test_risky_command_on_next_line_asks(self):
        self.assertIsNotNone(risk("git status\ngit push -f origin feat/x"))

    def test_git_dash_c_option_is_skipped(self):
        self.assertIsNotNone(risk('git -C "D:/other repo" push origin main'))

    def test_cd_changes_directory_for_branch_lookup(self):
        seen = []

        def branch_of(directory):
            seen.append(directory)
            return "main"

        self.assertIsNotNone(find_risk("cd /d/claude-config && git push", "C:/start", branch_of))
        self.assertEqual(seen, [os.path.join("C:/start", "d:/claude-config")])

    def test_words_inside_a_quoted_message_pass(self):
        self.assertIsNone(risk('git commit -m "do not git push --force to main"'))

    def test_echo_of_a_risky_command_passes(self):
        self.assertIsNone(risk('echo "git reset --hard"'))

    def test_unbalanced_quote_still_checked(self):
        self.assertIsNotNone(risk("git push -f origin 'feat/x"))


class HookScript(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q", "-b", "AB_Bank", self.repo], check=True)

    def tearDown(self):
        shutil.rmtree(self.repo, ignore_errors=True)

    def run_hook(self, command):
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": self.repo}
        result = subprocess.run(
            [sys.executable, SCRIPT],
            input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            capture_output=True, check=True,
        )
        return result.stdout.decode("utf-8")

    def test_bare_push_on_protected_checkout_prints_ask(self):
        decision = json.loads(self.run_hook('git commit -m "修正" && git push'))
        output = decision["hookSpecificOutput"]
        self.assertEqual(output["permissionDecision"], "ask")
        self.assertIn("AB_Bank", output["permissionDecisionReason"])

    def test_allowed_command_prints_nothing(self):
        self.assertEqual(self.run_hook("git push -u origin feat/中文"), "")
