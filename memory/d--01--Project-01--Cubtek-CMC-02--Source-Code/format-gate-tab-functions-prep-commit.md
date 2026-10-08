---
name: format-gate-tab-functions-prep-commit
description: "在 tab 縮排的舊函式（production.c、radar.c…）插 #if 區塊，格式檢查（checks.py format）會不通過；解法是先開一個純重排的 prep commit，用 git plumbing 從 scratch 暫存"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 2e852a81-a844-4ef2-8618-815d0d7ca423
  modified: 2026-09-21T01:55:56.781Z
---

在 tab 縮排的舊函式裡插一段空格縮排的程式碼（含 `#if…#endif` 區塊）一定過不了 `checks.py format --base`：
clang-format 會把「`#endif` 到下一行 tab 縮排」的空白當成一個 replacement，位置落在你的 `#endif` 行尾，
所以算在你頭上；補一行改下一行又會拉到再下一行，不收斂（DEVELOPMENT.md 有寫）。

**Why:** 2026-09-21 在 `production.c` 的 `sub_C_prodct_line_mode()` 踩到，試了三輪才放棄硬修。

**How to apply:**
1. 先開一個 `refactor(<scope>): …整支重排成 clang-format 風格` 的 prep commit，只重排那支函式
   （`clang-format -i --lines=<起>:<迄>` 對 `git show origin/master:<file>` 的副本做）。
2. 不要動工作樹：`git hash-object -w <scratch 副本>` + `git update-index --cacheinfo 100644,<hash>,<path>`
   把 blob 直接放進 index，commit 完工作樹還是完整的功能版本；`mutants.json` 若有錨點含縮排，
   同一個 prep commit 一起改（也用 blob）。
3. 功能改動再另外 commit。
4. 進產線／休眠那種只需要「K 燈關掉」的地方，能靠既有呼叫（`Lamp_cfg(LAMP_ALL)` 會清 PWM enable）
   就別插新行。
5. commit-msg 的 subject 上限是 **72 個顯示欄**，中文算 2 欄，帶括號的長中文描述很容易超。
