"""require_coding_rules.py 的測試：用 Claude Code 呼叫 hook 的方式（stdin 給 JSON），檢查擋下或放行。

執行：python -m unittest discover -s skills/coding-rules/hooks -p "test_*.py"
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "require_coding_rules.py")
DOC_PATH = r"D:\01. Project\controller\docs\LoRa碰撞分析.md"
C_PATH = r"D:\01. Project\controller\Core\Src\mqtt.c"


def skill_tool_record(skill_name):
    return {
        "type": "assistant",
        "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": skill_name}}]},
    }


AGENT_ID = "a1b2c3d4"
CODE_SKILL_NAMES = ["coding-rules", "tdd"]


def write_transcript(path, loaded_skills):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as transcript:
        for skill_name in loaded_skills:
            transcript.write(json.dumps(skill_tool_record(skill_name)) + "\n")


def edit_hook_input(file_path, transcript_path):
    return {
        "tool_name": "Write",
        "tool_input": {"file_path": file_path, "content": "內容"},
        "transcript_path": transcript_path,
    }


class RequireSkillsHookTest(unittest.TestCase):
    def run_hook(self, file_path, loaded_skills):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as transcript:
            for skill_name in loaded_skills:
                transcript.write(json.dumps(skill_tool_record(skill_name)) + "\n")
        self.addCleanup(os.remove, transcript.name)
        return self.run_hook_with_input(edit_hook_input(file_path, transcript.name))

    def make_session_dir(self):
        session_root = tempfile.TemporaryDirectory()
        self.addCleanup(session_root.cleanup)
        return session_root.name

    def run_subagent_hook(self, main_skills, subagent_skills):
        """主 transcript 與 subagent transcript 依 Claude Code 的目錄配置建立；subagent_skills 為 None 表示不建立 subagent 的檔案。"""
        session_dir = self.make_session_dir()
        main_path = os.path.join(session_dir, "session.jsonl")
        write_transcript(main_path, main_skills)
        if subagent_skills is not None:
            subagent_path = os.path.join(session_dir, "session", "subagents", "agent-" + AGENT_ID + ".jsonl")
            write_transcript(subagent_path, subagent_skills)
        hook_input = edit_hook_input(C_PATH, main_path)
        hook_input["agent_id"] = AGENT_ID
        hook_input["agent_type"] = "general-purpose"
        return self.run_hook_with_input(hook_input)

    def run_hook_with_input(self, hook_input):
        result = subprocess.run(
            [sys.executable, HOOK_PATH],
            input=json.dumps(hook_input, ensure_ascii=False).encode("utf-8"),
            capture_output=True,
            check=True,
        )
        output = result.stdout.decode("utf-8").strip()
        return json.loads(output) if output else None

    def assert_denied_for(self, decision, skill_name):
        self.assertIsNotNone(decision)
        self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn(skill_name, decision["hookSpecificOutput"]["permissionDecisionReason"])

    def test_doc_without_humanizer_is_denied(self):
        self.assert_denied_for(self.run_hook(DOC_PATH, []), "humanizer-zh-tw")

    def test_doc_with_only_humanizer_is_allowed(self):
        self.assertIsNone(self.run_hook(DOC_PATH, ["humanizer-zh-tw"]))

    def test_agent_facing_md_is_allowed_without_humanizer(self):
        agent_facing_paths = (
            r"D:\handoff\controller-2026-11-16-lora.md",
            r"C:\Users\02172\.claude\projects\C--Users-02172\memory\MEMORY.md",
            r"D:\claude-config\rules\design-basis.md",
            r"D:\claude-config\skills\tdd\tests.md",
            r"D:\claude-config\references\glab.md",
            r"D:\01. Project\controller\CLAUDE.md",
            r"D:\01. Project\controller\AGENTS.md",
            r"D:\01. Project\controller\.claude\skills\x\SKILL.md",
        )
        for path in agent_facing_paths:
            with self.subTest(path=path):
                self.assertIsNone(self.run_hook(path, []))

    def test_subagent_definition_md_is_allowed_without_humanizer(self):
        for path in (
            "D:/claude-config/agents/fw-reviewer.md",
            r"D:\claude-config\agents\fw-reviewer.md",
        ):
            with self.subTest(path=path):
                self.assertIsNone(self.run_hook(path, []))

    def test_c_file_without_coding_skills_is_denied(self):
        decision = self.run_hook(C_PATH, [])
        self.assert_denied_for(decision, "coding-rules")
        self.assertIn("tdd", decision["hookSpecificOutput"]["permissionDecisionReason"])

    def test_c_file_with_only_coding_skills_is_allowed(self):
        self.assertIsNone(self.run_hook(C_PATH, ["coding-rules", "tdd"]))

    def test_subagent_that_loaded_skills_is_allowed_even_if_main_did_not(self):
        self.assertIsNone(self.run_subagent_hook(main_skills=[], subagent_skills=CODE_SKILL_NAMES))

    def test_subagent_without_skills_is_denied_even_if_main_loaded_them(self):
        decision = self.run_subagent_hook(main_skills=CODE_SKILL_NAMES, subagent_skills=[])
        self.assert_denied_for(decision, "coding-rules")

    def test_transcript_path_already_pointing_to_subagent_file_is_used_directly(self):
        session_dir = self.make_session_dir()
        subagent_path = os.path.join(session_dir, "session", "subagents", "agent-" + AGENT_ID + ".jsonl")
        write_transcript(subagent_path, [])
        hook_input = edit_hook_input(C_PATH, subagent_path)
        hook_input["agent_id"] = AGENT_ID
        self.assert_denied_for(self.run_hook_with_input(hook_input), "coding-rules")

    def run_typed_subagent_hook(self, agent_type, subagent_skills):
        session_dir = self.make_session_dir()
        main_path = os.path.join(session_dir, "session.jsonl")
        write_transcript(main_path, [])
        subagent_path = os.path.join(session_dir, "session", "subagents", "agent-" + AGENT_ID + ".jsonl")
        write_transcript(subagent_path, subagent_skills)
        hook_input = edit_hook_input(C_PATH, main_path)
        hook_input["agent_id"] = AGENT_ID
        hook_input["agent_type"] = agent_type
        return self.run_hook_with_input(hook_input)

    def test_code_writer_needs_only_coding_rules(self):
        self.assertIsNone(self.run_typed_subagent_hook("fw-code-writer", ["coding-rules"]))

    def test_code_writer_without_coding_rules_is_denied(self):
        self.assert_denied_for(self.run_typed_subagent_hook("fw-code-writer", []), "coding-rules")

    def test_test_writer_without_tdd_is_denied(self):
        self.assert_denied_for(self.run_typed_subagent_hook("fw-test-writer", ["coding-rules"]), "tdd")

    def test_missing_subagent_transcript_falls_back_to_transcript_path(self):
        decision = self.run_subagent_hook(main_skills=[], subagent_skills=None)
        self.assert_denied_for(decision, "coding-rules")


if __name__ == "__main__":
    unittest.main()
