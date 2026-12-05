"""PreToolUse hook（matcher Skill）：fw-reviewer 呼叫 code-review 前，確認它會在要審的 repo 執行。

code-review 審的是 subagent 目前所在資料夾（cwd）的 git，不是 prompt 寫的 repo。
subagent 的 cwd 固定是對話開啟的資料夾，要審別的 repo 時兩者不同：
code-review 審到別的 repo，或根本找不到 commit，回報看起來正常卻沒審到要審的
（errors-once：repo 99. ci-common 2026-12-04 !31、2026-12-05 補審，同一個錯誤出現兩次，
上次的 checklist 層方案沒擋住，所以改成 hook）。

規則：
  - 只管 agent_type 是 fw-reviewer、呼叫 skill code-review 的情況，其他一律放行
  - args 必須有 repo=<要審的 repo 的絕對路徑>；路徑含空白時加引號。沒加引號時，取到字串結尾
    （repo= 放在最後），repo= 後面還有別的參數且路徑不含空白時，取第一個空白前的那一段（#36）
  - 該路徑要等於 cwd 的 git 根目錄；不同或沒寫就擋下（結束碼 2），訊息說明改成逐行審 diff，
    並在回報的「沒有審到的部分」寫 code-review 未跑與原因
hook 本身出錯時放行：這個檢查只是擋下已知的錯，不能因為 hook 壞了讓審查做不了。
"""
import json
import os
import re
import subprocess
import sys

REVIEWER = "fw-reviewer"
SKILL_NAME = "code-review"
# 加引號：取引號內的整段。沒加引號：取到字串結尾（路徑含空白時 repo= 要放在最後），
# 另外也試到第一個空白的那一段（repo= 後面還有別的參數、路徑不含空白時）。
REPO_ARG = re.compile(r"""\brepo=("[^"]+"|'[^']+'|.+)""", re.DOTALL)


def normalize(path):
    return os.path.normcase(os.path.abspath(path.strip().strip("\"'"))).rstrip("\\/")


def git_toplevel(cwd):
    done = subprocess.run(
        ["git", "-C", cwd, "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, encoding="utf-8",
    )
    if done.returncode != 0:
        return None
    return done.stdout.strip()


def is_code_review(tool_input):
    skill = str(tool_input.get("skill", ""))
    return skill == SKILL_NAME or skill.endswith(":" + SKILL_NAME)


def decide(hook_input, toplevel_of=git_toplevel):
    """-> 擋下的訊息，放行時回 None。"""
    if hook_input.get("tool_name") != "Skill" or hook_input.get("agent_type") != REVIEWER:
        return None
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict) or not is_code_review(tool_input):
        return None
    match = REPO_ARG.search(str(tool_input.get("args", "")))
    if match is None:
        return (
            "code-review 的參數沒有 repo=<要審的 repo 的絕對路徑>。"
            "它審的是目前資料夾的 git，不是 prompt 寫的 repo；"
            "請在參數加上 repo=<路徑>，路徑含空白時加引號"
            "（例如 `high 6f1e71c..HEAD repo=\"D:/01. Project/xxx\"`），"
            "hook 會核對它等於目前資料夾的 git 根目錄。"
        )
    wanted = match.group(1).strip()
    cwd = hook_input.get("cwd")
    toplevel = toplevel_of(cwd) if isinstance(cwd, str) else None
    # 沒加引號時 wanted 是到字串結尾的整段；repo= 後面還有別的參數時，第一個空白前的那一段才是路徑
    candidates = [wanted]
    if wanted and wanted[0] not in "\"'":
        candidates.append(wanted.split()[0])
    if toplevel is not None and any(normalize(toplevel) == normalize(c) for c in candidates):
        return None
    return (
        f"code-review 會在 {toplevel or cwd}（目前資料夾）執行，不是要審的 repo {wanted.strip(chr(34) + chr(39))}。"
        "subagent 的資料夾不能切換，所以這次不呼叫 code-review：改用 "
        "`git -C <repo> diff <範圍>` 逐行審，並在回報「沒有審到的部分」寫"
        "「code-review 未跑：目前資料夾不是要審的 repo」，不寫成已審。"
    )


def main():
    try:
        hook_input = json.load(sys.stdin)
        message = decide(hook_input)
    except Exception:
        return 0
    if message is None:
        return 0
    print(message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
