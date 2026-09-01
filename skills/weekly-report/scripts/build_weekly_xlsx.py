# -*- coding: utf-8 -*-
"""以最新一份週報為範本，換掉內容後另存新檔。

樣式、欄寬、框線、列印設定完全沿用範本 —— 只重寫 sharedStrings 與 sheetData，
其餘 zip entry 逐位元組原樣寫回。不需要安裝任何套件。

    python build_weekly_xlsx.py spec.json [--check]

spec.json:
    {
      "date": "20260828",                      # 選填，預設今天
      "template": "<path>",                    # 選填，預設抓資料夾內日期最新那份
      "dir": "D:/03. Documents/01. Weekly Report",   # 選填
      "rows": [
        {"status": "已開案", "project": "為昇科\\nCMC DH 控制器",
         "owner": "林義晏", "content": "本週：\\n...", "milestone": "", "note": ""}
      ]
    }
"""
import argparse
import datetime as _dt
import json
import re
import sys
import zipfile
from html import escape
from pathlib import Path

DEFAULT_DIR = Path(r"D:\03. Documents\01. Weekly Report")
STEM = "週報_軟體開發部_林義晏_"
LINE_PT = 15.75  # 範本的單行列高

# 每個資料列七格的 style id，取自範本。第一個資料列的 A 欄用 21（上框線）。
DATA_STYLES = {"A": 9, "B": 13, "C": 13, "D": 13, "E": 14, "F": 11, "G": 12}
FIRST_ROW_A = 21
BLANK_STYLES = {"A": 9, "B": 13, "C": 10, "D": 13, "E": 20, "F": 11, "G": 12}
COLS = "ABCDEFG"


def latest_template(folder: Path) -> Path:
    cands = sorted(
        (p for p in folder.glob(STEM + "*.xlsx") if not p.name.startswith("~$")),
        key=lambda p: p.name,
    )
    if not cands:
        sys.exit("找不到範本：%s\\%s*.xlsx" % (folder, STEM))
    return cands[-1]


def build(spec: dict, check: bool) -> Path:
    folder = Path(spec.get("dir") or DEFAULT_DIR)
    date = spec.get("date") or _dt.date.today().strftime("%Y%m%d")
    tpl = Path(spec["template"]) if spec.get("template") else latest_template(folder)
    dst = folder / ("%s%s.xlsx" % (STEM, date))
    rows = spec["rows"]
    if not rows:
        sys.exit("spec 裡沒有任何 row")

    print("範本 : %s" % tpl.name)
    print("輸出 : %s" % dst.name)
    for i, r in enumerate(rows, 1):
        head = r["content"].splitlines()[0] if r.get("content") else ""
        print("  %d. [%s] %s — %d 行  %s" % (
            i, r.get("status", ""), r.get("project", "").replace("\n", " "),
            r.get("content", "").count("\n") + 1, head))

    if dst.exists() and not spec.get("overwrite"):
        sys.exit("已存在同名檔案，不覆蓋：%s（要取代請在 spec 加 \"overwrite\": true）" % dst)
    # Excel 開著時會留一個 ~$ 鎖定檔，寫入會得到 PermissionError。先講清楚是什麼原因。
    lock = dst.parent / ("~$" + dst.name)
    if lock.exists():
        sys.exit("%s 正被 Excel 開啟（偵測到鎖定檔 %s）。請先關閉該檔案再重跑。" % (dst.name, lock.name))
    if check:
        print("\n--check：未寫入任何檔案")
        return dst

    with zipfile.ZipFile(tpl) as z:
        names = z.namelist()
        data = {n: z.read(n) for n in names}
        infos = {i.filename: i for i in z.infolist()}

    # ---- sharedStrings：保留範本前 7 個表頭字串，其餘依本次內容重建 ----
    ss = data["xl/sharedStrings.xml"].decode("utf-8")
    tpl_si = re.findall(r"<si>.*?</si>", ss, re.S)
    header = tpl_si[:7]
    if len(header) < 7:
        sys.exit("範本的 sharedStrings 少於 7 個表頭字串，格式不符")

    strings, index = [], {}

    def sid(text: str) -> int:
        if text not in index:
            index[text] = len(strings) + 7
            strings.append(text)
        return index[text]

    cells = []  # (row_no, {col: (style, value, is_string)})
    for n, r in enumerate(rows):
        rn = n + 2
        st = dict(DATA_STYLES)
        if rn == 2:
            st["A"] = FIRST_ROW_A
        vals = {
            "A": (st["A"], sid(r.get("status", "")), True),
            "B": (st["B"], n + 1, False),
            "C": (st["C"], sid(r.get("project", "")), True),
            "D": (st["D"], sid(r.get("owner", "林義晏")), True),
            "E": (st["E"], sid(r.get("content", "")), True),
            "F": (st["F"], sid(r["milestone"]), True) if r.get("milestone") else (st["F"], None, False),
            "G": (st["G"], sid(r["note"]), True) if r.get("note") else (st["G"], None, False),
        }
        cells.append((rn, vals, r.get("content", "")))

    body = "".join(
        "<si><t>%s</t><phoneticPr fontId=\"4\" type=\"noConversion\"/></si>" % escape(s)
        for s in strings
    )
    n_si = 7 + len(strings)
    n_ref = 7 + sum(1 for _, v, _ in cells for c in COLS if v[c][2])
    data["xl/sharedStrings.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'count="%d" uniqueCount="%d">%s%s</sst>' % (n_ref, n_si, "".join(header), body)
    ).encode("utf-8")

    # ---- sheetData ----
    sheet = data["xl/worksheets/sheet1.xml"].decode("utf-8")
    tpl_rows = re.findall(r"<row .*?</row>", sheet, re.S)
    row1, closing_row = tpl_rows[0], tpl_rows[-1]
    # 範本裡沒有內容的列（不含表頭與最後一列），原樣沿用它們的 style
    tpl_blanks = [r for r in tpl_rows[1:-1] if "<v>" not in r]
    last = max(len(tpl_rows), len(cells) + 2)

    def renumber(row_xml: str, rn: int) -> str:
        row_xml = re.sub(r'(<row r=")\d+(")', lambda m: m.group(1) + str(rn) + m.group(2), row_xml)
        return re.sub(r'(<c r="[A-G])\d+(")', lambda m: m.group(1) + str(rn) + m.group(2), row_xml)

    out = [row1]
    for rn, vals, content in cells:
        ht = round((content.count("\n") + 1) * LINE_PT, 2)
        cs = []
        for c in COLS:
            style, val, is_str = vals[c]
            if val is None:
                cs.append('<c r="%s%d" s="%d"/>' % (c, rn, style))
            elif is_str:
                cs.append('<c r="%s%d" s="%d" t="s"><v>%d</v></c>' % (c, rn, style, val))
            else:
                cs.append('<c r="%s%d" s="%d"><v>%d</v></c>' % (c, rn, style, val))
        out.append('<row r="%d" spans="1:7" ht="%s">%s</row>' % (rn, ht, "".join(cs)))
    for i, rn in enumerate(range(len(cells) + 2, last)):
        if tpl_blanks:
            out.append(renumber(tpl_blanks[min(i, len(tpl_blanks) - 1)], rn))
        else:
            cs = "".join('<c r="%s%d" s="%d"/>' % (c, rn, BLANK_STYLES[c]) for c in COLS)
            out.append('<row r="%d" spans="1:7">%s</row>' % (rn, cs))
    out.append(renumber(closing_row, last))

    sheet = re.sub(r"<sheetData>.*?</sheetData>",
                   lambda _: "<sheetData>%s</sheetData>" % "".join(out), sheet, flags=re.S)
    sheet = re.sub(r'<dimension ref="A1:G\d+"/>', '<dimension ref="A1:G%d"/>' % last, sheet)
    data["xl/worksheets/sheet1.xml"] = sheet.encode("utf-8")

    # 範本內容已整份讀進記憶體，所以 dst 就是 tpl（原地更新同一份週報）也安全
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            zi = zipfile.ZipInfo(n, date_time=infos[n].date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = infos[n].external_attr
            z.writestr(zi, data[n])

    # ---- 寫入後讀回驗證 ----
    with zipfile.ZipFile(dst) as z:
        back = z.read("xl/sharedStrings.xml").decode("utf-8")
    for _, _, content in cells:
        if content and escape(content) not in back:
            sys.exit("驗證失敗：內容沒有正確寫入 %s" % dst)
    print("\n已寫入並驗證：%s" % dst)
    return dst


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--check", action="store_true", help="只列規劃，不寫檔")
    a = ap.parse_args()
    build(json.loads(Path(a.spec).read_text(encoding="utf-8")), a.check)
