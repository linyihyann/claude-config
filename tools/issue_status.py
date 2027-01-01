"""列出 repo 每一張開著的 issue 能不能開工、缺什麼。只讀 GitLab。

依據：2026-12-27 basestation 的 /issue-implement 只看 `ready`，取到 0 張就回報沒有可做的；
#23 的前置已關閉、#8 沒有分支 label，都沒有人發現。

用法（在 repo 裡執行；ci-common 用 --project 130）：
    python issue_status.py [--branch <目標分支>] [--priority P1～P4] [--project <id 或編碼過的路徑>]

- `--branch`：只列這條分支與沒有分支 label 的，其他分支印張數
- `--priority`：只列有這個 label 的；沒有任何 P label 的另外列出編號，讓人知道要先整理
- 分類：可開工、前置未完成、要整理（缺 label，或前置要人讀內文判斷）、進行中
- 前置讀 `## Blocked by` 與 `## 前置` 段落；關閉或有 `integrated` 算完成，查不到不算完成
- 內文裡其他地方寫的條件看不出來，標「要讀內文」
- GitLab 讀不到、分支不存在：不印表，結束碼 2
- `--check-triaged`：`/issue-triage` 收尾用，列出還沒分到下一步的 issue，有的話結束碼 1。
  `integrated`、`## Parent` 指向的 spec 與它的 ticket 不查；沒有開著 ticket 的 spec 用 `--skip` 排除，
  指名整理時用 `--only`
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import namedtuple
from urllib.parse import quote

GLAB_FALLBACK = r"C:\Users\02172\AppData\Local\Programs\glab\glab.exe"
PAGE_SIZE = 100  # GitLab API 的 per_page 上限
UNDER_WAY_LABELS = ("integrated", "bench", "external")
NEXT_STEP_LABELS = ("ready", "bench", "external")
CATEGORIES = ("可開工", "前置未完成", "要整理", "進行中")
PRIORITIES = ("P1", "P2", "P3", "P4")

BLOCKER_HEADING = r"Blocked by|前置條件|前置"
ORDER_HEADING = r"先後順序"
REFERENCE = re.compile(r"([\w.-]+(?:/[\w.-]+)+)?#(\d+)")
NO_BLOCKER = re.compile(r"(none|無|沒有)\b", re.IGNORECASE)

Row = namedtuple("Row", "iid title category branches notes priorities")


def real_fetch(path):
    done = subprocess.run([shutil.which("glab") or GLAB_FALLBACK, "api", path],
                          capture_output=True, timeout=60)
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).decode("utf-8", errors="replace").strip()
        raise RuntimeError(detail[:300])
    return json.loads(done.stdout.decode("utf-8"))


def fetch_all(fetch, path):
    """自己帶頁碼：glab 的 --paginate 從第 2 頁起連到 rdgitlab.com，這台電腦解析不到。"""
    found = []
    page = 1
    while True:
        joiner = "&" if "?" in path else "?"
        batch = fetch(f"{path}{joiner}per_page={PAGE_SIZE}&page={page}")
        found += batch
        if len(batch) < PAGE_SIZE:
            return found
        page += 1


def section(description, heading):
    """標題底下到下一個標題之前的文字；沒有這個標題時是 None。"""
    match = re.search(rf"^#+[ \t]+(?:{heading})[^\n]*\n?(.*?)(?=^#+[ \t]|\Z)", description,
                      re.MULTILINE | re.DOTALL)
    return match.group(1) if match else None


def references(text):
    return [(match.group(1), int(match.group(2))) for match in REFERENCE.finditer(text)]


def has_words_only_line(text):
    for line in text.splitlines():
        words = re.sub(r"^\s*(?:[-*]\s*)?(?:\[.\]\s*)?", "", line).strip()
        if words and not REFERENCE.search(words) and not NO_BLOCKER.match(words):
            return True
    return False


def project_states(fetch, project, path, numbers):
    """同一個專案的前置一次查完；沒有回傳的、專案讀不到的都是查不到。"""
    target = quote(path, safe="") if path else project
    query = "&".join(f"iids[]={iid}" for iid in sorted(numbers))
    states = {(path, iid): "查不到" for iid in numbers}
    try:
        for found in fetch_all(fetch, f"projects/{target}/issues?{query}"):
            is_done = found["state"] == "closed" or "integrated" in found["labels"]
            states[(path, found["iid"])] = "完成" if is_done else "開著"
    except Exception:  # noqa: BLE001
        return {(path, iid): "查不到" for iid in numbers}
    return states


def blocker_notes(text, states):
    """前置段落的說明，與這些前置擋不擋開工（"開著"、"要讀內文"、None）。"""
    named = [(f"{path or ''}#{iid}", states[(path, iid)]) for path, iid in references(text)]
    notes = [f"前置 {name} {state}" for name, state in named if state != "完成"]
    if named and not notes:
        notes.append("前置都已完成")

    has_words = has_words_only_line(text)
    if has_words:
        notes.append("前置是文字，要讀內文")

    if any(state == "開著" for _, state in named):
        return notes, "開著"
    if has_words or any(state == "查不到" for _, state in named):
        return notes, "要讀內文"
    return notes, None


def description_of(issue):
    return (issue["description"] or "").replace("\r\n", "\n")


def branches_of(labels, branch_names):
    return [name for name in branch_names
            if name in labels or name.replace("_", " ") in labels]


def classify(issue, branch_names, states):
    labels = issue["labels"]
    description = description_of(issue)
    branches = branches_of(labels, branch_names)
    notes = []
    if not branches:
        notes.append("缺分支 label")
    elif len(branches) > 1:
        notes.append(f"分支 label 有 {len(branches)} 個")

    if "ready" not in labels:
        notes.append("缺 ready")
    is_labelled = not notes

    blockers = section(description, BLOCKER_HEADING)
    blocked = None
    if blockers is not None:
        more, blocked = blocker_notes(blockers, states)
        notes += more
    elif "ready" not in labels:
        notes.append("沒寫前置，要讀內文")

    if section(description, ORDER_HEADING) is not None:
        notes.append("有先後順序，要讀內文")
    parents = references(section(description, "Parent") or "")
    notes += [f"屬於 {path or ''}#{iid}" for path, iid in parents]

    if any(label in labels for label in UNDER_WAY_LABELS):
        category = "進行中"
    elif blocked == "開著":
        category = "前置未完成"
    elif is_labelled and blocked is None:
        category = "可開工"
    else:
        category = "要整理"
    priorities = [name for name in PRIORITIES if name in labels]
    return Row(issue["iid"], issue["title"], category, branches, notes, priorities)


def read_branch_names(project, fetch):
    return [branch["name"] for branch in fetch_all(fetch, f"projects/{project}/repository/branches")]


def parent_numbers(issue):
    """`## Parent` 指到的同一個專案的編號。"""
    return {iid for path, iid in references(section(description_of(issue), "Parent") or "") if not path}


def find_untriaged(issues, branch_names, only=None, skip=()):
    """{iid: 缺什麼}；每張要剛好一個下一步 label、一個分支 label、一個 P label。"""
    specs = set().union(*(parent_numbers(issue) for issue in issues))
    found = {}
    for issue in sorted(issues, key=lambda each: each["iid"]):
        iid, labels = issue["iid"], issue["labels"]
        is_out_of_scope = (only and iid not in only) or iid in skip
        is_ticket = bool(references(section(description_of(issue), "Parent") or ""))
        if is_out_of_scope or is_ticket or iid in specs or "integrated" in labels:
            continue

        counts = (("下一步 label", len([name for name in NEXT_STEP_LABELS if name in labels])),
                  ("分支 label", len(branches_of(labels, branch_names))),
                  ("P label", len([name for name in PRIORITIES if name in labels])))
        problems = [f"缺{' ' if name[0].isascii() else ''}{name}" if count == 0 else f"{name} 有 {count} 個"
                    for name, count in counts if count != 1]
        if problems:
            found[iid] = problems
    return found


def check_triaged(project, fetch, branch_names, only, skip):
    issues = fetch_all(fetch, f"projects/{project}/issues?state=opened")
    found = find_untriaged(issues, branch_names, only, skip)
    for iid, problems in found.items():
        print(f"#{iid} {'；'.join(problems)}")

    print(f"漏標 {len(found)} 張" if found else "沒有漏標")
    return 1 if found else 0


def numbers(text):
    return {int(part.lstrip("#")) for part in text.split(",")}


def collect(project, fetch, branch_names=None):
    if branch_names is None:
        branch_names = read_branch_names(project, fetch)
    issues = fetch_all(fetch, f"projects/{project}/issues?state=opened")
    wanted = {}
    for issue in issues:
        text = (issue["description"] or "").replace("\r\n", "\n")
        for path, iid in references(section(text, BLOCKER_HEADING) or ""):
            wanted.setdefault(path, set()).add(iid)

    states = {}
    for path, numbers in wanted.items():
        states.update(project_states(fetch, project, path, numbers))
    return sorted(classify(issue, branch_names, states) for issue in issues)


def report(rows, branch, priority=None):
    in_branch = [row for row in rows if not branch or not row.branches or branch in row.branches]
    shown = [row for row in in_branch if not priority or priority in row.priorities]
    lines = []
    for category in CATEGORIES:
        group = [row for row in shown if row.category == category]
        lines.append(f"== {category}（{len(group)} 張）")
        for row in group:
            where = "、".join(row.branches) or "（無分支）"
            lines.append(f"#{row.iid} [{where}] {row.title}")
            if row.notes:
                lines.append(f"    {'；'.join(row.notes)}")

    left_out = []
    if branch or not priority:
        left_out.append(f"其他分支 {len(rows) - len(in_branch)} 張")

    if priority:
        unprioritised = [row for row in in_branch if not row.priorities]
        left_out.append(f"其他優先 {len(in_branch) - len(shown) - len(unprioritised)} 張")
        if unprioritised:
            numbers = "、".join(f"#{row.iid}" for row in unprioritised)
            lines.append(f"沒有 P label {len(unprioritised)} 張：{numbers}")

    lines.append(f"開著 {len(rows)} 張；{'、'.join(left_out)}沒有列出")
    return "\n".join(lines)


def main(argv=None, fetch=real_fetch):
    parser = argparse.ArgumentParser(description="列出開著的 issue 能不能開工、缺什麼")
    parser.add_argument("--project", default=":id")
    parser.add_argument("--branch")
    parser.add_argument("--priority", choices=PRIORITIES)
    parser.add_argument("--check-triaged", action="store_true")
    parser.add_argument("--only", type=numbers)
    parser.add_argument("--skip", type=numbers, default=set())
    args = parser.parse_args(argv)
    try:
        branch_names = read_branch_names(args.project, fetch)
        if args.branch and args.branch not in branch_names:
            print(f"issue_status：遠端沒有分支 {args.branch}", file=sys.stderr)
            return 2
        if args.check_triaged:
            return check_triaged(args.project, fetch, branch_names, args.only, args.skip)
        rows = collect(args.project, fetch, branch_names)
    except Exception as error:  # noqa: BLE001
        print(f"issue_status：GitLab 讀不到：{error}", file=sys.stderr)
        return 2
    print(report(rows, args.branch, args.priority))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
