"""SessionStart hook：開工時檢查三個專案的 mutation 排程。

依據：firmware-workflow #17、ADR-0001。排程停了沒人發現已出現兩次（2026-11-20、2026-11-30）。
輸出每個排程的狀態、它自己最近一次建出的 pipeline（排程回應的 last_pipeline）與 test:mutation 的結果；
需要處理的（停用沒標記、標記過期、很久沒跑、被取消或失敗、API 失敗）列在最前面。

刻意暫停的排程，在 description 開頭寫 `[暫停 至 YYYY-MM-DD] 原因`；日期當天仍有效，
隔天起視為過期。標記格式錯誤視為沒有標記。

hook 本身出錯時不放行成「沒問題」：輸出「這次沒檢查成功」與原因，結束碼仍是 0（不擋住開工）。
"""
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

TAIPEI = timezone(timedelta(hours=8))
GLAB_FALLBACK = r"C:\Users\02172\AppData\Local\Programs\glab\glab.exe"
GLAB_TIMEOUT_S = 8
# 推測值：排程每天跑一次，容許一次被取消或排隊；沒有需求來源，累積實際資料後再調整（#17）
STALE_DAYS = 2
REASON_CHARS = 20
MUTATION_JOB = "test:mutation"
PROJECTS = [
    ("basestation", "Enni/smart-road-active-warning-system_basestation", 5),
    ("bootloader", "Enni/smart-road-active-warning-system_bootloader", 6),
    ("controller", "Enni/smart-road-active-warning-system_controller", 7),
    ("controller-security", "Enni/smart-road-active-warning-system_controller", 10),
]
MARKER = re.compile(r"^\[暫停 至 (\d{4}-\d{2}-\d{2})\]\s*(.*)$", re.DOTALL)


def parse_marker(description):
    """回傳 (恢復日期, 原因)；沒有標記或格式錯誤回傳 None。"""
    found = MARKER.match(description or "")
    if not found:
        return None
    try:
        until = datetime.strptime(found.group(1), "%Y-%m-%d").date()
    except ValueError:
        return None
    return until, found.group(2).strip()


def short(reason):
    """提示只留原因的開頭，描述後面常接原本的說明。"""
    return reason if len(reason) <= REASON_CHARS else reason[:REASON_CHARS] + "…"


def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def check_project(name, project_path, schedule_id, fetch, now):
    """回傳 {"name", "alerts", "notes"}；API 失敗或缺欄位時 alerts 寫「這次沒檢查成功」。"""
    alerts, notes = [], []
    try:
        base = "projects/" + quote(project_path, safe="")
        sched = fetch(f"{base}/pipeline_schedules/{schedule_id}")
        active = sched["active"]
        description = sched.get("description") or ""
        # 最近一次要看這個排程自己建出的 pipeline：同一個專案有兩個排程時，
        # 專案層級的 source=schedule 清單會把另一個排程的結果當成這個的
        latest = sched.get("last_pipeline")
        mutation_job = None
        if latest:
            jobs = fetch(f"{base}/pipelines/{latest['id']}/jobs?per_page=100")
            mutation_job = next((j for j in jobs if j["name"] == MUTATION_JOB), None)
            status = latest["status"]
            days = (now.date() - parse_time(latest["created_at"]).astimezone(TAIPEI).date()).days
    except Exception as error:  # noqa: BLE001  任何失敗都要說「沒檢查成功」，不能當成沒問題
        return {"name": name, "alerts": [f"這次沒檢查成功：{type(error).__name__}: {error}"], "notes": []}

    today = now.date()
    marker = parse_marker(description)
    paused_note = None
    if not active:
        if marker is None:
            alerts.append("排程停用，描述開頭沒有暫停標記")
        elif today > marker[0]:
            alerts.append(f"排程停用，暫停標記已過期（至 {marker[0]}）：{marker[1]}")
        else:
            paused_note = f"刻意暫停至 {marker[0]}：{short(marker[1])}"
    state = "啟用" if active else "停用"
    notes.append(paused_note or f"排程{state}")

    if latest is None:
        if active:
            alerts.append("沒有任何排程 pipeline 的紀錄")
        else:
            notes.append("沒有排程 pipeline 的紀錄")
        return {"name": name, "alerts": alerts, "notes": notes}

    job_text = f"{MUTATION_JOB} {mutation_job['status']}" if mutation_job else f"沒有 {MUTATION_JOB} job"
    notes.append(f"最近一次排程 pipeline：{status}，{days} 天前；{job_text}")
    if active:
        if days > STALE_DAYS:
            alerts.append(f"最近一次排程 pipeline 超過 {STALE_DAYS} 天（{days} 天前）")
        if status in ("canceled", "failed"):
            alerts.append(f"最近一次排程 pipeline 是 {status}")
        if mutation_job and mutation_job["status"] in ("canceled", "failed"):
            suffix = "，不算跑過" if mutation_job["status"] == "canceled" else ""
            alerts.append(f"{MUTATION_JOB} 是 {mutation_job['status']}{suffix}")
    return {"name": name, "alerts": alerts, "notes": notes}


def check_all(fetch, now):
    with ThreadPoolExecutor(max_workers=len(PROJECTS)) as pool:
        futures = [pool.submit(check_project, name, path, sid, fetch, now) for name, path, sid in PROJECTS]
        return [f.result() for f in futures]


def render(results):
    lines = ["mutation 排程檢查（firmware-workflow #17）："]
    for result in results:
        if result["alerts"]:
            lines.append(f"- {result['name']}：需要處理")
            lines += [f"  - {alert}" for alert in result["alerts"]]
        else:
            lines.append(f"- {result['name']}：{'；'.join(result['notes'])}")
    return "\n".join(lines)


def hook_json(text):
    return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                              "additionalContext": text}}, ensure_ascii=False)


def glab_fetch(path):
    done = subprocess.run([shutil.which("glab") or GLAB_FALLBACK, "api", path],
                          capture_output=True, text=True, encoding="utf-8", timeout=GLAB_TIMEOUT_S)
    if done.returncode != 0:
        raise RuntimeError((done.stderr or done.stdout).strip()[:200])
    return json.loads(done.stdout)


def main():
    try:
        text = render(check_all(glab_fetch, datetime.now(TAIPEI)))
    except Exception as error:  # noqa: BLE001
        text = f"mutation 排程檢查：這次沒檢查成功：{type(error).__name__}: {error}"
    print(hook_json(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
