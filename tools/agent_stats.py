"""統計某個 subagent 的執行紀錄：輪數、cache read、牆鐘時間，以及重複做的事。

用法：python agent_stats.py --agent fw-test-writer [--since 2026-12-08] [--root <projects 資料夾>] [--json]
資料來源是 ~/.claude/projects/**/subagents/*.meta.json 與同名的 .jsonl（firmware-workflow #40）。
"""
import argparse
import collections
import datetime
import glob
import json
import os
import re
import statistics
import sys

NOT_READ_MESSAGE = "File has not been read yet"
# 起訖時間只看這兩種：attachment 等其他紀錄的時間可能落在工作期間之外
TIMED_TYPES = ("user", "assistant")
BUILD_PATTERN = re.compile(r"cmake --build|\bmake\b|ninja")
CTEST_PATTERN = re.compile(r"\bctest\b")
CTEST_FILTER_PATTERN = re.compile(r"ctest[^|;&]*\s-R\b")
POLL_PATTERN = re.compile(r"\buntil\b|\bsleep\b")
P90_RATIO = 0.9
METRICS = (
    "turns", "cache_read", "duration_s", "tool_calls", "reads", "dup_reads", "builds",
    "builds_all", "ctest_all", "not_read_errors", "background_bash", "poll_bash",
)


def parse_time(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def parse_run(jsonl_path):
    """一份 subagent 紀錄 -> 一筆統計。同一個 message id 的 usage 只算一次。"""
    run = dict.fromkeys(METRICS, 0)
    seen_messages = set()
    seen_tools = set()
    reads = collections.Counter()
    stamps = []
    with open(jsonl_path, encoding="utf-8") as handle:
        for line in handle:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if entry.get("type") in TIMED_TYPES and entry.get("timestamp"):
                stamps.append(entry["timestamp"])
            message = entry.get("message") or {}
            content = message.get("content") if isinstance(message.get("content"), list) else []
            is_assistant = entry.get("type") == "assistant"
            if is_assistant and message.get("id") not in seen_messages:
                seen_messages.add(message.get("id"))
                run["turns"] += 1
                run["cache_read"] += (message.get("usage") or {}).get("cache_read_input_tokens", 0)
            for block in content:
                if is_assistant and block.get("type") == "tool_use" and block.get("id") not in seen_tools:
                    seen_tools.add(block.get("id"))
                    count_tool_use(run, reads, block)
                elif block.get("type") == "tool_result":
                    if NOT_READ_MESSAGE in json.dumps(block.get("content"), ensure_ascii=False):
                        run["not_read_errors"] += 1
    run["dup_reads"] = sum(n - 1 for n in reads.values() if n > 1)
    if len(stamps) > 1:
        run["duration_s"] = (parse_time(max(stamps)) - parse_time(min(stamps))).total_seconds()
    run["start"] = min(stamps) if stamps else ""
    return run


def count_tool_use(run, reads, block):
    name = block.get("name")
    tool_input = block.get("input") or {}
    run["tool_calls"] += 1
    if name == "Read":
        run["reads"] += 1
        reads[tool_input.get("file_path", "")] += 1
    if name not in ("Bash", "PowerShell"):
        return
    command = tool_input.get("command", "")
    if tool_input.get("run_in_background"):
        run["background_bash"] += 1
    if POLL_PATTERN.search(command):
        run["poll_bash"] += 1
    if BUILD_PATTERN.search(command):
        run["builds"] += 1
        if "--target" not in command:
            run["builds_all"] += 1
    if CTEST_PATTERN.search(command) and not CTEST_FILTER_PATTERN.search(command):
        run["ctest_all"] += 1


def collect(root, agent, since):
    # 同一份執行紀錄可能複製在多個 session 資料夾（檔名相同），只算檔案最大的那一份
    copies = {}
    for meta in glob.glob(os.path.join(root, "**", "subagents", "*.meta.json"), recursive=True):
        try:
            with open(meta, encoding="utf-8") as handle:
                if json.load(handle).get("agentType") != agent:
                    continue
        except (OSError, ValueError):
            continue
        jsonl = meta[: -len(".meta.json")] + ".jsonl"
        if not os.path.exists(jsonl):
            continue
        name = os.path.basename(jsonl)
        if name not in copies or os.path.getsize(jsonl) > os.path.getsize(copies[name]):
            copies[name] = jsonl
    runs = [run for run in map(parse_run, copies.values()) if run["start"][:10] >= since]
    return sorted(runs, key=lambda r: r["start"])


def summarize(runs):
    summary = {"runs": len(runs)}
    for key in METRICS:
        values = sorted(r[key] for r in runs)
        if not values:
            continue
        summary[key] = {
            "sum": sum(values),
            "median": statistics.median(values),
            "p90": values[int(len(values) * P90_RATIO)],
            "max": values[-1],
        }
    return summary


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", required=True)
    parser.add_argument("--since", default="0000-00-00")
    parser.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarize(collect(args.root, args.agent, args.since))
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    print(f"runs={summary['runs']}")
    for key in METRICS:
        if key in summary:
            s = summary[key]
            print(f"{key}: sum={s['sum']:,.0f} median={s['median']:,.0f} p90={s['p90']:,.0f} max={s['max']:,.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
