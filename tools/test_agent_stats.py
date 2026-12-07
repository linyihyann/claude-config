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


class SummarizeTest(unittest.TestCase):
    def test_median_p90_and_max(self):
        runs = [{k: 0 for k in agent_stats.METRICS} for _ in range(20)]
        for run, turns in zip(runs, list(range(1, 20)) + [100]):
            run["turns"] = turns
        summary = agent_stats.summarize(runs)
        self.assertEqual(summary["turns"], {"sum": 290, "median": 10.5, "p90": 19, "max": 100})


if __name__ == "__main__":
    unittest.main()
