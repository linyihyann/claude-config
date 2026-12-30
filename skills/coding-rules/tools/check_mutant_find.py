"""檢查 mutant 目錄每個 mutant 的 find 在正式程式裡剛好出現一次；不用建置，數秒完成。

    python check_mutant_find.py <repo 或 worktree 的路徑>

`mutate.py --coverage` 也做這個檢查，但要先建置測試才有名單。寫錯的 find 在存檔後就能看出來，
所以 hooks/check_after_edit.py 在 Edit／Write 改 tools/test/mutants/*.json 之後呼叫這支程式，
改 .c／.h 之後也檢查指向那個檔的 mutant；用 python 腳本改檔時 hook 看不到，改完自己執行一次。
結束碼：0 沒有問題；1 有問題（逐行列出）；2 找不到 mutant 目錄。
"""
import json
import sys
from pathlib import Path

CATALOG = Path("tools", "test", "mutants")


def is_catalog_file(path):
    return path.suffix.lower() == ".json" and path.parent.parts[-len(CATALOG.parts):] == CATALOG.parts


def find_problem(mutant_id, source, hits):
    return f"{mutant_id}: find 在 {source} 出現 {hits} 處，要剛好 1 處"


def mutants_of(catalog_file):
    # 讀不出的目錄檔回空清單：改正式程式時不回報它，改那個 json 時 problems_in 會回報
    try:
        return json.loads(catalog_file.read_text(encoding="utf-8"))["mutants"]
    except (ValueError, KeyError, TypeError):
        return []


def problems_for_source(repo, source):
    """-> 指向 source（相對 repo 的路徑）、find 沒有剛好出現一次的 mutant。"""
    text = (repo / source).read_text(encoding="utf-8", errors="replace")
    problems = []
    for catalog_file in sorted((repo / CATALOG).glob("*.json")):
        for mutant in mutants_of(catalog_file):
            if mutant.get("file") != source or not mutant.get("find"):
                continue

            hits = text.count(mutant["find"])
            if hits != 1:
                problems.append(find_problem(mutant.get("id", "<沒有 id>"), source, hits))
    return problems


def problems_in(repo, catalog_files):
    """-> (mutant 數, 問題清單)。"""
    problems = []
    sources = {}
    origins = {}
    count = 0
    for catalog_file in catalog_files:
        try:
            # utf-8 文字模式：換行一律是 LF，和 mutate.py 比對 find 的讀法相同
            mutants = json.loads(catalog_file.read_text(encoding="utf-8"))["mutants"]
        except (ValueError, KeyError, TypeError) as error:
            problems.append(f"{catalog_file.name}: 讀不出 mutants（{error}）")
            continue

        for mutant in mutants:
            count += 1
            mutant_id = mutant.get("id", "<沒有 id>")
            if mutant_id in origins:
                problems.append(f"{mutant_id}: id 重複，在 {origins[mutant_id]} 和 {catalog_file.name}")
            origins[mutant_id] = catalog_file.name
            if "file" not in mutant or not mutant.get("find"):
                problems.append(f"{mutant_id}: 缺 file 或 find")
                continue

            source = mutant["file"]
            if source not in sources:
                path = repo / source
                sources[source] = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
            if sources[source] is None:
                problems.append(f"{mutant_id}: 沒有這個檔案：{source}")
                continue

            hits = sources[source].count(mutant["find"])
            if hits != 1:
                problems.append(find_problem(mutant_id, source, hits))
            if mutant.get("replace") == mutant["find"]:
                problems.append(f"{mutant_id}: replace 和 find 相同")
    return count, problems


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 2:
        print(__doc__)
        return 2
    repo = Path(argv[1])
    catalog_files = sorted((repo / CATALOG).glob("*.json"))
    if not catalog_files:
        print(f"{repo / CATALOG} 沒有 .json")
        return 2

    count, problems = problems_in(repo, catalog_files)
    print("\n".join(problems) if problems else f"{count} 個 mutant 的 find 都剛好對到 1 處")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
