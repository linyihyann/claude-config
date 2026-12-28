"""列出這條分支新增或改過的 mutant 裡，kills 點名了、卻從沒跑過被改那一行的測試。

    python check_mutant_kills.py <repo 或 worktree 的路徑> --base <目標分支，例如 origin/main>

只讀 mutate.py --reach 存好的 coverage map，數秒完成；map 不能用時寫「沒檢查」，不重建（重建要數分鐘到約一小時）。
列出的是候選，不是判定：replace 把程式搬到分支外面、或加上 else if 時，沒跑過原本那一行的測試也可能抓得到。
結束碼：0 沒有候選；1 有候選；2 沒檢查。
"""
import argparse
import inspect
import sys
from pathlib import Path

# 要在匯入 mutate 之前設：engine 底下多出 __pycache__ 會讓存好的 map 失效（firmware-workflow #52）
sys.dont_write_bytecode = True

from check_mutant_build import CannotCheck, changed_mutants  # noqa: E402

NEEDED = ("reach_inputs", "read_reach_map", "expand_kills", "tests_reaching")


def load_engine(repo):
    sys.path.insert(0, str(repo / "tools" / "test" / "engine"))
    try:
        import mutate  # pylint: disable=import-outside-toplevel
    except (ImportError, SystemExit) as error:
        raise CannotCheck(f"載入不了 {repo} 的 mutate.py：{error}") from error
    if not all(hasattr(mutate, name) for name in NEEDED):
        raise CannotCheck("這個 repo 的 mutate.py 不會存 coverage map（ci-common v4.12.0 起才有）")
    return mutate


def map_inputs(mutate, repo):
    """較新的引擎要帶 repo 根目錄，還沒同步的分支（例如 LoRa_Security）不帶參數。"""
    if inspect.signature(mutate.reach_inputs).parameters:
        return mutate.reach_inputs(str(repo))
    return mutate.reach_inputs()


def check(repo, base):
    """-> (檢查的數量, 候選清單, 判斷不了的清單)。"""
    selected = changed_mutants(repo, base, ("file", "find", "replace", "kills"))
    mutate = load_engine(repo)
    stored = mutate.read_reach_map(map_inputs(mutate, repo))
    if stored is None:
        raise CannotCheck("沒有可用的 coverage map（沒跑過 --reach，或之後改了程式、測試、CMake）")
    names, coverage = stored

    candidates = []
    unsure = []
    for mutant in selected:
        text = (repo / mutant["file"]).read_text(encoding="utf-8", errors="replace")
        undecided, reached = mutate.tests_reaching(mutant, text, coverage, names)
        if undecided is not None:
            unsure.append(f"{mutant['id']}: 判斷不了（{undecided}）")
            continue
        missed = [name for name in mutate.expand_kills(mutant["kills"], names) if name not in reached]
        unreadable = [name for name in missed if name in coverage["unreadable"]]
        never_ran = [name for name in missed if name not in coverage["unreadable"]]
        if never_ran:
            candidates.append(f"{mutant['id']}: {', '.join(never_ran)}")
        if unreadable:
            unsure.append(f"{mutant['id']}: 判斷不了（讀不到覆蓋率）：{', '.join(unreadable)}")
    return len(selected), candidates, unsure


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--base", required=True)
    args = parser.parse_args()

    try:
        count, candidates, unsure = check(args.repo.resolve(), args.base)
    except CannotCheck as reason:
        print(f"沒檢查：{reason}")
        return 2
    for line in candidates + unsure:
        print(line)
    print(f"檢查 {count} 個 mutant，有候選的 {len(candidates)} 個，判斷不了 {len(unsure)} 項")
    return 1 if candidates else 0


if __name__ == "__main__":
    sys.exit(main())
