# coding-rules 的 hook

## Edit／Write 之後

用 Edit／Write 改 `.c`／`.h` 之後，`hooks/check_after_edit.py` 會檢查這次新加入的禁用函式；專案有 `.clang-format` 時，也會排版這次改動的行（`.clang-format-ignore` 列出的檔案不排）。repo 有 `tools/test/mutants/` 時，也檢查指向這個檔的 mutant，`find` 是否仍剛好對到一處（紅綠中途的提示，改完再處理）。hook 回報問題時依訊息修正，不用關閉檢查的方式繞過；hook 排版過的檔案，再修改前以檔案目前的內容為準。

## commit／push 之前

repo 根目錄有 `.coding-rules.json` 時，`git commit`、`git push` 前的 hook（`githooks/`，執行 `tools/check_changes.py`）會檢查它列出的韌體目錄裡改動的行：禁用函式、skill 有採用的 MISRA 規則（cppcheck＋MISRA addon），以及 cppcheck 的 error／warning。

- repo 有 `tools/ci/check_changes.py`（ci-common 發布的副本）時，commit、push、手動 `working-tree` 都改用副本檢查；沒有副本的 repo（例如 S32K 專案）用本機這一份。本機這一份要和 ci-common `toolkit/checks/check_changes.py` 相同，要改檢查邏輯時先改 ci-common 再複製過來，`tools/test_check_changes.py` 比對兩份
- 只改空白（縮排、行內空格）的舊行不算改動的行；斷行或併行（例如把大括號移到下一行）仍然算
- 檢查讀的是工作目錄的檔案：要檢查的檔案還有沒 `git add`（commit 時）或沒 commit（push 時）的修改時也會擋下，先 add、commit 或 `git stash` 再重新執行
- 被擋下時依訊息修正後重新執行，不用 `--no-verify` 略過（使用者明確要求時除外）；確實需要例外時，依 [deviations.md](../coding-rules-production/deviations.md) 在那一行的上一行加 `// cppcheck-suppress <規則 ID>` 並寫明理由
- `.coding-rules.json` 另有 `test_dirs`（測試程式的目錄，glob，相對於 repo 根目錄）：Edit／Write 前的 hook 靠它判斷要載入 `coding-rules-production` 或 `coding-rules-test`，缺少時會擋下並要求先問使用者；commit 前的 MISRA 檢查只看 `cppcheck_projects` 的 `project_dir` 底下的檔案
- 新的 repo 要啟用：放 `.coding-rules.json`，再執行 `git config core.hooksPath ~/.claude/skills/coding-rules/githooks`
- 同一個資料夾的 `commit-msg` 會轉呼叫 repo 的 `tools/ci/hooks/commit-msg`（ci-common 的副本，檢查 Conventional Commits），repo 沒有這個檔案時直接通過。git 只認一個 hooksPath，所以 commit 訊息檢查也接在這裡，檢查邏輯只留 ci-common 那一份
