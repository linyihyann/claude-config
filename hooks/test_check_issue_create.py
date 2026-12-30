import io
import json
import unittest
from contextlib import redirect_stderr
from unittest import mock

import check_issue_create
from check_issue_create import decide


def hook_input(command, agent_type=None, tool_name="Bash"):
    data = {"tool_name": tool_name, "tool_input": {"command": command}}
    if agent_type:
        data["agent_type"] = agent_type
    return data


class IssueCreateTest(unittest.TestCase):
    def assert_blocked(self, command, agent_type=None, tool_name="Bash"):
        self.assertIn("issue-writer", decide(hook_input(command, agent_type, tool_name)) or "")

    def assert_allowed(self, command, agent_type=None, tool_name="Bash"):
        self.assertIsNone(decide(hook_input(command, agent_type, tool_name)))

    def test_glab_issue_create_from_main_conversation(self):
        self.assert_blocked('glab issue create --title "t" --description-file -')

    def test_glab_issue_new_alias(self):
        self.assert_blocked("glab issue new -t t")

    def test_glab_issue_create_from_other_subagent(self):
        self.assert_blocked("glab issue create -t t", "general-purpose")

    def test_glab_issue_create_from_issue_writer(self):
        self.assert_allowed("glab issue create -t t", "issue-writer")

    def test_api_post_with_fields(self):
        self.assert_blocked('glab api projects/137/issues -f title=t -F "description=@d.md"')

    def test_api_explicit_post_in_powershell(self):
        self.assert_blocked('glab api --method POST "projects/:id/issues?title=t"', tool_name="PowerShell")

    def test_api_post_with_input_file(self):
        self.assert_blocked("glab api projects/ci%2Ffirmware-workflow/issues --input body.json")

    def test_api_post_after_cd(self):
        self.assert_blocked("cd repo && glab api projects/130/issues -f title=t")

    def test_api_post_inside_substitution(self):
        self.assert_blocked("iid=$(glab api projects/137/issues -f title=t | jq .iid)")

    def test_api_post_split_over_lines(self):
        self.assert_blocked("glab api projects/137/issues \\\n  -f title=t")

    def test_api_list(self):
        self.assert_allowed('glab api "projects/137/issues?state=opened&per_page=100"')

    def test_api_get_with_fields(self):
        self.assert_allowed("glab api -X GET projects/137/issues -f state=opened")

    def test_api_note_on_issue(self):
        self.assert_allowed("glab api projects/137/issues/34/notes -f body=x")

    def test_api_close_issue(self):
        self.assert_allowed("glab api -X PUT projects/137/issues/34 -f state_event=close")

    def test_api_create_merge_request(self):
        self.assert_allowed("glab api -X POST projects/137/merge_requests -f title=t")

    def test_glab_issue_view(self):
        self.assert_allowed("glab issue view 3")

    def test_mention_only(self):
        self.assert_allowed('grep -rn "glab issue create" skills')

    def test_other_tool(self):
        self.assert_allowed("glab issue create -t t", tool_name="Read")


class MainTest(unittest.TestCase):
    def run_main(self, text):
        errors = io.StringIO()
        stdin = io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8")
        with mock.patch("sys.stdin", stdin), redirect_stderr(errors):
            return check_issue_create.main(), errors.getvalue()

    def test_blocked_command_exits_two_with_message(self):
        code, message = self.run_main(json.dumps(hook_input("glab issue create -t 標題"), ensure_ascii=False))

        self.assertEqual(code, 2)
        self.assertIn("issue-writer", message)

    def test_broken_input_is_allowed(self):
        self.assertEqual(self.run_main("not json"), (0, ""))


if __name__ == "__main__":
    unittest.main()
