#!/usr/bin/env python3
"""記下 CI 失敗的原因類型，累積後看哪一類最多、該補流程的哪裡。

記錄檔：D:/claude-config/logs/ci-failures.jsonl（每台電腦各自一份，不進 repo；--file 可改）。

    python log_failure.py add --repo basestation --mr 53 --job test:host \
        --category skipped-step --evidence "pr-checklist 第 4 項沒有輸出" [--fix <sha>]
    python log_failure.py summary
"""
import argparse
import collections
import datetime
import json
import os
import sys

DEFAULT_FILE = r"D:\claude-config\logs\ci-failures.jsonl"

# 類別 -> (說明, 對應的流程改善)
CATEGORIES = {
    "skipped-step": (
        "忘了執行：前置檢查清單有對應項目，PR 前沒有跑或沒有貼輸出",
        "只靠規則文字會被漏掉：把這一項做成 hook 或腳本（permissions-settings.md 的原則），不靠記得",
    ),
    "missing-in-checklist": (
        "清單沒有：CI 有這個 job，pr-checklist.md 沒有對應項目",
        "把這個 job 的本機指令補進 pr-checklist.md；本機跑不了的寫「未跑」與原因",
    ),
    "local-ci-mismatch": (
        "本機與 CI 不一致：清單項目跑過而且通過，CI 的同一個 job 仍失敗",
        "找出差別（工具版本、路徑、changes 範圍、檢查範圍），讓清單的指令和 CI 的 script 一致",
    ),
    "wrong-logic": (
        "想的不對：檢查有跑，輸出已經看得出失敗，或預期值與 issue 的 spec 不符，仍認定沒問題；或程式邏輯本身錯",
        "回到 spec：issue 缺邊界與失敗路徑就補；情境清單漏項就補；測試寫弱就交 fw-test-writer 補",
    ),
    "wrong-fix": (
        "修正方向錯：修正後同一個 job 的第一個錯誤行沒變",
        "診斷沒有找到真正的原因：多重現一步、讀完整 log，再修；這一類重複出現時調整 ci-fix 的診斷步驟",
    ),
    "env": ("環境：runner、網路、逾時，不是這個 MR 造成", "照 stuck-ci-jobs.md；同一種重複出現時查 runner"),
    "base-broken": ("目標分支本來就壞，不是這個 MR 造成", "回報，另開 MR 修目標分支"),
    "unknown": (
        "無法判斷：接手時看不到 PR 前的紀錄（例如新對話接手別人開的 MR）",
        "不猜；MR 描述寫上前置檢查的實際輸出，之後才判斷得出來",
    ),
}


def add(args):
    entry = {
        "date": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "repo": args.repo,
        "mr": args.mr,
        "job": args.job,
        "category": args.category,
        "evidence": args.evidence,
        "fix": args.fix,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.file)), exist_ok=True)
    with open(args.file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"已記錄：{args.repo} !{args.mr} {args.job} → {args.category}")


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def summary(args):
    entries = load(args.file)
    if not entries:
        print("沒有記錄")
        return
    counts = collections.Counter(e["category"] for e in entries)
    print(f"共 {len(entries)} 筆（{args.file}）\n")
    for category, n in counts.most_common():
        desc, improve = CATEGORIES.get(category, (category, "（未定義的類別）"))
        print(f"{n:>3}  {category}：{desc}")
        print(f"     改善：{improve}")
    print("\n最近 5 筆：")
    for e in entries[-5:]:
        print(f"  {e['date'][:10]} {e['repo']} !{e['mr']} {e['job']} → {e['category']}：{e['evidence']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=DEFAULT_FILE)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--repo", required=True)
    a.add_argument("--mr", type=int, required=True)
    a.add_argument("--job", required=True)
    a.add_argument("--category", required=True, choices=sorted(CATEGORIES))
    a.add_argument("--evidence", required=True, help="判斷依據：看到了什麼")
    a.add_argument("--fix", default="", help="修正的 commit sha")
    a.set_defaults(func=add)
    s = sub.add_parser("summary")
    s.set_defaults(func=summary)
    args = ap.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
