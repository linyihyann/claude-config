#!/usr/bin/env python3
"""記下開發過程中的錯誤、原因與解決方案；同一個錯誤出現第二次時，要求更強的解決方案。

規則見 rules/errors-once.md：同一個錯誤可以出現一次，不可以出現兩次。
--stage 是「錯誤出在哪個階段」：ci（預設）、fw-test-writer、fw-code-writer、fw-mutant-writer、
fw-reviewer，或其他自訂名稱。審查退回的必須修正，記在寫出那個錯誤的階段。
--repo 給 repo 或 worktree 的路徑：專案名稱讀 git remote，不同 worktree 算同一個專案。
--type 從 TYPES 選：同一個類別再出現就是重複，不分專案與階段。
記錄檔：D:/claude-config/logs/ci-failures.jsonl（每台電腦各自一份，不進 repo；--file 可改）。

    python log_failure.py add --repo <路徑> --mr 53 --job test:host --type long-command \
        --category skipped-step --evidence "pr-checklist 第 4 項沒有輸出" \
        --solution "把第 4 項做成 pre-push 腳本" --level script --where <腳本路徑> \
        [--quote "<寫進檔案的一句原文>"] [--not-stronger "<原因>"] \
        [--stage ci] [--scenario ...] [--fix <sha>] [--signature <key>]
    python log_failure.py add ... --evidence "..." --blocked      # hook 正常擋下，只計數
    python log_failure.py summary [--repo <路徑>] [--stage ci] [--category wrong-logic]
    python log_failure.py lessons --stage fw-test-writer --repo <路徑>   # 給 subagent 開工前看
    python log_failure.py lessons --stage fw-test-writer --type scenario-missed   # 列出這一類全部
"""
import argparse
import collections
import datetime
import fnmatch
import json
import os
import re
import subprocess
import sys

DEFAULT_FILE = r"D:\claude-config\logs\ci-failures.jsonl"

# 解決方案的強度，由弱到強。同一個錯誤再出現，代表上次的方案擋不住，這次要更強。
LEVELS = ["log", "rule", "checklist", "script", "hook"]
LEVEL_HELP = {
    "log": "只留在紀錄，靠 lessons 在開工前送到同一階段（最弱，不用填 --where）",
    "rule": "規則或文件的文字（靠 Claude 記得）",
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

OTHER_TYPE = "other"
# 錯誤的種類：同一種再出現就是重複。內容是 (說明, 已有的工具或做法)；有第二項時 lessons 只印它，
# 不再列各次的舊做法。種類是 2026-12-23 逐筆歸類 261 筆紀錄得到的，三次以上歸不進來時加一種。
HOST_TEST = "python D:/claude-config/tools/host_test.py"
TYPES = {
    "long-command": (
        "指令超過 180 秒被轉到背景、輪詢、同時跑兩個建置",
        f"主機測試用 {HOST_TEST}（自己分批、擋下同時執行）；其他指令被轉到背景時等完成通知，期間不改檔、不開別的建置"),
    "lost-output": (
        "輸出被截斷、結束碼被管線蓋掉、讀到舊的建置或報告",
        f"主機測試用 {HOST_TEST}（先建置，完整輸出存檔）；其他指令把輸出存檔再篩，不接 tail、head"),
    "ctest-filter": (
        "測試篩選條件選錯，沒跑到要跑的測試",
        f"{HOST_TEST} <測試檔名>，不自己寫 ctest -R"),
    "wrong-path": ("檔案路徑或執行目錄用猜的", ""),
    "requirement-mark": (
        "REQUIREMENT 沒以 § 開頭，或沒跑檢查",
        f"REQUIREMENT 以「§<章節>: 」開頭；{HOST_TEST} 每次都會檢查"),
    "bash-source-edit": (
        "用 Bash 寫 .c／.h，或暫時墊片被 hook 擋",
        "repo 內的 .c／.h 用 Edit／Write；暫時的墊片寫在 scratchpad，hook 會放行"),
    "edit-mismatch": ("Edit 對不上、沒先 Read、字串結尾的空白被去掉", ""),
    "check-changes-setup": (
        "check_changes.py 缺建置檔", "check_changes.py 會自己產生 compile_commands.json"),
    "misra-moved-line": ("搬動或改縮排的舊行沒有照新行的規則寫（大括號、(void)、U）", ""),
    "red-not-red": (
        "寫成紅的測試在現行程式下就通過",
        f"{HOST_TEST} --red <測試檔名>：新增的測試有一支通過就報錯"),
    "weak-assertion": ("斷言太弱，分不出新舊行為", ""),
    "scenario-missed": ("情境清單漏列，審查才發現", ""),
    "kills-wrong": ("mutant 的 kills 推錯或漏列", ""),
    "mutant-equivalent": ("mutant 等價、編不過或沒有測試打得死", ""),
    "find-mismatch": (
        "mutant 的 find 對不到、不唯一或沒有執行碼",
        "Edit／Write 改 mutant json 或 .c／.h 後 hook 自動檢查 find；用腳本改檔時自己執行 "
        "python D:/claude-config/skills/coding-rules/tools/check_mutant_find.py <repo>；"
        "改巨集值時 find 落在使用巨集的那一行"),
    "header-rule": (
        "標頭的常數、型別、註解不合規則",
        "改 .h 前先讀 coding-rules-production 的「標頭檔只放對外的函式」；commit 後跑 check_headers.py"),
    "commit-title": ("commit 標題超過 72 欄（CJK 算 2）", ""),
    "loop-in-test": ("測試函式內有迴圈或分支", ""),
    "too-much-output": ("一次讀或印出太多內容", ""),
    "temp-file-place": ("暫存檔放在 scratchpad 以外", ""),
    OTHER_TYPE: ("以上都不是；要填 --signature", ""),
}

# 舊紀錄用 worktree 資料夾名稱當專案，那些 worktree 多半已刪除，讀不到 remote，所以寫明對應。
# 新紀錄與查詢用路徑，不靠這張表。
PROJECT_PREFIX = "smart-road-active-warning-system_"
OLD_NAMES = (
    (re.compile(r"^(ctrl-|wt-sec-)"), PROJECT_PREFIX + "controller"),
    (re.compile(r"^(bl-|boot-)"), PROJECT_PREFIX + "bootloader"),
    (re.compile(r"^bs-"), PROJECT_PREFIX + "basestation"),
    (re.compile(r"^99\. ci-common$|^ci-common-wt-"), "ci-common"),
)
GIT_TIMEOUT_S = 10


def project_of(repo):
    """-> 專案名稱。repo 是路徑時讀 git remote；讀不到時照舊名稱的對應表，都沒有就用原本的名稱。"""
    if os.path.isdir(repo):
        remote = subprocess.run(["git", "-C", repo, "config", "remote.origin.url"], capture_output=True,
                                text=True, encoding="utf-8", timeout=GIT_TIMEOUT_S, check=False).stdout.strip()
        if remote:
            return re.split(r"[/:]", remote)[-1].removesuffix(".git")

    name = os.path.basename(repo.rstrip("/\\"))
    for pattern, project in OLD_NAMES:
        if pattern.search(name):
            return project
    return name


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def is_same_error(entry, args):
    if entry.get("blocked") or entry.get("type", OTHER_TYPE) != args.type:
        return False
    return args.type != OTHER_TYPE or entry.get("signature") == args.signature


def where_problem(args):
    """-> 方案沒有真的寫進檔案時的說明，沒問題回 None。"""
    if args.level == "log":
        return None
    if not args.where:
        return f"{args.level} 層的方案要用 --where 寫出放在哪個檔案；只想留在紀錄時用 --level log"
    if not os.path.isfile(args.where):
        return f"--where 的檔案不存在：{args.where}"
    if args.level in ("script", "hook"):
        return None
    if not args.quote:
        return f"{args.level} 層的方案要用 --quote 附上寫進檔案的一句原文"
    with open(args.where, encoding="utf-8") as handle:
        if args.quote not in handle.read():
            return f"{args.where} 裡找不到 --quote 的文字：{args.quote}"
    return None


def repeat_problem(previous, args):
    """-> 重複而方案沒有更強時的說明，可以記錄時回 None。"""
    last = previous[-1]
    last_level = last.get("level", "rule")
    print(
        f"重複的錯誤（第 {len(previous) + 1} 次）：{args.type}，{TYPES[args.type][0]}\n"
        f"  上次 {last['date'][:10]} {project_of(last['repo'])} 的解決方案（{last_level}）："
        f"{last.get('solution') or '（沒有記）'}\n"
        f"  它沒有擋住這個錯誤。先分析為什麼沒擋住，再選更強的方案。",
        file=sys.stderr,
    )
    is_stronger = last_level == LEVELS[-1] or LEVELS.index(args.level) > LEVELS.index(last_level)
    if is_stronger or args.not_stronger:
        return None
    return (f"這次的方案強度（{args.level}）沒有高於上次（{last_level}）。強度由弱到強：{' < '.join(LEVELS)}。"
            "要靠判斷、機器檢查不了時，用 --not-stronger 寫出原因")


def input_problem(args):
    if args.type == OTHER_TYPE and not args.signature:
        return "--type other 要填 --signature"
    if args.blocked:
        return None
    if not args.solution or not args.level:
        return "要填 --solution 與 --level（hook 正常擋下的用 --blocked）"
    return where_problem(args)


def add(args):
    previous = [] if args.blocked else [e for e in load(args.file) if is_same_error(e, args)]
    problem = input_problem(args)
    if problem is None and previous:
        problem = repeat_problem(previous, args)
    if problem is not None:
        print(f"拒絕記錄：{problem}", file=sys.stderr)
        return 2

    entry = {
        "date": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "repo": project_of(args.repo),
        "mr": args.mr,
        "stage": args.stage,
        "job": args.job,
        "type": args.type,
        "signature": args.signature or f"{args.stage}:{args.job}:{args.category}",
        "category": args.category,
        "group": CATEGORIES[args.category][0],
        "evidence": args.evidence,
        "solution": args.solution,
        "level": "hook" if args.blocked else args.level,
        "where": args.where,
        "not_stronger": args.not_stronger,
        "scenario": args.scenario,
        "fix": args.fix,
        "blocked": args.blocked,
        "repeat": bool(previous),
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.file)), exist_ok=True)
    with open(args.file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"已記錄：{entry['repo']} !{args.mr} {args.job} → {args.type}，{entry['group']}／{args.category}，"
          + ("hook 正常擋下" if args.blocked else f"方案強度 {args.level}"))
    return 0


def summary(args):
    project = project_of(args.repo) if args.repo else ""
    selected = [
        e for e in load(args.file)
        if (not project or project_of(e["repo"]) == project)
        and (not args.category or e["category"] == args.category)
        and (not args.stage or e.get("stage", "ci") == args.stage)
    ]
    entries = [e for e in selected if not e.get("blocked")]
    if not selected:
        print("沒有記錄")
        return 0

    groups = collections.Counter(e.get("group", "?") for e in entries)
    types = collections.Counter(e.get("type", OTHER_TYPE) for e in entries)
    repeats = sum(n - 1 for kind, n in types.items() if kind != OTHER_TYPE)
    print(f"共 {len(entries)} 筆（{args.file}）；" + "、".join(f"{g} {n}" for g, n in groups.most_common()))
    print(f"hook 正常擋下：{len(selected) - len(entries)} 筆（不算錯誤的重複）")
    print(f"重複出現的錯誤：{repeats} 筆（每一類扣掉第一次；應為 0）\n")
    for kind, n in types.most_common():
        last = max(e["date"] for e in entries if e.get("type", OTHER_TYPE) == kind)
        print(f"{n:>3}  {kind}：{TYPES.get(kind, (kind, ''))[0]}（最近 {last[:10]}）")
    print()
    for category, n in collections.Counter(e["category"] for e in entries).most_common():
        group, desc, direction = CATEGORIES.get(category, ("?", category, ""))
        print(f"{n:>3}  [{group}] {category}：{desc}\n     方向：{direction}")
    print("\n最近 5 筆：")
    for e in entries[-5:]:
        print(f"  {e['date'][:10]} {project_of(e['repo'])} !{e['mr']} {e['job']} → {e.get('type', OTHER_TYPE)}"
              f"{'（重複）' if e.get('repeat') else ''}：{e['evidence']}")
        print(f"      方案（{e.get('level', '?')}）：{e.get('solution', '')}")
    return 0


MAX_LESSONS = 10


def lesson_text(entry):
    parts = [f"情境：{entry['scenario']}" if entry.get("scenario") else "", entry.get("solution") or ""]
    return " → ".join(part for part in parts if part)


def lesson_lines(entries):
    """-> 每一類一行，重複最多的在前；歸不進類別的各自一行，新的在前。"""
    by_type = collections.defaultdict(list)
    for entry in entries:
        by_type[entry.get("type", OTHER_TYPE)].append(entry)
    others = by_type.pop(OTHER_TYPE, [])
    lines = []
    for kind, same in sorted(by_type.items(), key=lambda item: len(item[1]), reverse=True):
        description, tool = TYPES.get(kind, (kind, ""))
        lines.append(f"- [{kind} ×{len(same)}] {description}：{tool or lesson_text(same[-1])}")
    return lines + [f"- [{e['category']}] {lesson_text(e)}" for e in reversed(others)]


def folders_of(files):
    return "、".join(sorted({os.path.dirname(name) for name in files})) or "（沒有）"


def repo_folder_lines(repo):
    """-> 這個 repo 實際的資料夾，依 .coding-rules.json 的宣告分類；沒有設定檔時是空的。

    subagent 常把 tools/test 猜成在韌體專案的資料夾底下，所以直接印出來。"""
    config_path = os.path.join(repo, ".coding-rules.json")
    if not os.path.isfile(config_path):
        return []
    with open(config_path, encoding="utf-8") as handle:
        config = json.load(handle)
    listed = subprocess.run(["git", "-C", repo, "-c", "core.quotepath=off", "ls-files"], capture_output=True,
                            text=True, encoding="utf-8", timeout=GIT_TIMEOUT_S, check=False).stdout.splitlines()

    def matches(name, key):
        return any(fnmatch.fnmatchcase(name, pattern) for pattern in config.get(key, []))

    tests = [name for name in listed if matches(name, "test_dirs")]
    projects = tuple(project["project_dir"] + "/" for project in config.get("cppcheck_projects", []))
    sources = [name for name in listed if name.startswith(projects) and name.endswith((".c", ".h"))
               and name not in tests and not matches(name, "exclude")]
    return [
        "這個 repo 的路徑（從 repo 根目錄起，不用猜）：",
        "- 測試：" + folders_of(n for n in tests if re.search(r"/test_[^/]*\.c$", n)),
        "- mutant：" + folders_of(n for n in tests if re.search(r"/mutants/[^/]*\.json$", n)),
        "- 正式程式：" + folders_of(sources),
        "- 文件：" + ("docs" if any(name.startswith("docs/") for name in listed) else "（沒有）"),
    ]


def lessons(args):
    """只列還要靠人記得的教訓。script、hook 層級的方案已經由機器擋住，不用再提醒。"""
    entries = [e for e in load(args.file)
               if e.get("stage", "ci") == args.stage and e.get("level") in ("log", "rule", "checklist")]
    if args.type:
        same = [e for e in entries if e.get("type", OTHER_TYPE) == args.type]
        print("\n".join(dict.fromkeys(f"- {lesson_text(e)}" for e in reversed(same))) or "沒有記錄")
        return 0

    project = project_of(args.repo) if args.repo else ""
    own = [e for e in entries if not project or project_of(e["repo"]) == project]
    lines = lesson_lines(own)[:MAX_LESSONS]
    if len(lines) < MAX_LESSONS and len(own) < len(entries):
        seen = {e.get("type", OTHER_TYPE) for e in own} - {OTHER_TYPE}
        borrowed = [e for e in entries if e not in own and e.get("type", OTHER_TYPE) not in seen]
        sources = "、".join(sorted({project_of(e["repo"]) for e in borrowed}))
        extra = lesson_lines(borrowed)[:MAX_LESSONS - len(lines)]
        if extra:
            lines += [f"其他專案的同階段教訓（{sources}）："] + extra
    print("\n".join((lines or ["沒有記錄"]) + (repo_folder_lines(args.repo) if args.repo else [])))
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=DEFAULT_FILE)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--repo", required=True, help="repo 或 worktree 的路徑")
    a.add_argument("--type", required=True, choices=list(TYPES),
                   help="；".join(f"{k}={v[0]}" for k, v in TYPES.items()))
    a.add_argument("--stage", default="ci", help="錯誤出在哪個階段，預設 ci")
    a.add_argument("--mr", type=int, required=True)
    a.add_argument("--job", required=True)
    a.add_argument("--category", required=True, choices=sorted(CATEGORIES))
    a.add_argument("--evidence", required=True, help="判斷依據：看到了什麼")
    a.add_argument("--solution", default="", help="怎麼做才不會再發生")
    a.add_argument("--level", default="", choices=LEVELS,
                   help="；".join(f"{k}={v}" for k, v in LEVEL_HELP.items()))
    a.add_argument("--signature", default="", help="--type other 時必填：同一個錯誤的識別")
    a.add_argument("--where", default="", help="方案寫在哪個檔案；rule 以上必填")
    a.add_argument("--quote", default="", help="寫進檔案的一句原文；rule、checklist 必填")
    a.add_argument("--not-stronger", default="", help="重複而方案沒有更強時，寫出原因")
    a.add_argument("--blocked", action="store_true", help="hook 正常擋下，沒有進到檔案：只計數")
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
    ls.add_argument("--repo", default="", help="repo 或 worktree 的路徑")
    ls.add_argument("--type", default="", choices=["", *TYPES], help="只列這一類，全部列出")
    ls.set_defaults(func=lessons)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
