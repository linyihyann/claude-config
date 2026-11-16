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


class RequireSkillsHookTest(unittest.TestCase):
    def run_hook(self, file_path, loaded_skills):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as transcript:
            for skill_name in loaded_skills:
                transcript.write(json.dumps(skill_tool_record(skill_name)) + "\n")
        self.addCleanup(os.remove, transcript.name)
        hook_input = {
            "tool_name": "Write",
            "tool_input": {"file_path": file_path, "content": "內容"},
            "transcript_path": transcript.name,
        }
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

    def test_c_file_without_coding_skills_is_denied(self):
        decision = self.run_hook(C_PATH, [])
        self.assert_denied_for(decision, "coding-rules")
        self.assertIn("tdd", decision["hookSpecificOutput"]["permissionDecisionReason"])

    def test_c_file_with_only_coding_skills_is_allowed(self):
        self.assertIsNone(self.run_hook(C_PATH, ["coding-rules", "tdd"]))


if __name__ == "__main__":
    unittest.main()
