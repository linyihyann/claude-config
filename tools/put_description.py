"""改 issue／MR 的內文：PUT 前檢查、先備份，PUT 後讀回比對。

依據：2026-12-16 bootloader #35 的內文被清空：描述檔寫失敗成 0 byte，下一個指令照樣 PUT。
GitLab 14.6 沒有內文版本的 API，清掉就只能靠對話裡留著的原文還原。

用法：
    python put_description.py <專案 id 或 :id> <issues|merge_requests> <iid> <描述檔> [--allow-shrink]

- 描述檔要存在、是 UTF-8、去掉空白後不是空的
- 新內文比現有內文短一半以上時拒絕（`--allow-shrink` 明說要大幅刪減時才放行）：
  門檻 1/2 是推測值，沒有規格來源；目的只是擋住「檔案寫到一半」這類截斷
- PUT 前把現有內文存到備份資料夾（%TEMP%/claude-description-backups），輸出備份路徑
- PUT 後重新讀內文，和描述檔比對（換行差異不算）；不一致時結束碼 1，訊息附備份路徑
- 檢查沒過、讀不到現有內文：不 PUT，結束碼 2

hooks/check_description_put.py 擋下沒經過這支腳本的 glab 內文 PUT。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import namedtuple
from datetime import datetime
from urllib.parse import quote

GLAB_FALLBACK = r"C:\Users\02172\AppData\Local\Programs\glab\glab.exe"
KINDS = ("issues", "merge_requests")
MIN_KEEP_RATIO = 0.5
BACKUP_DIR = os.path.join(tempfile.gettempdir(), "claude-description-backups")

Result = namedtuple("Result", "backup verified")


class PutError(Exception):
    """檢查沒過、讀不到或讀回不一致。"""


def normalize(text):
    return text.replace("\r\n", "\n")


def real_glab(args):
    done = subprocess.run([shutil.which("glab") or GLAB_FALLBACK] + list(args),
                          capture_output=True, timeout=60)
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).decode("utf-8", errors="replace").strip()
        raise RuntimeError(detail[:300])
    return done.stdout


def read_new_body(path):
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as error:
        raise PutError(f"描述檔讀不到：{path}（{error.strerror}）")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise PutError(f"描述檔不是 UTF-8：{path}。用 UTF-8 重新寫入再 PUT")
    if not text.strip():
        raise PutError(f"描述檔是空的：{path}。不 PUT：內文會被清空")
    return text


def current_body(glab, api_path):
    try:
        return json.loads(glab(["api", api_path]).decode("utf-8"))["description"] or ""
    except Exception as error:  # noqa: BLE001
        raise PutError(f"現有內文讀不到（{api_path}）：{error}。不 PUT：沒有備份就不改")


def save_backup(backup_dir, project, kind, iid, old):
    os.makedirs(backup_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"{quote(str(project), safe='')}-{kind}-{iid}-{stamp}.md".replace("%", "_")
    path = os.path.join(backup_dir, name)
    with open(path, "wb") as handle:
        handle.write(old.encode("utf-8"))
    return path


def put_description(project, kind, iid, path, glab, backup_dir=BACKUP_DIR, allow_shrink=False):
    if kind not in KINDS:
        raise PutError(f"種類只能是 {' 或 '.join(KINDS)}，收到 {kind}")
    new = read_new_body(path)
    api_path = f"projects/{project}/{kind}/{iid}"
    old = current_body(glab, api_path)
    if old and not allow_shrink and len(new) < len(old) * MIN_KEEP_RATIO:
        raise PutError(f"新內文 {len(new)} 字，現有 {len(old)} 字，短了一半以上。"
                       "確定要大幅刪減時加 --allow-shrink；否則檢查描述檔是不是寫到一半")
    backup = save_backup(backup_dir, project, kind, iid, old)
    try:
        glab(["api", "-X", "PUT", api_path, "-F", f"description=@{path}"])
        after = current_body(glab, api_path)
    except (RuntimeError, PutError) as error:
        raise PutError(f"PUT 或讀回失敗：{error}。原內文備份在 {backup}")
    if normalize(after).rstrip() != normalize(new).rstrip():
        raise PutError(f"讀回的內文和描述檔不同（讀回 {len(after)} 字，描述檔 {len(new)} 字）。"
                       f"原內文備份在 {backup}")
    return Result(backup, True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="改 issue／MR 內文（檢查、備份、讀回比對）")
    parser.add_argument("project", help="專案 id、:id 或編碼過的路徑")
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("iid", type=int)
    parser.add_argument("file", help="新內文的 UTF-8 檔案")
    parser.add_argument("--allow-shrink", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = put_description(args.project, args.kind, args.iid, args.file, real_glab,
                                 allow_shrink=args.allow_shrink)
    except PutError as error:
        print(f"put_description：{error}", file=sys.stderr)
        return 1 if "讀回" in str(error) or "PUT 或" in str(error) else 2
    print(f"已更新 {args.kind}/{args.iid}，讀回一致；原內文備份：{result.backup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
