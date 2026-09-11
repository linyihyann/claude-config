#!/usr/bin/env python3
"""Release notes for one firmware release, read out of the commit history.

Produces two renderings of the same range of commits, because two different
people read them:

  RELEASE_NOTES.md   ships inside the release folder, next to the .04 and the
                     .srec. Written for whoever receives the firmware: what
                     changed in the product, no commit hashes, no CI churn.
  CHANGELOG.md       lives at the repo root and accumulates. Written for us:
                     every commit, with its scope and short hash, so a line in
                     a release note can be traced back to the change that
                     caused it.

Standard library only -- these projects deliberately avoid a pip step.

Usage:
    python release_notes.py <project_dir> --version 94.22.186.0b1
                            [--bl-version 94.2.1.1r10] [--date YYYY-MM-DD]
                            [--from REV] [--to REV]
                            [--check] [--no-changelog] [--selftest]

Where the range comes from
--------------------------

`--from` defaults to the nearest release tag reachable from HEAD -- that is,
the tag the *previous* release created. So the normal case needs no arguments
beyond the version: the range is "everything since we last shipped".

If no such tag exists the range is the whole history, and the notes say so.
That is the honest answer for a first release, and it is also what happens on
a repo that started tagging today: the first set of notes is long and mostly
lands in 其他變更, and every set after it is clean.

What the convention buys, and what it does not
-----------------------------------------------

Grouping comes from Conventional Commits (see tools/ci/lint_commit_msg.py in
each repo, and the commit-msg hook that enforces it). A commit that does not
parse is *not* dropped -- it goes to 其他變更 with its subject intact. Dropping
it would make the notes quietly incomplete, which is worse than untidy, and
every commit predating the hook is in exactly that shape.

The type also decides who sees a line. `feat`, `fix`, `perf` and anything
marked breaking describe the product and go in both files; `ci`, `chore`,
`test`, `build`, `style`, `docs` and `refactor` describe the工作 and go only in
the changelog, counted but not listed in the shipped notes. A customer reading
"ci: 更新 runner 設定" learns nothing and trusts the document less.
"""

import argparse
import datetime as _dt
import os
import re
import subprocess
import sys

# type -> (中文標題, 出現在隨貨的發行說明裡嗎)
#
# Order matters: it is the order sections appear. Most-consequential first, so
# the reader who stops after ten lines has read the ten that mattered.
TYPES = [
    ("feat",     ("新功能",   True)),
    ("fix",      ("修正",     True)),
    ("perf",     ("效能",     True)),
    ("revert",   ("回退",     True)),
    ("refactor", ("重構",     False)),
    ("docs",     ("文件",     False)),
    ("test",     ("測試",     False)),
    ("build",    ("建置",     False)),
    ("ci",       ("CI",       False)),
    ("style",    ("格式",     False)),
    ("chore",    ("雜項",     False)),
    ("_other",   ("其他變更", False)),
]
TITLES = dict(TYPES)
ORDER = [t for t, _ in TYPES]

BREAKING_TITLE = "相容性變更"

HEADER_RE = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[^()]+)\))?(?P<bang>!)?: (?P<desc>.+)$")

# git's own messages. They are real commits and belong in the changelog, but
# they describe the history's shape rather than the product.
MERGE_RE = re.compile(r"^Merge ")

RECORD = "\x1e"        # between commits
FIELD = "\x1f"         # between fields of one commit


class Fail(Exception):
    pass


# ------------------------------------------------------------------- git ----

def git(repo, args):
    # encoding is pinned rather than left to the locale: git writes commit
    # messages back as UTF-8, while the default on these Windows machines is
    # cp950. Without this every Chinese subject comes back as mojibake -- and
    # it still *parses*, so the notes would be generated, written and shipped
    # looking like line noise rather than failing.
    proc = subprocess.run(["git"] + args, cwd=repo, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True,
                          encoding="utf-8", errors="replace")
    return proc.returncode, proc.stdout


def repo_root(start):
    rc, out = git(start, ["rev-parse", "--show-toplevel"])
    if rc != 0:
        raise Fail("%s is not inside a git repository, so there is no history "
                   "to write notes from" % start)
    return out.strip()


def previous_tag(repo, pattern):
    """The release tag the last release left behind, or None on a first release."""
    rc, out = git(repo, ["describe", "--tags", "--abbrev=0",
                         "--match", pattern, "HEAD"])
    return out.strip() if rc == 0 and out.strip() else None


def commits(repo, since, until):
    """Commits in (since, until], newest first."""
    rng = "%s..%s" % (since, until) if since else until
    fmt = FIELD.join(["%H", "%h", "%s", "%b", "%an", "%cI"]) + RECORD
    rc, out = git(repo, ["log", "--no-merges", "--format=" + fmt, rng])
    if rc != 0:
        raise Fail("git log %s failed -- is %s a valid revision?"
                   % (rng, since or until))
    items = []
    for chunk in out.split(RECORD):
        chunk = chunk.strip("\n")
        if not chunk.strip():
            continue
        parts = chunk.split(FIELD)
        if len(parts) < 6:
            continue
        sha, short, subject, body, author, when = parts[:6]
        items.append(parse(subject, body, sha, short, author, when))
    return items


# ----------------------------------------------------------------- parse ----

def parse(subject, body, sha="", short="", author="", when=""):
    """Split one commit into the fields the notes are grouped by."""
    m = HEADER_RE.match(subject)
    breaking = False
    if m:
        kind = m.group("type") if m.group("type") in TITLES else "_other"
        scope = m.group("scope") or ""
        desc = m.group("desc").strip()
        breaking = bool(m.group("bang"))
        if kind == "_other":
            # A well-formed header whose type is not one of ours: keep the whole
            # subject, because the type carries meaning we are not entitled to
            # discard.
            desc = subject.strip()
            scope = ""
    else:
        kind, scope, desc = "_other", "", subject.strip()

    if re.search(r"^BREAKING[ -]CHANGE:", body or "", re.M):
        breaking = True

    return {"type": kind, "scope": scope, "desc": desc, "breaking": breaking,
            "sha": sha, "short": short, "author": author, "when": when,
            "subject": subject, "body": body or "",
            "merge": bool(MERGE_RE.match(subject))}


def group(items):
    """type -> [commit], in ORDER, skipping empty groups."""
    out = {}
    for c in items:
        out.setdefault(c["type"], []).append(c)
    return [(k, out[k]) for k in ORDER if out.get(k)]


def breaking_notes(items):
    """The BREAKING CHANGE: paragraphs, so the notes carry the explanation."""
    notes = []
    for c in items:
        if not c["breaking"]:
            continue
        m = re.search(r"^BREAKING[ -]CHANGE:\s*(.+?)(?:\n\n|\Z)",
                      c["body"], re.M | re.S)
        notes.append((c, " ".join(m.group(1).split()) if m else c["desc"]))
    return notes


# ---------------------------------------------------------------- render ----

def _line(c, with_hash):
    scope = "**%s**：" % c["scope"] if c["scope"] else ""
    tail = " (%s)" % c["short"] if with_hash and c["short"] else ""
    return "- %s%s%s" % (scope, c["desc"], tail)


def render_notes(items, version, bl_version, date, since, head_short):
    """The customer-facing document that ships in the release folder."""
    out = []
    out.append("# 韌體發行說明 %s" % version)
    out.append("")
    out.append("| 項目 | 內容 |")
    out.append("|---|---|")
    out.append("| 發行日期 | %s |" % date)
    out.append("| App 版本 | %s |" % version)
    if bl_version:
        out.append("| Bootloader 版本 | %s |" % bl_version)
    out.append("| 對應 commit | %s |" % (head_short or "（不在版控中）"))
    out.append("| 變更範圍 | %s |"
               % ("自 %s 起" % since if since else "首次發行，含全部歷史"))
    out.append("")

    shown = 0
    brk = breaking_notes(items)
    if brk:
        out.append("## %s" % BREAKING_TITLE)
        out.append("")
        out.append("> 以下變更會影響既有行為，升級前請確認。")
        out.append("")
        for c, why in brk:
            out.append("- %s" % why)
        out.append("")
        shown += len(brk)

    for kind, group_items in group(items):
        title, customer_facing = TITLES[kind]
        if not customer_facing:
            continue
        out.append("## %s" % title)
        out.append("")
        for c in group_items:
            out.append(_line(c, with_hash=False))
        out.append("")
        shown += len(group_items)

    internal = sum(len(g) for k, g in group(items) if not TITLES[k][1])
    if not shown and not internal:
        out.append("本次發行與前一版之間沒有任何 commit。")
        out.append("")
    elif not shown:
        out.append("本次發行沒有功能面的變更，%d 筆皆為內部調整"
                   "（測試、CI、重構、文件等）。" % internal)
        out.append("")
    elif internal:
        out.append("---")
        out.append("")
        out.append("另有 %d 筆不影響功能的內部變更（測試、CI、重構、文件等），"
                   "詳見 repo 的 CHANGELOG.md。" % internal)
        out.append("")

    return "\n".join(out).rstrip() + "\n"


def render_changelog_entry(items, version, bl_version, date, since):
    """One section for the accumulating repo changelog."""
    out = []
    head = "## %s — %s" % (version, date)
    if bl_version:
        head += "（Bootloader %s）" % bl_version
    out.append(head)
    out.append("")
    if since:
        out.append("_變更範圍：`%s..HEAD`，共 %d 筆_" % (since, len(items)))
    else:
        out.append("_首次發行，含全部歷史，共 %d 筆_" % len(items))
    out.append("")

    brk = breaking_notes(items)
    if brk:
        out.append("### %s" % BREAKING_TITLE)
        out.append("")
        for c, why in brk:
            out.append("- %s (%s)" % (why, c["short"]))
        out.append("")

    for kind, group_items in group(items):
        out.append("### %s" % TITLES[kind][0])
        out.append("")
        for c in group_items:
            out.append(_line(c, with_hash=True))
        out.append("")

    if not items:
        out.append("_沒有 commit。_")
        out.append("")

    return "\n".join(out).rstrip() + "\n"


CHANGELOG_HEADER = """# Changelog

本檔案由發行流程自動維護，請勿手動編輯既有段落 —— 每次發行時
`release_package.py` 會在下面插入一段新的。內容取自 commit 訊息，
格式為 Conventional Commits（見 `tools/ci/lint_commit_msg.py`）。

新的在上面。
"""


def prepend_changelog(path, entry, version):
    """Insert `entry` under the header, newest first. Returns a status string."""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            existing = fh.read()
    else:
        existing = CHANGELOG_HEADER

    # Re-releasing a version must not silently stack two sections for it.
    if re.search(r"^## %s\b" % re.escape(version), existing, re.M):
        return "skipped: %s 已經在 CHANGELOG.md 裡了" % version

    # The header ends at the first section, or at the end of the file.
    m = re.search(r"^## ", existing, re.M)
    if m:
        head, rest = existing[:m.start()], existing[m.start():]
    else:
        head, rest = existing.rstrip() + "\n", ""
    if not head.endswith("\n\n"):
        head = head.rstrip("\n") + "\n\n"

    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + entry + ("\n" + rest if rest else ""))
    return "wrote %s" % os.path.basename(path)


# -------------------------------------------------------------- selftest ----

PARSE_CASES = [
    ("feat(bsw): 新增 CAN 訊息解析", "feat", "bsw", False),
    ("fix: 修正 CRC 溢位", "fix", "", False),
    ("feat(api)!: 改變回傳格式", "feat", "api", True),
    ("perf(radar): 少一次記憶體搬移", "perf", "radar", False),
    ("修正 CRC 校驗溢位", "_other", "", False),
    ("Merge branch 'x' into 'main'", "_other", "", False),
    ("wip(bsw): 先存個檔", "_other", "", False),
]


def selftest():
    failures = []
    for subject, kind, scope, breaking in PARSE_CASES:
        got = parse(subject, "")
        if (got["type"], got["scope"], got["breaking"]) != (kind, scope, breaking):
            failures.append("  %-34s 預期 (%s,%s,%s)，實際 (%s,%s,%s)"
                            % (subject, kind, scope, breaking,
                               got["type"], got["scope"], got["breaking"]))

    # A BREAKING CHANGE: footer marks the commit even without the `!`.
    if not parse("fix: 換掉舊介面", "BREAKING CHANGE: 舊 API 移除")["breaking"]:
        failures.append("  BREAKING CHANGE 頁尾沒有被認出來")

    # An unparsed subject must survive intact -- silently dropping it is the one
    # failure that would make the notes wrong rather than untidy.
    if parse("隨手改個東西", "")["desc"] != "隨手改個東西":
        failures.append("  無法解析的 subject 沒有被原樣保留")

    # Every type in TYPES must have a title, or a group renders as a KeyError.
    for kind in ORDER:
        if kind not in TITLES:
            failures.append("  %s 沒有中文標題" % kind)

    return failures


# ------------------------------------------------------------------ main ----

def build(project, version, bl_version=None, date=None, since=None,
          until="HEAD", tag_pattern="v*"):
    """Everything except writing. Returns (notes_md, changelog_md, facts)."""
    repo = repo_root(project)
    if since is None:
        since = previous_tag(repo, tag_pattern)
    rc, head = git(repo, ["rev-parse", "--short", until])
    head_short = head.strip() if rc == 0 else ""

    items = commits(repo, since, until)
    date = date or _dt.date.today().strftime("%Y-%m-%d")

    facts = {
        "repo": repo, "since": since, "until": until, "head": head_short,
        "count": len(items),
        "customer": sum(len(g) for k, g in group(items) if TITLES[k][1]),
        "internal": sum(len(g) for k, g in group(items) if not TITLES[k][1]),
        "breaking": sum(1 for c in items if c["breaking"]),
        "unparsed": sum(1 for c in items if c["type"] == "_other"),
    }
    return (render_notes(items, version, bl_version, date, since, head_short),
            render_changelog_entry(items, version, bl_version, date, since),
            facts)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".",
                    help="S32DS project dir (or anywhere inside the repo)")
    ap.add_argument("--version", help="app version, e.g. 94.22.186.0b1")
    ap.add_argument("--bl-version", help="bootloader version, e.g. 94.2.1.1r10")
    ap.add_argument("--date", help="release date YYYY-MM-DD (default: today)")
    ap.add_argument("--from", dest="since", metavar="REV",
                    help="range start (default: nearest release tag)")
    ap.add_argument("--to", dest="until", default="HEAD", metavar="REV")
    ap.add_argument("--tag-pattern", default="v*",
                    help="which tags count as releases (default: v*)")
    ap.add_argument("--out", metavar="DIR",
                    help="write RELEASE_NOTES.md into this folder")
    ap.add_argument("--changelog", metavar="FILE",
                    help="changelog to prepend to (default: <repo>/CHANGELOG.md)")
    ap.add_argument("--no-changelog", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="print both documents, write nothing")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    failures = selftest()
    if failures:
        print("release_notes: 這支產生器自己的測試沒過，輸出不可信：", file=sys.stderr)
        for f in failures:
            print(f, file=sys.stderr)
        return 2
    if args.selftest:
        print("release_notes: %d 個解析案例全數通過" % len(PARSE_CASES))
        return 0

    if not args.version:
        raise Fail("--version is required (the app version this release ships, "
                   "e.g. 94.22.186.0b1)")

    project = os.path.abspath(args.project)
    notes, entry, facts = build(project, args.version, args.bl_version,
                                args.date, args.since, args.until,
                                args.tag_pattern)

    print("release notes range : %s..%s  (%d commits)"
          % (facts["since"] or "（全部歷史）", facts["until"], facts["count"]))
    print("  產品面 %d 筆、內部 %d 筆、相容性變更 %d 筆、無法解析 %d 筆"
          % (facts["customer"], facts["internal"], facts["breaking"],
             facts["unparsed"]))
    if facts["unparsed"]:
        print("  （無法解析的會原樣放進「其他變更」，不會被丟掉）")

    if args.check:
        print("\n" + "=" * 70 + "\nRELEASE_NOTES.md\n" + "=" * 70)
        print(notes)
        print("=" * 70 + "\nCHANGELOG.md 會插入的段落\n" + "=" * 70)
        print(entry)
        print("--check given: nothing written.")
        return 0

    if args.out:
        os.makedirs(args.out, exist_ok=True)
        path = os.path.join(args.out, "RELEASE_NOTES.md")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(notes)
        print("wrote %s" % path)

    if not args.no_changelog:
        path = args.changelog or os.path.join(facts["repo"], "CHANGELOG.md")
        print("changelog: %s" % prepend_changelog(path, entry, args.version))

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as exc:
        sys.stderr.write("error: %s\n" % exc)
        sys.exit(1)
