---
name: open-mr
description: 開 MR 的最後一步：用腳本檢查 rules/auto-commit-push-mr.md「PR 的時機」能機械判斷的項目（審查之後沒改過程式、前置檢查每項都有輸出且之後沒改過程式、描述沒有範本佔位與 Claude／AI 字眼、工作樹乾淨），全部沒有 FAIL 才 push 並開 MR。Use whenever Claude is about to open a merge request (commit 都做完、描述寫好之後)，也用在補審後更新 MR 描述前先檢查。
---

# 開 MR

規則文字（`auto-commit-push-mr.md` 的「PR 的時機」）會被漏掉：2026-11-19 漏更新校驗碼表、「輸出之後又改了程式沒重跑」是 `ci-fix` 的 `skipped-step`。能機械判斷的項目交給腳本（`errors-once.md`：忘了執行優先用腳本）；腳本只確認「紀錄有寫、審查之後沒改過程式」，不判斷內容對不對。

## 順序

1. 工作做完、commit 都已提交，`fw-reviewer` 的審查紀錄對到最後的程式（改到 `.c`／`.h` 時）
2. 在 scratchpad 寫 MR 描述檔：`改動說明`、`Evidence`、`Merge Danger`，改到 `.c`／`.h` 再接審查紀錄。格式照 `pr` skill 的「韌體專案的補充」與 `fw-review/mr-template.md`
3. repo 有前置檢查清單時（位置與查找順序見 `auto-commit-push-mr.md` 的「PR 的時機」，`open_mr.py` 照同一個順序找）：每項實際執行，輸出的摘要行寫進 Evidence（指令原文放在輸出前面），並在 Evidence 寫一行 `前置檢查執行於：`<短 SHA>``，SHA 是跑檢查時的 HEAD；之後只能再改 `.md`，改了別的檔就要重跑、更新這個 SHA
4. 只檢查：`python D:/claude-config/skills/open-mr/open_mr.py check --target <目標分支> --body <描述檔>`
5. 沒有 FAIL 才開：`python D:/claude-config/skills/open-mr/open_mr.py create --target <目標分支> --body <描述檔> --title "<標題>"`（ci-common 加 `--project 130`）。它會再檢查一次、`git push -u origin <分支>`、用 `glab api` 開 MR，印出 `{"iid", "web_url"}`。不設定自動合併
6. 開出後照 `ci-fix` 監看（`hooks/remind_ci_fix.py` 會提醒）；腳本最後一行「通過後：」是起點記錄的依據：寫「不合併」時 `ci-fix` 通過後只回報

## 檢查項目

| 結果 | 項目 |
|---|---|
| FAIL | 目前在 `main`、`master`、`AB_Bank`、`LoRa_Collision`、`LoRa_Security`、`Auto_Update`、目標分支或 detached HEAD；沒有 commit |
| FAIL | commit 訊息或 MR 描述含 `Claude`、`Anthropic`、`AI`（使用者 2026-11-10 要求） |
| FAIL | 描述缺 `## 改動說明`、`## Evidence`、`## Merge Danger`；或留著 `mr-template.md`、repo 範本的佔位文字（例如 `<完整 SHA>`） |
| FAIL | 改到 `.c`／`.h`：沒有審查紀錄；「審查到的 commit」不是 40 碼、不是 HEAD 的祖先，或之後改了註解與 `.md` 以外的內容（`.c`／`.h` 去掉註解後比對；新增、刪除檔案與動到 `cppcheck-suppress` 註解都算改到）；「必須修正」的處理或防止再犯沒填、寫「未處理」；「建議修正」的處理不是「另開 #N」「已修正」「不修：原因」 |
| FAIL | `--project 130`（ci-common，沒有 issue）：描述寫 `Closes #N`，沒帶專案前綴；要寫 `Closes ci/firmware-workflow#N`，否則合併後 GitLab 不會關 issue（ci-common !91，2026-12-05） |
| FAIL | 有決定不修而且沒寫「另開 #N」的必須修正、或需人工對照手冊的項目，Merge Danger 卻沒寫「不合併」的原因（處理欄寫「不修：<原因>，另開 #N」的必須修正，剩下的工作已有 issue 追蹤，不擋合併） |
| FAIL | repo 有 `pr-checklist.md`：適用的項目（「每個 MR」；「改 `.c`／`.h`」且這個分支有改；「改路徑 …」且這個分支改到列出的路徑，只改 `.md` 不算）在 Evidence 沒有指令與輸出；Evidence 缺 `前置檢查執行於`，或那個 SHA 之後又改了非 `.md` 的檔 |
| FAIL | 找得到 `pr-checklist.md`，卻讀到 0 項（例如寫成編號清單） |
| WARN | 前置檢查寫「未跑」（確認原因寫了、本機真的跑不了）；追蹤中的檔案有未 commit 的改動；改到 `.c`／`.h` 沒有 `Closes #N`；`git fetch` 失敗 |
| INFO | 未追蹤的檔案（不是這次工作的，在回覆說明）；條件寫「新增或改測試、mutant」這類腳本判斷不了的項目；repo 沒有清單 |

WARN 與 INFO 不擋開 MR，但要讀、寫進回覆。FAIL 修好再跑，不改檢查、不改腳本讓它過。

## 清單格式

腳本只讀表格，一列一個指令；需要多說明的（完成條件、原因）寫在表格下面：

| 欄 | 寫法 |
|---|---|
| 檢查 | 名稱。下面有編號說明時以編號開頭（`4 Host tests`） |
| 指令 | 用反引號包住，只讀第一段反引號；指令裡的 `\|` 寫成 `\\|`。沒有指令、要人寫結果的項目放固定的名稱 |
| 什麼時候跑 | `每個 MR`；`改 `.c`／`.h``；`改路徑 …`，後面列反引號的 `資料夾/`、`檔案`、`*.c` 這類副檔名，或 `*`（任何非 `.md` 的改動） |

Evidence 裡的指令要和表格一字不差。`host-test` 不會因為貼了 `host-test-coverage` 就算有跑。

## 限制

- 審查之後只改註解時不用補審，註解寫得對不對沒有人再看：由主對話對照程式確認。前置檢查不受影響，改了 `.c`／`.h` 的註解仍要重跑
- 看不出測試有沒有真的通過、輸出是不是真的貼自這次執行：對照 subagent 回報的實際輸出（`auto-commit-push-mr.md`）
- 「沒有審到的部分」有要在硬體上確認的驗收條件時，通過後也不合併：腳本看不出來，由主對話判斷
- 開 MR 前查記憶有沒有要寫進這個 repo 下一個 MR 的事項：腳本只在沒有 `Closes #N` 時提醒
- 已經有 MR 的分支：`create` 會在開 MR 時失敗（分支已 push）；改用 `check` 確認，再照 `fw-review/after-review.md` 第 8 步更新描述
- `git fetch origin <目標分支>` 會更新 `origin/<目標分支>`，是腳本唯一改到本機 git 的地方（`check` 也會做，用來比對 commit 範圍）
