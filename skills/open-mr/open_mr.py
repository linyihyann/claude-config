#!/usr/bin/env python3
"""開 MR 前的檢查，並在全部通過後 push、開 MR。

用法（在 repo 裡執行；ci-common 加 --project 130）：
    python open_mr.py check  --target <目標分支> --body <MR 描述檔>
    python open_mr.py create --target <目標分支> --body <MR 描述檔> --title <標題> [--project :id]

check 只檢查、不改任何東西；create 先做同樣的檢查，沒有 FAIL 才 push 並開 MR。
結束碼：0 通過（可能有 WARN）；1 有 FAIL；2 push 或開 MR 失敗。
檢查的依據是 rules/auto-commit-push-mr.md 的「PR 的時機」、skills/pr 的「韌體專案的補充」、
skills/fw-review/after-review.md 與 mr-template.md。腳本只確認「紀錄有寫、審查之後沒改過程式」，
不判斷紀錄的內容對不對（測試有沒有真的通過，仍看 subagent 回報的實際輸出）。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

GLAB_FALLBACK = r"C:\Users\02172\AppData\Local\Programs\glab\glab.exe"
PROTECTED_BRANCHES = {"main", "master", "AB_Bank", "LoRa_Collision",
                      "LoRa_Security", "Auto_Update"}
CHECKLIST_PATH = os.path.join("docs", "agents", "pr-checklist.md")
# 四個韌體 repo 的清單不進版控（2026-11-10 使用者決定本機工具設定檔不放進 repo），放在 claude-config 的
# repos/<repo>/<目標分支>/pr-checklist.md：新的 worktree 才讀得到。環境變數只給測試改位置用
CHECKLIST_HOME_ENV = "OPEN_MR_CHECKLIST_HOME"
CHECKLIST_HOME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "repos")
REPO_TEMPLATE_PATH = os.path.join(".gitlab", "merge_request_templates", "fw-review.md")
BUILTIN_TEMPLATE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "fw-review", "mr-template.md")

FIRMWARE_FILE = re.compile(r"\.(c|h)$")
# pr-checklist.md「什麼時候跑」欄依改到的路徑判斷的寫法
PATH_CONDITION = "改路徑"
BACKTICKED = re.compile(r"`([^`]+)`")
# 欄位裡的 \| 是指令本身的管線，不是欄位分隔
CELL_BORDER = re.compile(r"(?<!\\)\|")
# 使用者 2026-11-10 要求：commit 訊息、MR 描述不寫 Claude、AI 這類字眼。大小寫要一致，
# 前後不是英數字才算（「用AI做」「claude-config」「CLAUDE.md」都不誤判）
FORBIDDEN_WORDS = re.compile(r"(?<![A-Za-z0-9_])(Claude|Anthropic|AI)(?![A-Za-z0-9_])")
CLOSES = re.compile(r"\bCloses\s+(?:[\w.-]+/)*[\w.-]*#\d+")
BARE_CLOSES = re.compile(r"\bCloses\s+#\d+")
# ci-common（project 130）沒有 issue，issue 開在 ci/firmware-workflow：寫 `Closes #N` 連不到那邊，
# GitLab 不會關（ci-common !91，2026-12-05，#31～#33 合併後仍是 opened）
NO_ISSUE_PROJECTS = ("130",)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
PLACEHOLDER = re.compile(r"<[^<>\n]+>")
STAMP = re.compile(r"前置檢查執行於[：:]\s*`?([0-9a-fA-F]{7,40})`?")
REVIEW_SHA = re.compile(r"審查到的 commit[：:]\s*`?([0-9a-fA-F]+)`?")
# C 的字串與字元常數要整個留著，裡面的 // 與空白不是註解
C_TOKEN = re.compile(
    r'''(?P<literal>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')'''
    r"|(?P<gap>(?://[^\n]*|/\*.*?\*/|[ \t\r\f\v])+)", re.S)
LINE_SPLICE = re.compile(r"\\\r?\n")
# 這種註解會關掉靜態檢查，改了等於改檢查結果
SUPPRESSION = "cppcheck-suppress"
FW_BLOCK = re.compile(r"<!-- fw-review:start -->(.*?)<!-- fw-review:end -->", re.S)

PASS, WARN, FAIL, INFO = "PASS", "WARN", "FAIL", "INFO"


class GitError(RuntimeError):
    pass


def git(repo, *args, check=True):
    done = subprocess.run(
        ["git", "-C", repo, *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if check and done.returncode != 0:
        raise GitError((done.stderr or done.stdout).strip())
    return done


def glab_path():
    return shutil.which("glab") or GLAB_FALLBACK


# ---------- 解析 MR 描述 ----------

def section(text, heading, level=2):
    """取 `## heading`（或 level 3 的 `###`）到下一個同級標題之間的文字；找不到回傳 None。"""
    mark = "#" * level
    m = re.search(rf"^{mark} {re.escape(heading)}[^\n]*\n", text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(rf"^{mark} ", rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def table_rows(text):
    """回傳表格的資料列（略過表頭與分隔線），每列是去掉空白的欄位清單。"""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("|")]
    lines = [ln for ln in lines if not re.fullmatch(r"\|[\s\-:|]+\|", ln)]
    return [[c.strip().replace("\\|", "|") for c in CELL_BORDER.split(ln.strip("|"))] for ln in lines[1:]]


def template_placeholders(*template_texts):
    found = set()
    for text in template_texts:
        found.update(PLACEHOLDER.findall(HTML_COMMENT.sub("", text)))
    return found


def checklist_items(text):
    """pr-checklist.md 的表格：回傳 [(指令, 什麼時候跑)]。"""
    items = []
    for cells in table_rows(text):
        if len(cells) < 3:
            continue
        m = re.search(r"`([^`]+)`", cells[1])
        if m:
            items.append((m.group(1), cells[2]))
    return items


def path_matches(path, listed):
    """listed 是 `*`（任何檔案）、`*.副檔名`、以 / 結尾的資料夾（含底下所有檔案），或一個檔案。"""
    if listed.startswith("*"):
        return path.endswith(listed[1:])
    return path.startswith(listed) if listed.endswith("/") else path == listed


def applies(when, firmware_changed, changed_paths=()):
    """回傳 True（要跑）、False（不用跑）、None（腳本判斷不了，要人確認）。

    條件寫「改路徑 `資料夾/`、`檔案`、`*.c`」時，看分支有沒有改到列出的路徑；只改 .md 不算。"""
    if when.startswith(PATH_CONDITION):
        listed = BACKTICKED.findall(when)
        if not listed:
            return None
        return any(path_matches(path, entry)
                   for path in changed_paths if not path.endswith(".md") for entry in listed)
    if when.startswith("每個"):
        return True
    if re.search(r"改\s*`?\.c`?[／/]`?\.h", when) and "測試" not in when:
        return firmware_changed
    return None


# ---------- 各項檢查 ----------

def check_branch(repo, target, results):
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch == "HEAD" or branch in PROTECTED_BRANCHES or branch == target:
        results.append((FAIL, "分支", f"目前在 `{branch}`：先開 feature 分支再 commit、push、開 MR"))
    else:
        results.append((PASS, "分支", f"`{branch}` → `{target}`"))
    return branch


def target_ref(repo, target):
    remotes = git(repo, "remote").stdout.split()
    if "origin" in remotes:
        fetched = git(repo, "fetch", "-q", "origin", target, check=False)
        if fetched.returncode == 0:
            return f"origin/{target}", None
        note = f"git fetch origin {target} 失敗，用本機已有的 origin/{target} 比對"
    else:
        note = None
    for ref in (f"origin/{target}", target):
        if git(repo, "rev-parse", "--verify", "-q", ref, check=False).returncode == 0:
            return ref, note
    raise GitError(f"找不到目標分支 {target}")


def check_commits(repo, ref, results):
    count = int(git(repo, "rev-list", "--count", f"{ref}..HEAD").stdout.strip())
    if count == 0:
        results.append((FAIL, "commit", f"`{ref}..HEAD` 沒有 commit：沒有東西可以開 MR"))
        return
    results.append((PASS, "commit", f"{count} 個 commit"))
    messages = git(repo, "log", "--format=%H%x00%B%x1e", f"{ref}..HEAD").stdout
    bad = []
    for entry in messages.split("\x1e"):
        if "\x00" not in entry:
            continue
        sha, body = entry.strip().split("\x00", 1)
        if FORBIDDEN_WORDS.search(body):
            bad.append(sha[:8])
    if bad:
        results.append((FAIL, "commit 訊息用語", f"{', '.join(bad)} 含 Claude／AI 字眼：commit 訊息只寫改了什麼、為什麼"))
    else:
        results.append((PASS, "commit 訊息用語", "沒有 Claude／AI 字眼"))


def check_worktree(repo, results):
    lines = [ln for ln in git(repo, "status", "--porcelain").stdout.splitlines() if ln.strip()]
    tracked = [ln[3:] for ln in lines if not ln.startswith("??")]
    untracked = [ln[3:] for ln in lines if ln.startswith("??")]
    if tracked:
        results.append((WARN, "工作樹", f"{len(tracked)} 個追蹤中的檔案有未 commit 的改動：{', '.join(tracked[:5])}。"
                        "屬於這次工作的先 commit；不是的不放進 commit，在回覆說明還留著哪些檔案"))
    if untracked:
        results.append((INFO, "工作樹", f"未追蹤的檔案：{', '.join(untracked[:5])}。不是這次工作的，在回覆說明"))
    if not tracked and not untracked:
        results.append((PASS, "工作樹", "沒有未 commit 的改動"))


def check_body_shape(body, results):
    missing = [h for h in ("改動說明", "Evidence", "Merge Danger") if section(body, h) is None]
    if missing:
        results.append((FAIL, "描述結構", f"缺少 `## {'`、`## '.join(missing)}`"))
    else:
        results.append((PASS, "描述結構", "改動說明、Evidence、Merge Danger 都有"))


def check_placeholders(body, templates, results):
    stripped = HTML_COMMENT.sub("", body)
    left = sorted(p for p in template_placeholders(*templates) if p in stripped)
    if left:
        results.append((FAIL, "範本佔位", f"還有沒填的範本欄位：{'、'.join(left[:6])}"))
    else:
        results.append((PASS, "範本佔位", "沒有留著範本的佔位文字"))


def check_forbidden(body, results):
    hits = sorted(set(FORBIDDEN_WORDS.findall(body)))
    if hits:
        results.append((FAIL, "描述用語", f"MR 描述含 {'、'.join(hits)}：只寫改了什麼、為什麼"))
    else:
        results.append((PASS, "描述用語", "沒有 Claude／AI 字眼"))


def check_closes(body, firmware_changed, results, project=":id"):
    if project in NO_ISSUE_PROJECTS and BARE_CLOSES.search(body):
        results.append((FAIL, "Closes", "這個專案沒有 issue：`Closes #N` 連不到 issue 所在的專案，合併後不會關閉；改寫 `Closes ci/firmware-workflow#N`"))
    elif CLOSES.search(body):
        results.append((PASS, "Closes", "有 `Closes #N`"))
    elif firmware_changed:
        results.append((WARN, "Closes", "改到 .c／.h 但描述沒有 `Closes #N`：確認要完成的 issue，並查記憶有沒有要寫進這個 repo 下一個 MR 的事項"))
    else:
        results.append((INFO, "Closes", "描述沒有 `Closes #N`：這個 MR 沒有要關的 issue 時可以不寫，並查記憶有沒有要寫進來的事項"))


def checklist_in_claude_config(repo, target):
    """claude-config 裡這個 repo、這個目標分支的清單路徑（不管檔案在不在）。

    repo 名稱取主 repo 的資料夾名：worktree 的資料夾名每次不同，用 git 的共用目錄找回主 repo。"""
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    name = os.path.basename(os.path.dirname(os.path.normpath(common)))
    home = os.environ.get(CHECKLIST_HOME_ENV) or CHECKLIST_HOME
    return os.path.join(home, name, target, "pr-checklist.md")


def find_checklist(repo, target):
    """repo 內的 docs/agents/pr-checklist.md 優先（ci-common 等進版控的 repo）；沒有再讀 claude-config 的。"""
    in_repo = os.path.join(repo, CHECKLIST_PATH)
    if os.path.isfile(in_repo):
        return in_repo
    return checklist_in_claude_config(repo, target)


def check_checklist(repo, target, body, firmware_changed, changed_paths, results):
    path = find_checklist(repo, target)
    if not os.path.isfile(path):
        results.append((INFO, "前置檢查", f"找不到清單（repo 的 {CHECKLIST_PATH}，也沒有 {os.path.normpath(path)}）："
                        "讀 .gitlab-ci.yml，列出 check／verify／lint 階段本機跑得了的 job 先跑，並在回覆建議補清單"))
        return
    with open(path, encoding="utf-8") as f:
        items = checklist_items(f.read())
    if not items:
        results.append((FAIL, "前置檢查", f"清單 {os.path.normpath(path)} 讀到 0 項：腳本只讀表格"
                        "「| 檢查 | 指令（用反引號包住） | 什麼時候跑 |」，改成這個格式"))
        return
    evidence = section(body, "Evidence") or ""
    positions = {}
    for cmd, _ in items:
        # 後面緊接字母、數字或 - 的是另一個指令（host-test 與 host-test-coverage）
        found = re.search(re.escape(cmd) + r"(?![A-Za-z0-9_-])", evidence)
        if found:
            positions[cmd] = found.start()
    ran_any = False
    for cmd, when in items:
        need = applies(when, firmware_changed, changed_paths)
        if cmd not in positions:
            if need:
                results.append((FAIL, "前置檢查", f"`{cmd}`（{when}）在 Evidence 沒有輸出：跑完貼摘要行；跑不了的寫「未跑」與原因"))
            elif need is None:
                results.append((INFO, "前置檢查", f"`{cmd}`（{when}）：腳本判斷不了是否適用，適用就要跑並貼輸出"))
            continue
        start = positions[cmd] + len(cmd)
        later = [p for p in positions.values() if p > positions[cmd]]
        block = evidence[start:min(later) if later else len(evidence)]
        content = re.sub(r"[\s`|:：\-—*>]+", "", block)
        if "未跑" in block:
            results.append((WARN, "前置檢查", f"`{cmd}` 寫「未跑」：確認原因寫了，而且本機真的跑不了"))
        elif len(content) < 4:
            results.append((FAIL, "前置檢查", f"`{cmd}` 只寫了指令，沒有輸出的摘要行"))
        else:
            ran_any = True
            results.append((PASS, "前置檢查", f"`{cmd}` 有輸出"))
    return ran_any


def check_stamp(repo, body, results):
    evidence = section(body, "Evidence") or ""
    m = STAMP.search(evidence)
    if not m:
        results.append((FAIL, "前置檢查的版本", "Evidence 缺「前置檢查執行於：`<短 SHA>`」：輸出之後又改了程式沒重跑，是 CI 失敗最常見的忘了執行"))
        return
    sha = m.group(1)
    full = git(repo, "rev-parse", "--verify", "-q", f"{sha}^{{commit}}", check=False)
    if full.returncode != 0:
        results.append((FAIL, "前置檢查的版本", f"`{sha}` 不是這個 repo 的 commit"))
        return
    if git(repo, "merge-base", "--is-ancestor", sha, "HEAD", check=False).returncode != 0:
        results.append((FAIL, "前置檢查的版本", f"`{sha}` 不是 HEAD 的祖先"))
        return
    changed = [f for f in git(repo, "diff", "--name-only", sha, "HEAD").stdout.splitlines()
               if f and not f.endswith(".md")]
    if changed:
        results.append((FAIL, "前置檢查的版本", f"`{sha}` 之後又改了 {len(changed)} 個非文件檔（{', '.join(changed[:4])}）：重跑前置檢查，更新輸出與這個 SHA"))
    else:
        results.append((PASS, "前置檢查的版本", f"`{sha}` 之後只有文件改動"))


def strip_comments(text):
    """回傳（去掉註解與空白行的程式，關掉靜態檢查的註解清單）。順序照 C11 5.1.1.2：先接續行，再把註解換成一個空白。"""
    suppressions = []

    def replace(match):
        if match.group("literal"):
            return match.group("literal")
        if SUPPRESSION in match.group("gap"):
            suppressions.append(match.group("gap").strip())
        return " "

    code = C_TOKEN.sub(replace, LINE_SPLICE.sub("", text))
    lines = [re.sub(r"^ +| +$", "", line) for line in code.split("\n")]
    return [line for line in lines if line], suppressions


def file_at(repo, sha, path):
    # latin-1 讓每個 byte 都對到不同的字元：Big5 的檔案用 utf-8 讀，不同的字會變成同一個替代字元
    done = subprocess.run(["git", "-C", repo, "show", f"{sha}:{path}"], capture_output=True)
    if done.returncode != 0:
        raise GitError(done.stderr.decode("utf-8", "replace").strip())
    return done.stdout.decode("latin-1")


def files_needing_review(repo, sha, head):
    """sha 之後改過、要再審的檔案；只改 .md 或 .c／.h 註解的不算。sha 不是 head 的祖先時回傳 None。"""
    if git(repo, "merge-base", "--is-ancestor", sha, head, check=False).returncode != 0:
        return None
    fields = git(repo, "diff", "--name-status", "--no-renames", "-z", sha, head).stdout.split("\0")
    needed = []
    for status, path in zip(fields[0::2], fields[1::2]):
        if path.endswith(".md"):
            continue
        only_comments = (
            status == "M" and FIRMWARE_FILE.search(path)
            and strip_comments(file_at(repo, sha, path)) == strip_comments(file_at(repo, head, path)))
        if not only_comments:
            needed.append(path)
    return needed


def check_review_sha(repo, sha, head, results):
    if sha == head:
        results.append((PASS, "審查 SHA", f"審查到的 commit 等於 HEAD（`{head[:8]}`）"))
        return
    needed = files_needing_review(repo, sha, head)
    if needed is None:
        results.append((FAIL, "審查 SHA", f"審查到 `{sha[:8]}`，不是 HEAD（`{head[:8]}`）的祖先：請審查的 subagent 重看再更新紀錄"))
    elif needed:
        results.append((FAIL, "審查 SHA", f"審查到 `{sha[:8]}`，之後又改了註解與 .md 以外的內容（{', '.join(needed[:4])}）：請審查的 subagent 看修正的 diff 再更新紀錄"))
    else:
        results.append((PASS, "審查 SHA", f"審查到 `{sha[:8]}`，之後到 HEAD（`{head[:8]}`）只改了註解或 .md，不用補審"))


def parse_review(repo, body, head, results):
    """回傳（需人工處理的原因清單）。"""
    m = FW_BLOCK.search(body)
    if not m:
        results.append((FAIL, "審查紀錄", "改到 .c／.h，但描述沒有 `<!-- fw-review:start -->` 到 `<!-- fw-review:end -->` 的審查紀錄"))
        return []
    block = m.group(1)
    reasons = []

    sha = REVIEW_SHA.search(block)
    if not sha:
        results.append((FAIL, "審查 SHA", "審查紀錄沒有「審查到的 commit」"))
    elif len(sha.group(1)) != 40:
        results.append((FAIL, "審查 SHA", f"`{sha.group(1)}` 不是完整 SHA（要 40 碼）"))
    else:
        check_review_sha(repo, sha.group(1).lower(), head, results)

    must = section(block, "必須修正", 3)
    if must is None:
        results.append((FAIL, "必須修正", "審查紀錄缺「### 必須修正」"))
    else:
        bad = []
        for cells in table_rows(must):
            if len(cells) < 5:
                continue
            handled, prevent = cells[3], cells[4]
            skipped = handled.startswith("不修")
            if not handled or "未處理" in handled or handled.startswith("<"):
                bad.append(cells[0])
            elif skipped:
                # 剩下的工作已另開 issue 追蹤時不擋合併（使用者 2026-12-18 決定）
                if not re.search(r"另開 #\d+", handled):
                    reasons.append(f"必須修正 #{cells[0]} 決定不修")
            elif not prevent:
                bad.append(cells[0])
        if bad:
            results.append((FAIL, "必須修正", f"第 {'、'.join(sorted(set(bad)))} 項的「處理」或「防止再犯」沒填，或寫「未處理」"))
        else:
            results.append((PASS, "必須修正", "每一項都有處理與防止再犯"))

    advice = section(block, "建議修正", 3)
    if advice is not None:
        bad = []
        for cells in table_rows(advice):
            if len(cells) < 4:
                continue
            handled = cells[3]
            if not re.search(r"另開 #\d+|已修正|不修", handled):
                bad.append(cells[0])
        if bad:
            results.append((FAIL, "建議修正", f"第 {'、'.join(bad)} 項的處理沒有「另開 #N」「已修正」或「不修：原因」：沒在這個 MR 修的要另開 issue，在開 MR 之前開好"))
        else:
            results.append((PASS, "建議修正", "每一項都有處理（另開 #N／已修正／不修）"))

    manual = section(block, "需人工對照手冊", 3)
    if manual is not None:
        rows = [r for r in table_rows(manual) if len(r) >= 2 and r[1] and not r[1].startswith("<")]
        if rows:
            reasons.append(f"{len(rows)} 項需人工對照手冊")
    return reasons


def check_review(repo, body, head, results):
    reasons = parse_review(repo, body, head, results)
    danger = section(body, "Merge Danger") or ""
    danger = danger.split("<!-- fw-review:start -->")[0]
    if reasons and not re.search(r"不合併|沒合併|未合併", danger):
        results.append((FAIL, "Merge Danger", f"有 {'、'.join(reasons)}，通過後不合併；Merge Danger 要寫出為什麼沒合併"))
    return reasons


def run_checks(repo, target, body, project=":id"):
    """回傳（結果清單, 通過後可不可以合併的說明）。"""
    results = []
    check_branch(repo, target, results)
    ref, note = target_ref(repo, target)
    if note:
        results.append((WARN, "目標分支", note))
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    check_commits(repo, ref, results)
    changed = git(repo, "diff", "--name-only", f"{ref}...HEAD").stdout.splitlines()
    firmware = any(FIRMWARE_FILE.search(f) for f in changed)
    check_worktree(repo, results)
    check_body_shape(body, results)
    templates = []
    for p in (BUILTIN_TEMPLATE, os.path.join(repo, REPO_TEMPLATE_PATH)):
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                templates.append(f.read())
    check_placeholders(body, templates, results)
    check_forbidden(body, results)
    check_closes(body, firmware, results, project)
    # 路徑條件要看得到搬走前的路徑；-z 讓中文檔名維持原樣，不加引號跳脫
    touched = git(repo, "diff", "--name-only", "--no-renames", "-z", f"{ref}...HEAD").stdout.split("\0")
    ran = check_checklist(repo, target, body, firmware, [p for p in touched if p], results)
    if ran:
        check_stamp(repo, body, results)
    reasons = []
    if firmware:
        reasons = check_review(repo, body, head, results)
        results.append((INFO, "合併", "「沒有審到的部分」有要在硬體上確認的驗收條件時，通過後也不合併（腳本看不出來，要人工判斷）"))
    if reasons:
        merge = "不合併：" + "、".join(reasons)
    else:
        merge = "pipeline 通過後由 Claude 合併"
    return results, merge


def print_report(results, merge):
    for level, name, detail in results:
        print(f"[{level}] {name}：{detail}")
    fails = sum(1 for r in results if r[0] == FAIL)
    warns = sum(1 for r in results if r[0] == WARN)
    print(f"結果：{fails} 項 FAIL、{warns} 項 WARN")
    print(f"通過後：{merge}")
    return fails


# ---------- create ----------

def create_mr(repo, target, title, body, project, branch):
    pushed = git(repo, "push", "-u", "origin", branch, check=False)
    if pushed.returncode != 0:
        print("push 失敗：" + (pushed.stderr or pushed.stdout).strip(), file=sys.stderr)
        return 2
    done = subprocess.run(
        [glab_path(), "api", "-X", "POST", f"projects/{project}/merge_requests",
         "-f", f"source_branch={branch}", "-f", f"target_branch={target}",
         "-f", f"title={title}", "-f", f"description={body}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=repo,
    )
    if done.returncode != 0:
        print("開 MR 失敗：" + (done.stderr or done.stdout).strip(), file=sys.stderr)
        print("分支已 push；同一條分支已有 MR 時，改用 glab api 更新那個 MR 的描述。", file=sys.stderr)
        return 2
    mr = json.loads(done.stdout)
    print(json.dumps({"iid": mr["iid"], "web_url": mr["web_url"]}, ensure_ascii=False))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["check", "create"])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--target", required=True)
    ap.add_argument("--body", required=True, help="MR 描述檔")
    ap.add_argument("--title")
    ap.add_argument("--project", default=":id")
    args = ap.parse_args(argv)
    if args.command == "create" and not args.title:
        ap.error("create 要 --title")

    with open(args.body, encoding="utf-8") as f:
        body = f.read()
    try:
        results, merge = run_checks(args.repo, args.target, body, args.project)
    except GitError as e:
        print(f"git 失敗：{e}", file=sys.stderr)
        return 1
    if print_report(results, merge):
        return 1
    if args.command == "check":
        return 0
    branch = git(args.repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    return create_mr(args.repo, args.target, args.title, body, args.project, branch)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
