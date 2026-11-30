"""依 test:mutation 的報告，替不符合的 mutant 在對應專案開 issue。

依據：firmware-workflow #18、ADR-0001。

用法（在任何資料夾都可以）：
    python open_mutation_issues.py <basestation|bootloader|controller> [--job <id>] [--dry-run]

不給 --job 時，取該專案最近一次排程 pipeline 的 test:mutation job。報告是 job 的 artifact
`mutation-report.json`（ci-common 的 mutate.py --report）。

- SURVIVED、COLLATERAL、TIMEOUT 各開一張；TIMEOUT 在引擎裡已經重跑過一次，報告裡仍是 TIMEOUT 才會到這裡
- BUILD、ERROR 沒有量到測試，不開 issue，只列在輸出
- 標題帶 `[<mutant id>]`；同 id 已有開著的 issue 不重開；只有已關閉的就開新的，內文引用舊的
- 報告讀不到、缺欄位：結束碼 2，說明原因，不當成沒有不符合的 mutant
- 有 issue 開失敗：結束碼 1，列出失敗的 mutant id；已開成功的下次執行時不會重複開
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
from check_mutation_schedules import GLAB_FALLBACK, MUTATION_JOB, PROJECTS, glab_fetch  # noqa: E402

REPORT_FILE = "mutation-report.json"
OPEN_STATUSES = ("SURVIVED", "COLLATERAL", "TIMEOUT")
NOT_JUDGED = ("BUILD", "ERROR")
KNOWN_STATUSES = ("KILLED",) + OPEN_STATUSES + NOT_JUDGED
REQUIRED_FIELDS = ("id", "status", "diff", "kills", "note", "rerun")
MEANING = {
    "SURVIVED": "kills 裡的測試沒有發現這個改動：要修的是測試，不是 mutant",
    "COLLATERAL": "這個 mutant 讓 kills 以外的測試失敗：確認 kills 該不該加上這些測試，或縮小 mutant",
    "TIMEOUT": "kills 裡的測試都失敗，而且至少一個是逾時；重跑一次仍是逾時",
}


class ReportError(Exception):
    """報告讀不到或內容不對。"""


def validate_report(document):
    mutants = document.get("mutants") if isinstance(document, dict) else None
    if not isinstance(mutants, list):
        raise ReportError("報告沒有 mutants 清單")
    for position, item in enumerate(mutants):
        if not isinstance(item, dict):
            raise ReportError(f"第 {position + 1} 筆不是物件")
        for field in REQUIRED_FIELDS:
            if field not in item:
                raise ReportError(f"第 {position + 1} 筆（{item.get('id', '?')}）缺欄位 {field}")
        if item["status"] not in KNOWN_STATUSES:
            raise ReportError(f"{item['id']} 的 status 不認得：{item['status']}")
    return mutants


def issue_title(item):
    return f"mutation 不符合：[{item['id']}] {item['status']}"


def issue_body(item, job_url, previous=None):
    lines = [f"mutation 檢查有一個 mutant 不符合 catalog。", "",
             f"- mutant：`{item['id']}`", f"- 結論：{item['status']}（{MEANING[item['status']]}）",
             f"- 報告：{job_url}"]
    if item["rerun"]:
        lines.append("- 逾時的 mutant 已重跑一次，結果相同")
    if previous:
        lines.append(f"- 之前處理過同一個 mutant：{previous}")
    lines += ["", "## 改動", "", "```diff", item["diff"], "```", "",
              "## kills", ""] + [f"- {name}" for name in item["kills"]]
    lines += ["", "## 引擎的說明", "", item["note"]]
    return "\n".join(lines) + "\n"


def find_issues(fetch, base, mutant_id):
    """-> (開著的 issue 或 None, 已關閉的 issue 清單)。標題要含完整的 `[id]`，只比對 id 的一部分不算。"""
    token = f"[{mutant_id}]"
    found = fetch(f"{base}/issues?state=all&in=title&search={quote(mutant_id)}&per_page=100")
    same = [issue for issue in found if token in issue["title"]]
    opened = next((issue for issue in same if issue["state"] == "opened"), None)
    return opened, [issue for issue in same if issue["state"] != "opened"]


def latest_mutation_job(fetch, base):
    pipelines = fetch(f"{base}/pipelines?source=schedule&per_page=1")
    if not pipelines:
        raise ReportError("沒有任何排程 pipeline 的紀錄")
    jobs = fetch(f"{base}/pipelines/{pipelines[0]['id']}/jobs?per_page=100")
    job = next((j for j in jobs if j["name"] == MUTATION_JOB), None)
    if job is None:
        raise ReportError(f"最近一次排程 pipeline 沒有 {MUTATION_JOB} job")
    return job


def run(project_name, fetch, create, job_id=None, dry_run=False):
    """-> {"created", "existing", "failed", "not_judged", "would_create", "job_url"}。"""
    path = next((p for name, p, _ in PROJECTS if name == project_name), None)
    if path is None:
        raise ReportError(f"不認得的專案：{project_name}")
    base = "projects/" + quote(path, safe="")
    try:
        job = fetch(f"{base}/jobs/{job_id}") if job_id else latest_mutation_job(fetch, base)
        document = fetch(f"{base}/jobs/{job['id']}/artifacts/{REPORT_FILE}")
    except ReportError:
        raise
    except Exception as error:  # noqa: BLE001  讀不到報告要說明，不能當成沒有不符合的 mutant
        raise ReportError(f"讀不到報告：{error}") from error
    mutants = validate_report(document)

    result = {"created": [], "existing": [], "failed": [], "would_create": [],
              "not_judged": [m["id"] for m in mutants if m["status"] in NOT_JUDGED],
              "job_url": job["web_url"]}
    for item in (m for m in mutants if m["status"] in OPEN_STATUSES):
        opened, closed = find_issues(fetch, base, item["id"])
        if opened:
            result["existing"].append({"id": item["id"], "iid": opened["iid"]})
            continue
        previous = ", ".join(f"#{issue['iid']}" for issue in closed) or None
        if dry_run:
            result["would_create"].append({"id": item["id"], "status": item["status"]})
            continue
        try:
            made = create(f"{base}/issues", issue_title(item), issue_body(item, job["web_url"], previous))
        except Exception as error:  # noqa: BLE001  一張失敗不能讓其他張不開
            result["failed"].append({"id": item["id"], "error": str(error)})
            continue
        result["created"].append({"id": item["id"], "iid": made["iid"]})
    return result


def glab_create(path, title, body):
    done = subprocess.run(
        [shutil.which("glab") or GLAB_FALLBACK, "api", "-X", "POST", path,
         "-f", f"title={title}", "-f", f"description={body}"],
        capture_output=True, text=True, encoding="utf-8", timeout=30)
    if done.returncode != 0:
        raise RuntimeError((done.stderr or done.stdout).strip()[:200])
    return json.loads(done.stdout)


def render(project_name, result):
    lines = [f"{project_name}：報告 {result['job_url']}"]
    lines += [f"- 已開 #{i['iid']}：{i['id']}" for i in result["created"]]
    lines += [f"- 已有開著的 #{i['iid']}：{i['id']}" for i in result["existing"]]
    lines += [f"- 會開（dry-run）：{i['id']} {i['status']}" for i in result["would_create"]]
    lines += [f"- 開失敗：{i['id']}：{i['error']}" for i in result["failed"]]
    if result["not_judged"]:
        lines.append("- BUILD／ERROR（沒量到測試，沒有開 issue）：" + ", ".join(result["not_judged"]))
    if not (result["created"] or result["existing"] or result["would_create"] or result["failed"]):
        lines.append("- 沒有不符合的 mutant")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", choices=[name for name, _, _ in PROJECTS])
    parser.add_argument("--job", type=int, help="指定 test:mutation 的 job id，預設取最近一次排程的")
    parser.add_argument("--dry-run", action="store_true", help="只列出會開哪些 issue")
    args = parser.parse_args()
    try:
        result = run(args.project, glab_fetch, glab_create, job_id=args.job, dry_run=args.dry_run)
    except ReportError as error:
        print(f"{args.project}：沒有處理：{error}", file=sys.stderr)
        return 2
    print(render(args.project, result))
    return 1 if result["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
