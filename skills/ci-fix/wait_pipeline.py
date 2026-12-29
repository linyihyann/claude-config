#!/usr/bin/env python3
"""等一個 MR 的 pipeline 跑完，印出結果 JSON 後結束。

用法（不在那個 MR 的 repo 裡執行時要加 --project <專案 id>；ci-common 一律加 --project 130）：
    python wait_pipeline.py <MR iid> [--sha <推上去的 head sha>] [--project :id]
                            [--interval 60] [--max-wait 90]

--sha：只看這個 commit 的 pipeline。push 之後一定要帶，否則會讀到上一條已失敗的 pipeline。
結束碼：0 pipeline 到終態（success、failed、canceled、skipped），或 MR 被關閉（mr_state 是 closed）；
        2 超過 --max-wait 還在跑；3 glab 連續失敗。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

GLAB_FALLBACK = r"C:\Users\02172\AppData\Local\Programs\glab\glab.exe"
TERMINAL = {"success", "failed", "canceled", "skipped"}
MAX_API_ERRORS = 5


def glab_path():
    return shutil.which("glab") or GLAB_FALLBACK


def api(path):
    done = subprocess.run(
        [glab_path(), "api", path],
        capture_output=True, text=True, encoding="utf-8",
    )
    if done.returncode != 0:
        raise RuntimeError((done.stderr or done.stdout).strip())
    return json.loads(done.stdout)


def pick_pipeline(pipelines, sha):
    for p in pipelines:  # GitLab 由新到舊排
        if sha is None or p["sha"].startswith(sha) or sha.startswith(p["sha"]):
            return p
    return None


def summarize(project, iid, pipeline):
    mr = api(f"projects/{project}/merge_requests/{iid}")
    jobs = api(f"projects/{project}/pipelines/{pipeline['id']}/jobs?scope[]=failed&per_page=100")
    return {
        "pipeline_id": pipeline["id"],
        "status": pipeline["status"],
        "sha": pipeline["sha"],
        "web_url": pipeline["web_url"],
        "mr_state": mr["state"],
        "merge_status": mr.get("merge_status"),
        "failed_jobs": [
            {
                "id": j["id"],
                "name": j["name"],
                "stage": j["stage"],
                "failure_reason": j.get("failure_reason"),
                "allow_failure": j.get("allow_failure"),
            }
            for j in jobs
        ],
    }


def closed_summary(project, iid, pipeline):
    """MR 被關閉（沒合併）時回傳摘要；還開著或已合併回傳 None。"""
    mr = api(f"projects/{project}/merge_requests/{iid}")
    if mr["state"] != "closed":
        return None
    return {
        "status": pipeline["status"] if pipeline else "none",
        "sha": pipeline["sha"] if pipeline else None,
        "mr_state": "closed",
        "merge_status": mr.get("merge_status"),
        "failed_jobs": [],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("iid", type=int)
    ap.add_argument("--sha")
    ap.add_argument("--project", default=":id")
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--max-wait", type=int, default=90, help="分鐘")
    args = ap.parse_args()

    deadline = time.time() + args.max_wait * 60
    errors = 0
    p = None
    while True:
        try:
            pipelines = api(f"projects/{args.project}/merge_requests/{args.iid}/pipelines")
            errors = 0
            p = pick_pipeline(pipelines, args.sha)
            if p and p["status"] in TERMINAL:
                print(json.dumps(summarize(args.project, args.iid, p), ensure_ascii=False))
                return 0
            closed = closed_summary(args.project, args.iid, p)
            if closed:
                print(json.dumps(closed, ensure_ascii=False))
                return 0
        except RuntimeError as e:
            errors += 1
            print(f"glab 失敗（{errors}/{MAX_API_ERRORS}）：{e}", file=sys.stderr)
            if errors >= MAX_API_ERRORS:
                return 3
        if time.time() >= deadline:
            print(json.dumps({"status": "timeout", "max_wait_minutes": args.max_wait,
                              "pipeline": p and {"id": p["id"], "status": p["status"]}},
                             ensure_ascii=False))
            return 2
        time.sleep(args.interval)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    sys.exit(main())
