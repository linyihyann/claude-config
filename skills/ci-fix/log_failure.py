#!/usr/bin/env python3
"""記下開發過程中的錯誤、原因與解決方案；同一個錯誤出現第二次時，要求更強的解決方案。

規則見 rules/errors-once.md：同一個錯誤可以出現一次，不可以出現兩次。
--stage 是「錯誤出在哪個階段」：ci（預設）、fw-test-writer、fw-code-writer、fw-mutant-writer、
fw-reviewer，或其他自訂名稱。審查退回的必須修正，記在寫出那個錯誤的階段。
記錄檔：D:/claude-config/logs/ci-failures.jsonl（每台電腦各自一份，不進 repo；--file 可改）。

    python log_failure.py add --repo basestation --mr 53 --job test:host \
        --category skipped-step --evidence "pr-checklist 第 4 項沒有輸出" \
        --solution "把第 4 項做成 pre-push 腳本" --level script \
        [--stage ci] [--scenario ...] [--fix <sha>] [--signature <key>]
    python log_failure.py summary [--repo basestation] [--stage ci] [--category wrong-logic]
    python log_failure.py lessons --stage fw-test-writer [--repo basestation]   # 給 subagent 開工前看
"""
import argparse
import collections
import datetime
import json
import os
import sys

DEFAULT_FILE = r"D:\claude-config\logs\ci-failures.jsonl"

# 解決方案的強度，由弱到強。同一個錯誤再出現，代表上次的方案擋不住，這次要更強。
LEVELS = ["rule", "checklist", "script", "hook"]
LEVEL_HELP = {
    "rule": "規則或文件的文字（靠 Claude 記得，最弱）",
    "checklist": "加進 pr-checklist.md 或情境清單（靠逐項執行）",
    "script": "腳本或測試（跑了就會失敗，但要有人跑）",
    "hook": "hook 或 CI 檢查（不靠記得，機械擋住）",
}

# 類別 -> (三類根因, 說明, 解決方向)
CATEGORIES = {
    "skipped-step": (
        "忘了執行",
        "前置檢查清單有對應項目，PR 前沒有跑或沒有貼輸出",
        "只靠規則文字會被漏掉：做成 hook 或腳本，不靠記得",
    ),
    "missing-in-checklist": (
        "設計有問題",
        "CI 有這個 job，pr-checklist.md 沒有對應項目",
        "把這個 job 的本機指令補進 pr-checklist.md；本機跑不了的寫「未跑」與原因",
    ),
    "local-ci-mismatch": (
        "設計有問題",
        "清單項目跑過而且通過，CI 的同一個 job 仍失敗",
        "找出差別（工具版本、路徑、changes 範圍、檢查範圍），讓清單的指令和 CI 的 script 一致",
    ),
    "wrong-logic": (
        "沒想清楚",
        "檢查有跑，輸出已經看得出失敗，或預期值與 issue 的 spec 不符，仍認定沒問題；或程式邏輯本身錯",
        "回到 spec：issue 缺邊界與失敗路徑就補；情境清單漏項就補；測試寫弱就補測試；填 --scenario",
    ),
    "wrong-fix": (
        "沒想清楚",
        "修正後同一個 job 的第一個錯誤行沒變",
        "診斷沒有找到真正的原因：多重現一步、讀完整 log，再修",
    ),
    "env": ("非自己造成", "runner、網路、逾時", "照 stuck-ci-jobs.md；同一種重複出現時查 runner"),
    "base-broken": ("非自己造成", "目標分支本來就壞", "回報，另開 MR 修目標分支"),
    "unknown": (
        "無法判斷",
        "接手時看不到 PR 前的紀錄",
        "不猜；MR 描述的 Evidence 寫上前置檢查的實際輸出，之後才判斷得出來",
    ),
}


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def add(args):
    signature = args.signature or f"{args.stage}:{args.job}:{args.category}"
    previous = [e for e in load(args.file) if e["repo"] == args.repo and e.get("signature") == signature]
    repeat = bool(previous)
    if repeat:
        last = previous[-1]
        last_level = last.get("level", "rule")
        print(
            f"重複的錯誤（第 {len(previous) + 1} 次）：{signature}\n"
            f"  上次 {last['date'][:10]} !{last['mr']} 的解決方案（{last_level}）：{last.get('solution', '（沒有記）')}\n"
            f"  它沒有擋住這個錯誤。先分析為什麼沒擋住，再選更強的方案。",
            file=sys.stderr,
        )
        if last_level != LEVELS[-1] and LEVELS.index(args.level) <= LEVELS.index(last_level):
            print(
                f"拒絕記錄：這次的方案強度（{args.level}）沒有高於上次（{last_level}）。"
                f"強度由弱到強：{' < '.join(LEVELS)}",
                file=sys.stderr,
            )
            return 2
    entry = {
        "date": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "repo": args.repo,
        "mr": args.mr,
        "stage": args.stage,
        "job": args.job,
        "signature": signature,
        "category": args.category,
        "group": CATEGORIES[args.category][0],
        "evidence": args.evidence,
        "solution": args.solution,
        "level": args.level,
        "scenario": args.scenario,
        "fix": args.fix,
        "repeat": repeat,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.file)), exist_ok=True)
    with open(args.file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"已記錄：{args.repo} !{args.mr} {args.job} → {entry['group']}／{args.category}，方案強度 {args.level}")
    return 0


def summary(args):
    entries = [
        e for e in load(args.file)
        if (not args.repo or e["repo"] == args.repo)
        and (not args.category or e["category"] == args.category)
        and (not args.stage or e.get("stage", "ci") == args.stage)
    ]
    if not entries:
        print("沒有記錄")
        return 0
    groups = collections.Counter(e.get("group", "?") for e in entries)
    print(f"共 {len(entries)} 筆（{args.file}）；" + "、".join(f"{g} {n}" for g, n in groups.most_common()))
    repeats = [e for e in entries if e.get("repeat")]
    print(f"重複出現的錯誤：{len(repeats)} 筆（應為 0；大於 0 代表上次的解決方案沒擋住）\n")
    for category, n in collections.Counter(e["category"] for e in entries).most_common():
        group, desc, direction = CATEGORIES.get(category, ("?", category, ""))
        print(f"{n:>3}  [{group}] {category}：{desc}\n     方向：{direction}")
    print("\n最近 5 筆：")
    for e in entries[-5:]:
        print(f"  {e['date'][:10]} {e['repo']} !{e['mr']} {e['job']} → {e['category']}"
              f"{'（重複）' if e.get('repeat') else ''}：{e['evidence']}")
        print(f"      方案（{e.get('level', '?')}）：{e.get('solution', '')}")
        if e.get("scenario"):
            print(f"      該補的情境：{e['scenario']}")
    return 0


MAX_LESSONS = 10


def lessons(args):
    """只列還要靠人記得的教訓（rule、checklist）。script、hook 層級的方案已經由機器擋住，不用再提醒。"""
    seen = set()
    picked = []
    for e in reversed(load(args.file)):
        if e.get("stage", "ci") != args.stage or (args.repo and e["repo"] != args.repo):
            continue
        if e.get("level") not in ("rule", "checklist"):
            continue
        text = e.get("scenario") or e.get("solution")
        if not text or text in seen:
            continue
        seen.add(text)
        picked.append(f"- [{e['category']}] {text}")
        if len(picked) == MAX_LESSONS:
            break
    print("\n".join(picked) if picked else "沒有記錄")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=DEFAULT_FILE)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--repo", required=True)
    a.add_argument("--stage", default="ci", help="錯誤出在哪個階段，預設 ci")
    a.add_argument("--mr", type=int, required=True)
    a.add_argument("--job", required=True)
    a.add_argument("--category", required=True, choices=sorted(CATEGORIES))
    a.add_argument("--evidence", required=True, help="判斷依據：看到了什麼")
    a.add_argument("--solution", required=True, help="怎麼做才不會再發生")
    a.add_argument("--level", required=True, choices=LEVELS,
                   help="；".join(f"{k}={v}" for k, v in LEVEL_HELP.items()))
    a.add_argument("--signature", default="", help="同一個錯誤的識別；預設是 <job>:<類別>")
    a.add_argument("--scenario", default="", help="wrong-logic：該補進情境清單的情境")
    a.add_argument("--fix", default="", help="修正的 commit sha")
    a.set_defaults(func=add)
    s = sub.add_parser("summary")
    s.add_argument("--repo", default="")
    s.add_argument("--stage", default="")
    s.add_argument("--category", default="", choices=[""] + sorted(CATEGORIES))
    s.set_defaults(func=summary)
    ls = sub.add_parser("lessons")
    ls.add_argument("--stage", required=True)
    ls.add_argument("--repo", default="")
    ls.set_defaults(func=lessons)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
