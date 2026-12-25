"""檢查這條分支新增或改過的 mutant 編不編得過：只編譯改壞的那個 .c，不連結、不跑測試，不寫任何檔案。

    python check_mutant_build.py <repo 或 worktree 的路徑> --base <目標分支，例如 origin/main>

編不過的 mutant 到排程的 test:mutation 才會被發現。編譯指令取自工作樹既有的主機測試建置（ninja -t compdb），
所以先執行過 cmake --preset host-test。標頭檔的 mutant、主機測試沒編到的 .c 列為「沒檢查」，不當成通過。
結束碼：0 沒有編不過的；1 有編不過或 find 對不到的；2 沒辦法檢查。
"""
import argparse
import concurrent.futures
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path

from check_mutant_find import CATALOG, is_catalog_file

# 編譯多半在等行程啟動與讀標頭；留一半核心給同一台機器上的其他工作（CI runner）
WORKERS = max(1, (os.cpu_count() or 2) // 2)
WITH_VALUE = ("-o", "-MT", "-MF", "-MQ")
WITHOUT_VALUE = ("-c", "-MD", "-MMD")


class CannotCheck(Exception):
    """沒辦法檢查：和「檢查過、沒有問題」分開回報。"""


def _git(repo, *arguments):
    return subprocess.run(["git", "-C", str(repo), *arguments], capture_output=True, text=True, encoding="utf-8",
                          check=False)


def changed_mutants(repo, base, keys):
    """-> 和分支起點（base 與 HEAD 的共同祖先）相比，新增的、或 keys 其中一欄不同的 mutant。"""
    start = _git(repo, "merge-base", base, "HEAD")
    if start.returncode != 0:
        raise CannotCheck(f"找不到 {base} 與 HEAD 的共同祖先：{start.stderr.strip()}")
    commit = start.stdout.strip()

    # 一次讀完，不逐檔啟動 git：Windows 上每啟動一次約一秒，controller 有幾十個 mutant 檔
    archive = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", commit, "tools/test"],
                             capture_output=True, check=False)
    old = {}
    if archive.returncode == 0:
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
            for member in tar:
                if member.isfile() and is_catalog_file(Path(member.name)):
                    document = json.loads(tar.extractfile(member).read().decode("utf-8"))
                    old.update({mutant["id"]: mutant for mutant in document["mutants"]})

    changed = []
    for path in sorted((repo / CATALOG).glob("*.json")):
        for mutant in json.loads(path.read_text(encoding="utf-8"))["mutants"]:
            before = old.get(mutant["id"])
            if before is None or any(before.get(key) != mutant.get(key) for key in keys):
                changed.append(mutant)
    return changed


def _same_path(path):
    return os.path.normcase(os.path.realpath(path))


def compile_commands(repo):
    """-> {原始檔: [(編譯參數, 執行目錄)]}；參數已去掉輸入檔與所有輸出。"""
    try:
        project = json.loads((repo / "tools" / "ci" / "project.json").read_text(encoding="utf-8"))
        build = repo / "tools" / "test" / project["test"]["build_dir"]
        cache = (build / "CMakeCache.txt").read_text(encoding="utf-8")
    except (OSError, KeyError) as error:
        raise CannotCheck(f"沒有主機測試的建置，先在 tools/test 執行 cmake --preset host-test（{error}）") from error
    if not (build / "build.ninja").is_file():
        raise CannotCheck("沒有 build.ninja，先在 tools/test 執行 cmake --preset host-test")

    ninja = re.search(r"^CMAKE_MAKE_PROGRAM:\w+=(.+)$", cache, re.M)
    listed = subprocess.run([ninja.group(1).strip() if ninja else "ninja", "-t", "compdb"], cwd=build,
                            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if listed.returncode != 0:
        raise CannotCheck(f"ninja -t compdb 失敗：{listed.stderr.strip()}")

    commands = {}
    for entry in json.loads(listed.stdout):
        if not entry["file"].lower().endswith(".c"):
            continue
        words = [word.replace('"', "") for word in re.findall(r'(?:[^\s"]|"[^"]*")+', entry["command"])]
        source = _same_path(os.path.join(entry["directory"], entry["file"]))
        kept = []
        skip_next = False
        for word in words:
            if skip_next:
                skip_next = False
            elif word in WITH_VALUE:
                skip_next = True
            elif word not in WITHOUT_VALUE and _same_path(os.path.join(entry["directory"], word)) != source:
                kept.append(word)
        commands.setdefault(source, []).append((kept, entry["directory"]))
    return commands


def compile_error(text, source, commands):
    """-> 第一個錯誤，編得過是 None。程式從 stdin 送進去；-iquote 讓 #include "x.h" 仍從原本的資料夾找起。"""
    for arguments, directory in commands:
        result = subprocess.run(
            [*arguments, "-iquote", str(source.parent), "-fsyntax-only", "-x", "c", "-"], cwd=directory,
            input=text.encode("utf-8", "surrogateescape"), capture_output=True, check=False)
        if result.returncode != 0:
            lines = result.stderr.decode("utf-8", "replace").splitlines()
            errors = [line for line in lines if "error" in line]
            return (errors or lines[-1:] or [f"結束碼 {result.returncode}"])[0]
    return None


def check(repo, base):
    """-> (編得過的數量, 編不過的清單, 沒檢查的清單)。"""
    mutants = changed_mutants(repo, base, ("file", "find", "replace"))
    if not mutants:
        return 0, [], []

    commands = compile_commands(repo)
    texts = {}
    bad = []
    skipped = []
    jobs = []
    for mutant in mutants:
        source = repo / mutant["file"]
        key = _same_path(source)
        if key not in commands:
            skipped.append(f"{mutant['id']}: 沒檢查，主機測試沒有直接編譯 {mutant['file']}")
            continue
        if key not in texts:
            texts[key] = source.read_text(encoding="utf-8", errors="surrogateescape")
        hits = texts[key].count(mutant["find"])
        if hits != 1:
            bad.append(f"{mutant['id']}: find 在 {mutant['file']} 出現 {hits} 處，要剛好 1 處")
            continue
        jobs.append((mutant["id"], texts[key].replace(mutant["find"], mutant["replace"]), source, commands[key]))

    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        # 先編沒有改壞的原始檔：它編不過時，錯在編譯指令或正式程式，不能算在 mutant 頭上
        keys = list(texts)
        originals = pool.map(lambda key: compile_error(texts[key], Path(key), commands[key]), keys)
        for key, error in zip(keys, originals):
            if error:
                raise CannotCheck(f"沒有改壞的原始檔就編不過：{key}：{error}")

        errors = list(pool.map(lambda job: compile_error(*job[1:]), jobs))
    bad += [f"{job[0]}: 編不過，{error}" for job, error in zip(jobs, errors) if error]
    return errors.count(None), bad, skipped


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--base", required=True)
    args = parser.parse_args()

    try:
        passed, bad, skipped = check(args.repo.resolve(), args.base)
    except CannotCheck as reason:
        print(f"沒檢查：{reason}")
        return 2
    for line in bad + skipped:
        print(line)
    print(f"新增或改過的 mutant：編過 {passed} 個，編不過 {len(bad)} 個，沒檢查 {len(skipped)} 個")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
