"""Stop、SubagentStop、SessionStart hook：實機測試的結果和預期不同時，一定要交 bench-log-analyst 分析。

只讀報告資料夾裡的 result.json（ci-common toolkit/board-test/hw_report.py 寫的），不從報告或 log 的文字猜：
  status            running、passed、failed、not_run
  expected_failure  這次本來就該失敗的原因（對照用），沒有就是空字串
  session           跑測試的對話，手動跑的是空字串
  pid、started      status 是 running 而行程已經不在，就是中途斷掉
三個時機：
  Stop          這個對話跑的測試還沒分析，擋下。agent 還在分析、測試還在跑時放行。同一份最多要求 3 次，
                agent 一直失敗時對話才停得下來；之後由 SessionStart 繼續列出
  SubagentStop  agent 結束時把它的回報存成 analysis.md，這個檔案就是「已分析」。回報的「報告資料夾」寫了
                這個資料夾，而且它真的讀過裡面的檔案才算；只拿來對照的那一次不算
  SessionStart  列出所有還沒分析的，包括手動跑的、對話已經關掉的
hook 本身出錯時一律放行。
"""
import ctypes
import json
import os
import re
import sys
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

ANALYST = "bench-log-analyst"
REPORT_ROOT = Path(r"D:\04. Test Report")  # hw_report.py 的 REPORT_ROOT，依據 rules/hil-tests.md
RESULT_FILE, ANALYSIS_FILE, REQUESTS_FILE = "result.json", "analysis.md", "analysis-requests.txt"
MAX_REQUESTS = 3
DECLARED_FOLDER = re.compile(r"^\W*報告資料夾[：:]\s*(.+?)\s*$", re.MULTILINE)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
FILETIME_UNIX_EPOCH = 116444736000000000  # 1601 到 1970，單位 100 ns
FILETIME_PER_SECOND = 10_000_000


def process_created_at(pid):
    """行程還在執行時傳回它的啟動時間（Unix 秒），不在時傳回 None。"""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    handle = wintypes.HANDLE(handle)
    try:
        exit_code = wintypes.DWORD()
        times = [wintypes.FILETIME() for _ in range(4)]
        if not (kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
                and kernel32.GetProcessTimes(handle, *map(ctypes.byref, times))):
            return None
        if exit_code.value != STILL_ACTIVE:
            return None
        created = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
        return (created - FILETIME_UNIX_EPOCH) / FILETIME_PER_SECOND
    finally:
        kernel32.CloseHandle(handle)


def is_still_running(result):
    if result["status"] != "running":
        return False
    created = process_created_at(result["pid"])
    # 比測試晚啟動的，是後來用到同一個編號的別的行程
    return created is not None and created <= datetime.fromisoformat(result["started"]).timestamp()


def needs_analysis(result):
    if is_still_running(result):
        return False
    return result["status"] != ("failed" if result["expected_failure"] else "passed")


def open_runs(root):
    """還沒分析的（資料夾, result）。"""
    runs = []
    for result_path in sorted(root.glob(f"*/{RESULT_FILE}")):
        if (result_path.parent / ANALYSIS_FILE).exists():
            continue
        try:
            result = json.loads(result_path.read_text(encoding="utf-8"))
            if needs_analysis(result):
                runs.append((result_path.parent, result))
        except (OSError, ValueError, KeyError, TypeError):
            continue  # 一個壞掉的檔案不影響其他份
    return runs


def is_analysis_going_on(hook_input):
    return any(task.get("type") == "subagent" and task.get("agent_type") == ANALYST and task.get("status") == "running"
               for task in hook_input.get("background_tasks") or [])


def request_count(folder):
    try:
        return int((folder / REQUESTS_FILE).read_text(encoding="ascii"))
    except (OSError, ValueError):
        return 0


def on_stop(hook_input, root):
    if is_analysis_going_on(hook_input):
        return None
    folders = [folder for folder, result in open_runs(root)
               if result["session"] == hook_input["session_id"] and request_count(folder) < MAX_REQUESTS]
    if not folders:
        return None
    for folder in folders:
        (folder / REQUESTS_FILE).write_text(str(request_count(folder) + 1), encoding="ascii")
    listed = "\n".join(f"- {folder}" for folder in folders)
    return {"decision": "block", "reason": (
        f"這幾次實機測試的結果和預期不同，還沒有分析：\n{listed}\n"
        f"現在用 Agent 交 {ANALYST} 分析，一個資料夾交一次。prompt 寫：報告資料夾的完整路徑（照上面抄）、"
        "預期結果與依據、受測 SHA 與映像 sha256、相關程式的路徑；不寫自己猜的原因。"
        "不重跑測試、不碰板子。它回報後先對照原文確認證據，再回覆使用者。"
        "agent 執行失敗、分析不了時，在回覆寫出哪個資料夾還沒分析與原因。")}


def files_opened(transcript_path):
    """agent 用工具開過的路徑。"""
    opened = []
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            try:
                content = json.loads(line)["message"]["content"]
            except (ValueError, KeyError, TypeError):
                continue
            for part in content if isinstance(content, list) else []:
                if isinstance(part, dict) and part.get("type") == "tool_use":
                    tool_input = part.get("input") or {}
                    opened.append(tool_input.get("file_path") or tool_input.get("path") or "")
    return [normalized(path) for path in opened if path]


def normalized(path):
    return os.path.normcase(os.path.normpath(str(path)))


def on_subagent_stop(hook_input, root):
    if hook_input.get("agent_type") != ANALYST:
        return None
    answer = hook_input.get("last_assistant_message") or ""
    declared = {normalized(path.strip("`*「」 ")) for path in DECLARED_FOLDER.findall(answer)}
    opened = files_opened(hook_input["agent_transcript_path"])
    for result_path in root.glob(f"*/{RESULT_FILE}"):
        folder = normalized(result_path.parent)
        if folder in declared and any(path == folder or path.startswith(folder + os.sep) for path in opened):
            (result_path.parent / ANALYSIS_FILE).write_text(answer, encoding="utf-8")
    return None


def on_session_start(root):
    runs = open_runs(root)
    if not runs:
        return None
    listed = "\n".join(f"- {folder}（{result['status']}，{result['started'][:16]}）" for folder, result in runs)
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": (
        f"實機測試的結果和預期不同、還沒有分析：\n{listed}\n"
        f"可能是別的對話正在處理。在第一則回覆告訴使用者；使用者要在這個對話處理時，交 {ANALYST} 分析。")}}


def decide(hook_input, root=REPORT_ROOT):
    event = hook_input.get("hook_event_name")
    if event == "Stop":
        return on_stop(hook_input, root)
    if event == "SubagentStop":
        return on_subagent_stop(hook_input, root)
    if event == "SessionStart":
        return on_session_start(root)
    return None


def main():
    try:
        # stdin 是 UTF-8；Windows 預設用系統編碼解讀，有中文時會解不開
        hook_input = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        root = Path(sys.argv[1]) if len(sys.argv) > 1 else REPORT_ROOT
        decision = decide(hook_input, root)
    except Exception:
        return
    if decision:
        # ensure_ascii：Windows 的 stdout 預設不是 UTF-8
        sys.stdout.write(json.dumps(decision, ensure_ascii=True))


if __name__ == "__main__":
    main()
