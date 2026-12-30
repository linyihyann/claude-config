#!/usr/bin/env python3
"""SKILL.md 第 6 步的檢查全部通過才合併 MR。

用法（不在那個 MR 的 repo 裡執行時要加 --project <專案 id>）：
    python merge_mr.py <MR iid> --sha <測過的 head sha> --no-manual-items [--project :id] [--dry-run]

--no-manual-items：呼叫者確認審查沒有留下人工項目；有人工項目時不呼叫這支。
結束碼：0 已合併（--dry-run 時是檢查全過）；1 有檢查沒過或合併後狀態不是 merged；3 glab 失敗。
"""
import argparse
import json
import os
import subprocess
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wait_pipeline import glab_path, pick_pipeline  # noqa: E402

# rules/auto-commit-push-mr.md 列的「文件」
DOCUMENT_SUFFIXES = (".md", ".html", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".bmp", ".webp")
DOCUMENT_NAMES = ("VERSION",)
UNFINISHED = {"created", "waiting_for_resource", "preparing", "pending", "running"}
MIN_SHA_CHARS = 8


class NotFound(RuntimeError):
    pass


def request(path, method="GET", fields=None):
    command = [glab_path(), "api", "-X", method, path]
    for name, value in (fields or {}).items():
        command += ["-f", f"{name}={value}"]

    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    if done.returncode != 0:
        message = (done.stderr or done.stdout).strip()
        raise (NotFound if "404" in message else RuntimeError)(message)
    return json.loads(done.stdout)


def are_documents(diffs):
    paths = [path for diff in diffs for path in (diff["old_path"], diff["new_path"])]
    return all(path.lower().endswith(DOCUMENT_SUFFIXES) or os.path.basename(path) in DOCUMENT_NAMES
               for path in paths)


def only_documents_between(project, start, end):
    compared = request(f"projects/{project}/repository/compare?from={start}&to={end}&straight=true")
    return (not compared["compare_timeout"]) and are_documents(compared["diffs"])


def is_documents_only_mr(project, iid):
    changed = request(f"projects/{project}/merge_requests/{iid}/changes")
    diffs = changed["changes"]
    return bool(diffs) and (not changed.get("overflow")) and are_documents(diffs)


def has_ci(project, sha):
    try:
        request(f"projects/{project}/repository/files/.gitlab-ci.yml?ref={sha}")
    except NotFound:
        return False
    return True


def check_pipeline(project, pipelines, head):
    if not pipelines and not has_ci(project, head):
        return True, "repo 沒有 CI"

    tested = pick_pipeline(pipelines, head)
    if tested is None or tested["status"] != "success":
        head_status = tested["status"] if tested else "還沒有 pipeline"
        passed = next((p for p in pipelines if p["status"] == "success"), None)
        if passed is None or not only_documents_between(project, passed["sha"], head):
            return False, f"head 的 pipeline：{head_status}"
        tested = passed

    failed = request(f"projects/{project}/pipelines/{tested['id']}/jobs?scope[]=failed&per_page=100")
    blocking = [job["name"] for job in failed if not job.get("allow_failure")]
    if blocking:
        return False, f"pipeline {tested['id']} 失敗的 job：{'、'.join(blocking)}"

    allowed = "、".join(job["name"] for job in failed)
    note = f"；allow_failure 而失敗：{allowed}" if allowed else ""
    return True, f"pipeline {tested['id']} success{note}"


def check_target(project, target, head):
    branch = request(f"projects/{project}/repository/branches/{quote(target, safe='')}")
    target_head = branch["commit"]["id"]
    base = request(f"projects/{project}/repository/merge_base?refs[]={target_head}&refs[]={head}")["id"]
    if base == target_head:
        return True, f"{target} 沒有前進"
    if only_documents_between(project, base, target_head):
        return True, f"{target} 前進的部分只有文件"
    return False, f"{target} 在 MR 開出後前進，合併出來的程式沒有測過"


def run_checks(project, iid, mr, pipelines, sha, no_manual_items):
    head = mr["sha"]
    is_tested_head = head.startswith(sha)
    checks = [
        ("state", mr["state"] == "opened", mr["state"]),
        ("head", is_tested_head, f"來源分支 head {head[:8]}"),
        ("merge_status", mr.get("merge_status") == "can_be_merged", str(mr.get("merge_status"))),
        ("manual", no_manual_items, "沒有人工項目" if no_manual_items else "沒有帶 --no-manual-items"),
    ]
    is_documents_only = is_documents_only_mr(project, iid)
    if is_documents_only:
        checks.append(("pipeline", True, "MR 只改文件，不看 pipeline"))
    else:
        checks.append(("pipeline", *check_pipeline(project, pipelines, head)))
        checks.append(("target", *check_target(project, mr["target_branch"], head)))
    return checks, is_documents_only


def merge(args):
    mr_path = f"projects/{args.project}/merge_requests/{args.iid}"
    mr = request(mr_path)
    pipelines = request(f"{mr_path}/pipelines")
    checks, is_documents_only = run_checks(args.project, args.iid, mr, pipelines, args.sha,
                                           args.no_manual_items)
    for name, is_passed, detail in checks:
        print(f"{'PASS' if is_passed else 'FAIL'} {name}: {detail}")

    if not all(is_passed for _, is_passed, _ in checks):
        print("沒有合併")
        return 1
    if args.dry_run:
        print("--dry-run：檢查全過，沒有合併")
        return 0

    request(f"{mr_path}/merge", "PUT", {"sha": mr["sha"], "should_remove_source_branch": "true"})
    state = request(mr_path)["state"]
    print(f"合併後 state：{state}")
    if state != "merged":
        return 1

    if is_documents_only:
        for pipeline in pipelines:
            if pipeline["status"] in UNFINISHED:
                request(f"projects/{args.project}/pipelines/{pipeline['id']}/cancel", "POST")
                print(f"已取消 pipeline {pipeline['id']}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("iid", type=int)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--project", default=":id")
    parser.add_argument("--no-manual-items", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if len(args.sha) < MIN_SHA_CHARS:
        parser.error(f"--sha 至少 {MIN_SHA_CHARS} 個字元")

    try:
        return merge(args)
    except RuntimeError as error:
        print(f"glab 失敗：{error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
