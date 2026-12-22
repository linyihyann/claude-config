import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import agent_stats


def assistant(mid, cache_read, blocks, time):
    return {"type": "assistant", "timestamp": time,
            "message": {"id": mid, "usage": {"cache_read_input_tokens": cache_read}, "content": blocks}}


def tool_use(tool_id, name, **tool_input):
    return {"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}


def user_result(tool_id, text, time):
    return {"type": "user", "timestamp": time,
            "message": {"content": [{"type": "tool_result", "tool_use_id": tool_id, "content": text}]}}


def user_prompt(text, time):
    return {"type": "user", "timestamp": time, "message": {"content": text}}


# 派工端排入的紀錄，時間戳不是這次工作的訊息時間
def attachment(time):
    return {"type": "attachment", "timestamp": time, "attachment": {"type": "queued_command"}}


def api_request(time):
    return {"type": "api-request", "timestamp": time}


class ParseRunTest(unittest.TestCase):
    def parse(self, entries):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "a.jsonl")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(json.dumps(e) for e in entries) + "\n")
            return agent_stats.parse_run(path)

    def test_counts_turns_once_per_message_id_and_sums_cache_read(self):
        entries = [
            assistant("m1", 100, [], "2026-12-08T00:00:00Z"),
            assistant("m1", 100, [tool_use("t9", "Read", file_path="x.c")], "2026-12-08T00:00:10Z"),
            assistant("m2", 250, [], "2026-12-08T00:01:00Z"),
        ]
        run = self.parse(entries)
        self.assertEqual((run["turns"], run["cache_read"], run["duration_s"]), (2, 350, 60.0))
        self.assertEqual(run["tool_calls"], 1)

    def test_not_read_error_and_duplicate_reads(self):
        entries = [
            assistant("m1", 0, [tool_use("t1", "Read", file_path="a.c"), tool_use("t2", "Read", file_path="a.c")], "2026-12-08T00:00:00Z"),
            user_result("t3", "<tool_use_error>File has not been read yet. Read it first</tool_use_error>", "2026-12-08T00:00:05Z"),
        ]
        run = self.parse(entries)
        self.assertEqual((run["reads"], run["dup_reads"], run["not_read_errors"]), (2, 1, 1))

    def test_build_and_ctest_scope_and_background_poll(self):
        commands = [
            ("cmake --build --preset host-test", False),
            ("cmake --build --preset host-test --target test_a", False),
            ("ctest --preset host-test", False),
            ("ctest --preset host-test -R ^test_a", False),
            ("until [ -f done ]; do sleep 5; done", True),
        ]
        blocks = [tool_use(f"t{i}", "Bash", command=c, run_in_background=bg) for i, (c, bg) in enumerate(commands)]
        run = self.parse([assistant("m1", 0, blocks, "2026-12-08T00:00:00Z")])
        self.assertEqual((run["builds"], run["builds_all"], run["ctest_all"]), (2, 1, 1))
        self.assertEqual((run["background_bash"], run["poll_bash"]), (1, 1))

    # 依據 firmware-workflow #47: 起訖時間只看 type 是 user 或 assistant 的紀錄
    def test_earlier_attachment_before_first_message_is_not_counted(self):
        run = self.parse([
            attachment("2026-12-08T00:00:00Z"),
            user_prompt("go", "2026-12-08T00:10:00Z"),
            assistant("m1", 0, [], "2026-12-08T00:11:00Z"),
        ])
        self.assertEqual((run["duration_s"], run["start"]), (60.0, "2026-12-08T00:10:00Z"))

    def test_later_non_message_records_after_last_message_are_not_counted(self):
        run = self.parse([
            user_prompt("go", "2026-12-08T00:00:00Z"),
            assistant("m1", 0, [], "2026-12-08T00:01:00Z"),
            attachment("2026-12-08T00:05:00Z"),
            api_request("2026-12-08T00:10:00Z"),
        ])
        self.assertEqual((run["duration_s"], run["start"]), (60.0, "2026-12-08T00:00:00Z"))

    def test_only_non_message_records_have_timestamps_gives_no_time(self):
        run = self.parse([
            attachment("2026-12-08T00:00:00Z"),
            api_request("2026-12-08T00:10:00Z"),
        ])
        self.assertEqual((run["duration_s"], run["start"]), (0, ""))

    def test_single_message_timestamp_gives_zero_duration(self):
        run = self.parse([assistant("m1", 0, [], "2026-12-08T00:00:00Z")])
        self.assertEqual((run["duration_s"], run["start"]), (0, "2026-12-08T00:00:00Z"))

    def test_out_of_order_messages_use_earliest_and_latest_time(self):
        run = self.parse([
            assistant("m1", 0, [], "2026-12-08T00:00:30Z"),
            user_prompt("late", "2026-12-08T00:01:00Z"),
            assistant("m2", 0, [], "2026-12-08T00:00:00Z"),
            user_prompt("go", "2026-12-08T00:00:10Z"),
        ])
        self.assertEqual((run["duration_s"], run["start"]), (60.0, "2026-12-08T00:00:00Z"))

    def test_attachment_does_not_change_turns_cache_read_and_tool_calls(self):
        run = self.parse([
            attachment("2026-12-08T00:00:00Z"),
            assistant("m1", 100, [tool_use("t1", "Read", file_path="a.c")], "2026-12-08T00:10:00Z"),
            user_result("t1", "ok", "2026-12-08T00:10:05Z"),
            assistant("m2", 250, [], "2026-12-08T00:11:00Z"),
        ])
        self.assertEqual((run["turns"], run["cache_read"], run["tool_calls"]), (2, 350, 1))


class CollectTest(unittest.TestCase):
    def write_run(self, root, agent, entries, session="session", name="agent-a"):
        folder = os.path.join(root, "project", session, "subagents")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name + ".meta.json"), "w", encoding="utf-8") as handle:
            json.dump({"agentType": agent}, handle)
        with open(os.path.join(folder, name + ".jsonl"), "w", encoding="utf-8") as handle:
            handle.write("\n".join(json.dumps(e) for e in entries) + "\n")

    def one_turn_run(self):
        return [
            user_prompt("go", "2026-12-08T00:00:00Z"),
            assistant("m1", 100, [], "2026-12-08T00:01:00Z"),
        ]

    def two_turn_run(self):
        return self.one_turn_run() + [assistant("m2", 250, [], "2026-12-08T00:02:00Z")]

    # 以下依據 firmware-workflow #48: 接續對話時同一份執行紀錄會複製到另一個 session 資料夾，只算一次
    def test_same_file_name_in_two_sessions_is_counted_once(self):
        with tempfile.TemporaryDirectory() as root:
            self.write_run(root, "fw-code-writer", self.one_turn_run(), session="session-a")
            self.write_run(root, "fw-code-writer", self.one_turn_run(), session="session-b")
            runs = agent_stats.collect(root, "fw-code-writer", "2026-12-08")
        self.assertEqual(len(runs), 1)

    def test_larger_copy_is_kept_when_its_session_sorts_first(self):
        with tempfile.TemporaryDirectory() as root:
            self.write_run(root, "fw-code-writer", self.two_turn_run(), session="session-a")
            self.write_run(root, "fw-code-writer", self.one_turn_run(), session="session-b")
            runs = agent_stats.collect(root, "fw-code-writer", "2026-12-08")
        self.assertEqual([(run["turns"], run["cache_read"]) for run in runs], [(2, 350)])

    def test_larger_copy_is_kept_when_its_session_sorts_last(self):
        with tempfile.TemporaryDirectory() as root:
            self.write_run(root, "fw-code-writer", self.one_turn_run(), session="session-a")
            self.write_run(root, "fw-code-writer", self.two_turn_run(), session="session-b")
            runs = agent_stats.collect(root, "fw-code-writer", "2026-12-08")
        self.assertEqual([(run["turns"], run["cache_read"]) for run in runs], [(2, 350)])

    def test_different_file_names_are_each_counted(self):
        with tempfile.TemporaryDirectory() as root:
            self.write_run(root, "fw-code-writer", self.one_turn_run(), session="session-a", name="agent-a")
            self.write_run(root, "fw-code-writer", self.two_turn_run(), session="session-b", name="agent-b")
            runs = agent_stats.collect(root, "fw-code-writer", "2026-12-08")
        self.assertEqual(sorted(run["turns"] for run in runs), [1, 2])

    # 依據 firmware-workflow #47: --since 比對的起始時間只看 user 或 assistant 的紀錄
    def test_attachment_dated_before_since_keeps_run_started_after_since(self):
        with tempfile.TemporaryDirectory() as root:
            self.write_run(root, "fw-test-writer", [
                attachment("2026-12-07T23:00:00Z"),
                user_prompt("go", "2026-12-08T00:10:00Z"),
                assistant("m1", 0, [], "2026-12-08T00:11:00Z"),
            ])
            runs = agent_stats.collect(root, "fw-test-writer", "2026-12-08")
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["start"], "2026-12-08T00:10:00Z")


class SummarizeTest(unittest.TestCase):
    def test_median_p90_and_max(self):
        runs = [{k: 0 for k in agent_stats.METRICS} for _ in range(20)]
        for run, turns in zip(runs, list(range(1, 20)) + [100]):
            run["turns"] = turns
        summary = agent_stats.summarize(runs)
        self.assertEqual(summary["turns"], {"sum": 290, "median": 10.5, "p90": 19, "max": 100})


if __name__ == "__main__":
    unittest.main()
