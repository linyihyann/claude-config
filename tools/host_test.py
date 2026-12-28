#!/usr/bin/env python3
"""主機端測試的入口：給測試檔名就好，自己找目錄、建置、選測試、分批、存輸出、檢查 REQUIREMENT。

    python D:/claude-config/tools/host_test.py [--repo <路徑>] test_lora_link      這個檔案的全部測試
    python D:/claude-config/tools/host_test.py [--repo <路徑>] --red test_lora_link 確認新增的測試是紅的
    python D:/claude-config/tools/host_test.py [--repo <路徑>] --all               全部測試
    python D:/claude-config/tools/host_test.py [--repo <路徑>] --build-only        只建置，不跑測試

- 檔名可以寫 test_lora_link、lora_link 或路徑；CTest 以函式名稱登記，這裡從建好的執行檔取得名稱
- --red：和 HEAD（--base 可改）比，新增或改過的測試都要失敗，有一支通過就回 1。本來就該通過的
  用 --green <名稱> 寫明；沒改過的測試失敗也回 1。編譯錯誤不算紅，回 2
- --all：subagent 的前景指令滿 180 秒會被轉到背景，所以跑到 BUDGET_S 就停、回 3；再執行一次同樣的
  指令會接著跑剩下的。執行檔重新建置過的，之前的結果作廢重跑。--build-only 也分批，同樣回 3
- --build-only：不給檔名時建全部測試檔（確認沒有別的測試檔編不過或連結不到），給檔名時只建那幾個
- 同一個工作樹同時只能有一個在跑（建置會互相覆蓋）
- 完整輸出在 tools/test/out/host_test.log，畫面只印摘要與失敗的項目

結束碼：0 通過；1 測試失敗或不是紅；2 用法或建置錯誤；3 還沒跑完，再執行一次。
只跑正常建置；覆蓋率（crap.py）要用 -j1，照 pr-checklist 執行。
"""
import argparse
import contextlib
import json
import msvcrt
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

PRESET = "host-test"
# 180 秒會被轉到背景（Claude Code 的限制，沒有設定可調）。最後一批可能比估計久，controller 實測超出 13 秒，留 50 秒
BUDGET_S = 130
CHUNK_TESTS = 300
BUILD_CHUNK_TARGETS = 4
# 測試各自一個行程、用虛擬時鐘，可以同時跑；用一半的核心，D182 同時是 CI runner
JOBS = max(1, (os.cpu_count() or 2) // 2)
# 只用來讓無限迴圈的測試停下來，不是效能標準
TEST_TIMEOUT_S = 60
MAX_LISTED = 30
STILL_BUILDING = "還沒建置完，再執行一次同樣的指令接著做"
TEST_FUNCTION = re.compile(r"^[ \t]*void[ \t]+(test_\w+)[ \t]*\(", re.MULTILINE)
TEST_BODY = re.compile(r"^void[ \t]+(test_\w+)[ \t]*\(.*?^\}", re.MULTILINE | re.DOTALL)
REGISTERED = re.compile(r"^add_test\((\w+) ", re.MULTILINE)
BUILD_ERROR = re.compile(r"error:|error \d|undefined reference|multiple definition|FAILED:|CMake Error|unknown target", re.I)
REQUIREMENT_MARK = "§"
OK, FAILED, BROKEN, UNFINISHED = 0, 1, 2, 3


class Stop(Exception):
    """不能繼續：印出訊息、回 BROKEN。"""


def run_command(argv, cwd, log):
    """-> (結束碼, 輸出)；輸出同時附加到 log。"""
    env = dict(os.environ)
    compiler = env.get("HOSTCC", "")
    if compiler:
        # MinGW 的 cc1.exe 靠 PATH 找 DLL
        env["PATH"] = os.path.dirname(compiler.replace("/", os.sep)) + os.pathsep + env["PATH"]
    result = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    output = result.stdout.decode("utf-8", errors="replace")
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(f"$ {' '.join(argv)}\n{output}\n")
    return result.returncode, output


def git(repo, *arguments):
    result = subprocess.run(["git", "-C", repo, *arguments], capture_output=True, check=False)
    return result.stdout.decode("utf-8", errors="replace") if result.returncode == 0 else None


@contextlib.contextmanager
def tree_lock(build_dir):
    """-> 有沒有拿到這個工作樹的鎖。行程結束時由系統釋放，不會留下過期的鎖。"""
    with open(os.path.join(build_dir, "host_test.lock"), "a+", encoding="utf-8") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


class Tree:
    def __init__(self, repo):
        root = git(repo, "rev-parse", "--show-toplevel")
        if root is None:
            raise Stop(f"{repo} 不在 git repo 裡")
        self.root = os.path.normpath(root.strip())
        self.test_dir = os.path.join(self.root, "tools", "test")
        if not os.path.isfile(os.path.join(self.test_dir, "CMakePresets.json")):
            raise Stop(f"{self.test_dir} 沒有 CMakePresets.json：這個 repo 沒有主機測試，或用 --repo 指到別的 repo")
        self.build_dir = os.path.join(self.test_dir, "out")
        os.makedirs(self.build_dir, exist_ok=True)
        self.log = os.path.join(self.build_dir, "host_test.log")
        self.state = os.path.join(self.build_dir, "host_test_state.json")

    def source(self, target):
        return os.path.join(self.test_dir, "tests", target + ".c")

    def all_targets(self):
        names = sorted(os.listdir(os.path.join(self.test_dir, "tests")))
        return [name[:-2] for name in names if name.startswith("test_") and name.endswith(".c")]

    def target_of(self, name):
        """test_lora_link、lora_link、tools/test/tests/test_lora_link.c -> test_lora_link"""
        stem = os.path.basename(name.replace("\\", "/")).removesuffix(".c")
        for target in (stem, "test_" + stem):
            if os.path.isfile(self.source(target)):
                return target
        raise Stop(f"tools/test/tests 沒有 {name} 的測試檔。有的是：{'、'.join(self.all_targets())}")

    def fingerprint(self, target):
        """-> 執行檔的時間與大小，還沒建出來時回 None。"""
        path = os.path.join(self.build_dir, target + ".exe")
        if not os.path.exists(path):
            return None
        status = os.stat(path)
        return [status.st_mtime_ns, status.st_size]

    def registered(self, target):
        with open(os.path.join(self.build_dir, target + "_tests.cmake"), encoding="utf-8") as handle:
            return REGISTERED.findall(handle.read())


def check_step(code, output, what, log):
    if code == 0:
        return
    lines = [line for line in output.splitlines() if BUILD_ERROR.search(line)] or output.splitlines()[-MAX_LISTED:]
    raise Stop(f"{what}失敗：\n" + "\n".join(lines[:MAX_LISTED]) + f"\n完整輸出：{log}")


def configure(tree):
    if not os.path.isfile(os.path.join(tree.build_dir, "CMakeCache.txt")):
        check_step(*run_command(["cmake", "--preset", PRESET], tree.test_dir, tree.log), "configure ", tree.log)


class Budget:
    """用上一批的時間估下一批：估計會超過 BUDGET_S 就不開始下一批。"""

    def __init__(self, started):
        self.started = started
        self.batch_started = None

    def forget_last_batch(self):
        """換一種工作時呼叫：建置批次的時間不拿來估測試批次。"""
        self.batch_started = None

    def spent_s(self):
        return time.monotonic() - self.started

    def can_start_batch(self):
        now = time.monotonic()
        is_first = self.batch_started is None
        last_s = 0.0 if is_first else now - self.batch_started
        self.batch_started = now
        return is_first or now - self.started + last_s < BUDGET_S


def build(tree, targets, budget=None):
    """-> 全部建好了沒有。分批建，一批做完才看時間：中途砍掉建置會留下寫到一半的目的檔。"""
    for start in range(0, len(targets), BUILD_CHUNK_TARGETS):
        if budget and not budget.can_start_batch():
            return False
        chunk = targets[start:start + BUILD_CHUNK_TARGETS]
        argv = ["cmake", "--build", "--preset", PRESET, "--target", *chunk]
        check_step(*run_command(argv, tree.test_dir, tree.log), "建置", tree.log)
    return True


def result_of(case):
    """-> {"failure": 失敗訊息或 None, "has_requirement": bool}"""
    output = case.findtext("system-out") or ""
    lines = output.splitlines()
    failure = None
    failure_node = case.find("failure")
    if failure_node is not None or case.get("status") in ("fail", "notrun"):
        reported = [line for line in lines if ":FAIL" in line]
        kind = failure_node.get("message", "") if failure_node is not None else "沒有執行"
        failure = reported[0] if reported else f"{kind}；最後一行：{lines[-1] if lines else '（沒有輸出）'}"
    return {"failure": failure, "has_requirement": any(line.startswith(REQUIREMENT_MARK) for line in lines)}


def run_tests(tree, names):
    """-> {測試名稱: 結果}"""
    roster = os.path.join(tree.build_dir, "host_test_names.txt")
    report = os.path.join(tree.build_dir, "host_test.xml")
    with open(roster, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(names) + "\n")
    if os.path.exists(report):
        os.remove(report)
    argv = ["ctest", "--preset", PRESET, "-j", str(JOBS), "--timeout", str(TEST_TIMEOUT_S),
            "--tests-from-file", roster, "--output-junit", report]
    output = run_command(argv, tree.test_dir, tree.log)[1]
    if not os.path.isfile(report):
        raise Stop("ctest 沒有產生報告：\n" + "\n".join(output.splitlines()[-MAX_LISTED:]))

    results = {case.get("name"): result_of(case) for case in ET.parse(report).getroot().iter("testcase")}
    missing = [name for name in names if name not in results]
    if missing:
        raise Stop(f"ctest 沒有跑到 {len(missing)} 個測試，例如 {missing[0]}。完整輸出：{tree.log}")
    return results


def load_state(tree, targets):
    """-> 上一次沒跑完的結果 {目標: {"fingerprint", "results"}}；重新建置過的不留。"""
    try:
        with open(tree.state, encoding="utf-8") as handle:
            stored = json.load(handle)
    except (OSError, ValueError):
        return {}
    return {target: part for target, part in stored.items()
            if target in targets and part["fingerprint"] == tree.fingerprint(target)}


def save_state(tree, done):
    with open(tree.state, "w", encoding="utf-8") as handle:
        json.dump(done, handle, ensure_ascii=False)


def build_only(tree, targets, started):
    if not build(tree, targets, Budget(started)):
        print(STILL_BUILDING)
        return UNFINISHED
    print(f"建置完成 {len(targets)} 個測試檔，沒有跑測試；{time.monotonic() - started:.0f} 秒；完整輸出：{tree.log}")
    return OK


def run_all(tree, targets, started):
    """-> {測試名稱: 結果}，還沒跑完時回 None。"""
    budget = Budget(started)
    before = [tree.fingerprint(target) for target in targets]
    if not build(tree, targets, budget):
        print(STILL_BUILDING)
        return None
    # 第一批測試要跑多久沒有估計值：這次建置已經用掉一半預算時，留給下一次跑
    is_rebuilt = before != [tree.fingerprint(target) for target in targets]
    if is_rebuilt and budget.spent_s() >= BUDGET_S / 2:
        print("建置完成，再執行一次同樣的指令跑測試")
        return None

    done = load_state(tree, targets)
    waiting = []
    for target in targets:
        part = done.setdefault(target, {"fingerprint": tree.fingerprint(target), "results": {}})
        waiting += [(target, name) for name in tree.registered(target) if name not in part["results"]]
    total = len(waiting) + sum(len(part["results"]) for part in done.values())

    budget.forget_last_batch()
    for start in range(0, len(waiting), CHUNK_TESTS):
        if not budget.can_start_batch():
            save_state(tree, done)
            print(f"跑了 {total - len(waiting) + start}/{total} 個（{budget.spent_s():.0f} 秒），再執行一次同樣的指令接著跑")
            return None
        chunk = waiting[start:start + CHUNK_TESTS]
        results = run_tests(tree, [name for _, name in chunk])
        for target, name in chunk:
            done[target]["results"][name] = results[name]
    if os.path.exists(tree.state):
        os.remove(tree.state)
    return {name: result for part in done.values() for name, result in part["results"].items()}


def changed_tests(tree, target, base):
    """-> 和 base 比，新增或內容改過的測試函式名稱。"""
    with open(tree.source(target), encoding="utf-8", errors="replace") as handle:
        now = {found.group(1): found.group(0) for found in TEST_BODY.finditer(handle.read())}
    old_text = (git(tree.root, "show", f"{base}:tools/test/tests/{target}.c") or "").replace("\r\n", "\n")
    old = {found.group(1): found.group(0) for found in TEST_BODY.finditer(old_text)}
    return {name for name, body in now.items() if old.get(name) != body}


def print_list(title, items):
    if items:
        print(f"{title}（{len(items)}）：")
        print("\n".join(f"  {item}" for item in items[:MAX_LISTED]))
        if len(items) > MAX_LISTED:
            print(f"  另外 {len(items) - MAX_LISTED} 個沒有列出")


def report_requirements(results):
    missing = [name for name, result in results.items() if not result["has_requirement"]]
    print_list(f"第一行不是 REQUIREMENT(\"{REQUIREMENT_MARK}<章節>: ...\")，CI 會失敗", missing)
    return not missing


def report_plain(results):
    failures = [f"{name}\n    {result['failure']}" for name, result in results.items() if result["failure"]]
    print(f"測試 {len(results)}，通過 {len(results) - len(failures)}，失敗 {len(failures)}")
    print_list("失敗", failures)
    return not failures


def report_red(results, fresh, declared_green):
    unknown = sorted(set(declared_green) - fresh)
    if unknown:
        raise Stop(f"--green 的 {'、'.join(unknown)} 不是新增或改過的測試")
    red = [name for name in results if name in fresh and results[name]["failure"]]
    passed = [name for name in results if name in fresh and not results[name]["failure"]]
    not_red = [name for name in passed if name not in declared_green]
    broken = [name for name in results if name not in fresh and results[name]["failure"]]

    print(f"新增或改過 {len(fresh)}：紅 {len(red)}，通過 {len(passed)}；沒改過的 {len(results) - len(fresh)} 個，"
          f"失敗 {len(broken)}")
    print_list("紅（確認訊息說的是功能還沒做）", [f"{name}\n    {results[name]['failure']}" for name in red])
    print_list("本來就會通過（--green）", [name for name in passed if name in declared_green])
    for name in not_red:
        print(f"不是紅：{name} 在現行程式下就通過，改到會失敗，或確定該通過時加 --green {name}")
    print_list("既有測試失敗", [f"{name}\n    {results[name]['failure']}" for name in broken])
    return not not_red and not broken


def run(args, started):
    tree = Tree(args.repo)
    if args.build_only and (args.all or args.red):
        raise Stop("--build-only 不跑測試，不能和 --all、--red 一起用；不給檔名就是建全部")
    if not args.build_only and (bool(args.files) == args.all or (args.red and args.all)):
        raise Stop("給一個以上的測試檔名，或只用 --all（--red 要給檔名）")
    targets = tree.all_targets() if not args.files else list(dict.fromkeys(tree.target_of(name) for name in args.files))

    with tree_lock(tree.build_dir) as is_free:
        if not is_free:
            raise Stop(f"{tree.root} 的主機測試正在執行，等它結束再跑")
        open(tree.log, "w", encoding="utf-8").close()
        configure(tree)
        if args.build_only:
            return build_only(tree, targets, started)
        if args.all:
            results = run_all(tree, targets, started)
            if results is None:
                return UNFINISHED
        else:
            build(tree, targets)
            results = run_tests(tree, [name for target in targets for name in tree.registered(target)])

    if args.red:
        fresh = set().union(*(changed_tests(tree, target, args.base) for target in targets)) & set(results)
        if not fresh:
            raise Stop(f"和 {args.base} 比，這些檔案沒有新增或改過的測試")
        is_ok = report_red(results, fresh, args.green)
    else:
        is_ok = report_plain(results)
    has_marks = report_requirements(results)
    print(f"{time.monotonic() - started:.0f} 秒；完整輸出：{tree.log}")
    return OK if is_ok and has_marks else FAILED


def main(argv=None):
    started = time.monotonic()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", help="測試檔名，例如 test_lora_link")
    parser.add_argument("--repo", default=".", help="repo 或 worktree 裡的任何路徑，預設目前的資料夾")
    parser.add_argument("--all", action="store_true", help="全部測試；回 3 時再執行一次")
    parser.add_argument("--build-only", action="store_true", help="只建置；不給檔名就是全部，回 3 時再執行一次")
    parser.add_argument("--red", action="store_true", help="確認新增或改過的測試都失敗")
    parser.add_argument("--base", default="HEAD", help="--red 比較的版本")
    parser.add_argument("--green", action="append", default=[], metavar="測試名稱", help="--red 時本來就該通過的，可重複")
    try:
        return run(parser.parse_args(argv), started)
    except Stop as stop:
        print(stop)
        return BROKEN


if __name__ == "__main__":
    sys.exit(main())
