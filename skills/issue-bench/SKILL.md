---
name: issue-bench
description: 把只剩實測的 issue（label 有 bench）排成一場台架測試：備份、燒錄、逐張測、還原，結果寫回 issue，通過的合併 MR 或關閉。
disable-model-invocation: true
argument-hint: <repo> <P1-P4> | <repo> #N …
---

# Issue Bench

輸入：`/issue-bench <repo> <P1～P4>`（例如 `/issue-bench bootloader P1`），或 `/issue-bench <repo> #N #M …`。`<repo>` 的寫法與路徑見 `D:\claude-config\references\issue-repos.md`。缺 repo 或缺 P 時問使用者，不猜。目標：每張 issue 的驗收條件都有實機紀錄，板子回到測試前的內容。

主對話的 model／effort 見 `rules/dev-workflow.md` 的表，不一樣時先停下來請使用者切。

一**場**：從備份到還原，接線不變的一段測試。每場一個資料夾 `D:\handoff\bench\<repo>-<YYYYMMDD>-<slug>\`，放備份、映像與 `session.md`；測試報告與原始 log 放 `D:\04. Test Report\`（見 `rules/hil-tests.md`）。備份含 broker 帳密的韌體，所以只放這裡，不進 repo、不附到 GitLab。

## 0. 有沒有沒還原的場

讀 `D:\handoff\bench\*\session.md`，找出 `還原：` 不是「完成」的。有的話先告知使用者，從第 5 步接手把板子還原，再開新的場。

## 1. 取 issue、決定受測版本

讀 `D:\claude-config\references\glab.md`，用 `glab api` 逐頁取開著、有 `bench` 的 issue，讀內文與留言。指定 P 時取有那個 P label 的；有 `bench` 但沒有 P label 的列出編號，回報要先跑 `/issue-triage`。取到的 issue 在等 MR 時，同一個 MR 描述 `Closes` 的其他 `bench` issue 不論 P 一起取（全部通過才能合併），在計畫裡標明。每張的目標分支看它的分支 label；`## Blocked by` 還有 issue 沒關的略過。每張屬於其中一種：

- **等 MR**：有開著的 MR 在描述寫 `Closes #N`。受測版本是 MR 的 head。`origin/<目標分支>` 不是它的祖先時，先照 `ci-fix` 第 6 步把目標分支合進來、等 pipeline 通過，再用新的 head；順序反過來的話，合併的就不是測過的那一版
- **只要實測**：沒有 MR。受測版本是 `origin/<目標分支>` 的 HEAD

做完的條件：每張 issue 都有受測版本的完整 SHA，或在略過清單並有原因。

## 2. 測試計畫

接線與受測映像相同的排同一場。先讀 `D:\handoff\lora-security-bootloader-bench\README.md` 的「工具與環境」「要注意」，和 repo 內現成的台架工具（例如 `tools/board_test/`），優先用現成的。每條要實機的驗收條件都做成 HIL 測試，做不成的照 `rules/hil-tests.md` 處理。

在回覆列出，每場一段：

- 接線：每支 ST-LINK 的 SN 要接哪塊板、電源、傳輸器等其他設備
- 要燒的映像與 SHA、會寫到的板子
- 每條驗收條件一列：做法（指令）、預期結果與出處、使用者要動手的步驟。預期結果取自 issue 或規格；沒寫的列成題目請使用者決定
- 每條怎麼分出「真的通過」和「看起來通過」：受測功能沒作用時，這個做法會看到什麼不同的結果
- 估計時間，有依據才寫

使用者確認後才碰板子。這次確認包含計畫列出的燒錄與還原；計畫外的寫入另外問。

做完的條件：每條要實機的驗收條件都在表上，使用者已確認。

## 3. 建置、認板、備份

第 3～5 步交 `bench-runner` 執行（`rules/hil-tests.md`），prompt 照它的定義給；它回報需要使用者動手時，主對話問完再用 SendMessage 接著叫它。交 `bench-log-analyst` 與寫回 issue 仍由主對話做。

1. 在受測 SHA 的 worktree 建置，照 `rules/bench-flash-verification.md` 檢查建置檔與映像
2. `ListAgents` 確認沒有其他對話正在用這幾支探針
3. 每支探針用 `sn=` 指定，重讀 product 與 UID，和計畫的板子相同才往下；接線常換，舊紀錄的 SN 對應不能用。不同就停下來請使用者看接線
4. 備份整顆 flash 與 option bytes，記下 sha256；再讀一次比對，兩份相同才算有備份
5. 寫 `session.md`：日期、issue、受測 SHA、每塊板的 SN／UID／product、備份檔與 sha256、`還原：未完成`

做完的條件：要寫入的每塊板都有核對過的備份，而且 `session.md` 已寫好。

## 4. 燒錄、測試

燒錄後讀回逐 byte 比對，不符 0 筆才開始測。照計畫逐條做，報告與原始輸出存到 `D:\04. Test Report\`。

- 需要使用者動手時，一次只給一個動作，寫明做完會看到什麼，等回覆再繼續
- 時間、比率這類數值，先用 `measurement-check` 確認再當作通過
- 腳本遇到第一個 FAIL、逾時、連不上就結束。停下回報現象與原因，不重試。原因是接線或工具而且已排除時，使用者同意後重測那一條
- 結果和預期不同時，先排除燒錯版本，再判定是程式的問題。台架上不改程式
- 沒過、沒跑成或結果和預期不同時，一律交 `bench-log-analyst`（唯讀，不碰板子）；pytest 跑的由 hook `check_board_test_analysis.py` 檢查，其他腳本跑的要自己記得。prompt 寫：報告資料夾與 log 的完整路徑、預期結果與依據、受測 SHA 與映像 sha256、相關程式的路徑、有的話附上通過那次的 log；不寫主對話猜的原因。它回報的證據由主對話對照原文確認過，才寫進 issue

其他 issue 不受這個問題影響時，問使用者要繼續測還是結束這一場。

做完的條件：每條驗收條件都是「通過」「沒過」或「沒測到＋原因」，前兩種有原始輸出。

## 5. 還原

不管測試結果如何都要做。唯一可以先等的情況：沒過的原因要靠板子現在的狀態才查得出來，這時問使用者。

寫回第 3 步的備份與 option bytes，讀回比對，確認 app 跑得起來，關掉自己開的 gdb／gdbserver。再把 `session.md` 改成 `還原：完成` 並寫不符的筆數。

做完的條件：每塊板讀回不符 0 筆。做不到時立刻回報，備份留著。

## 6. 寫回結果

每張 issue 留言一則：日期、受測 SHA、映像 sha256、燒錄讀回的比對結果、板子的 product；每條驗收條件的做法、預期、實際輸出、結果；沒測到的寫原因。文字照 `rules/auto-commit-push-mr.md` 的「Issue」。

**全部通過，等 MR**：這個 MR 所有要實機的 issue 都通過才合併。照 `ci-fix` 第 6、7 步做，人工項目以這次實測結案，`sha` 帶受測的 head。實測後目標分支又前進時，合進來並重建受測映像：和受測的那份只差版本或建置時間欄位，等 pipeline 通過就合併；有其他差異就請使用者決定要不要重測。測的是腳本時，改成比對那支腳本與它 import 的檔案。合併後關 issue，拿掉 `bench`、`ready`、`integrated`。

**全部通過，只要實測**：在回覆列出每條的結果，請使用者看過；使用者同意後才關 issue、拿掉 `bench`。這是「只透過 MR 關 issue」的例外，所以留言一定要有受測 SHA。

**沒過**：原 issue 與 MR 都留著不動，`bench` 保留。另開修正 issue（不加 `ready`），寫現象、原始輸出的摘要、已排除的原因；用 `tools/put_description.py` 在原 issue 的 `## Blocked by` 加上它。有 MR 時，修正 issue 要寫明問題在那個 MR 的改動裡、還是目標分支本來就有：在 MR 裡的，要在 MR 的來源分支修，請使用者決定現在修還是關掉 MR。交給 `issue-writer` 的事實要寫明修正 issue 擋不擋 MR 合併（`priority-matrix.md` 的緊急條件）。

**沒測到**：留言，`bench` 保留。

做完的條件：每張 issue 讀回的狀態、label、留言和上面一致。

## 7. 回報

- 每張 issue 一列：結果、MR 合併的 SHA 或沒合併的原因
- 每塊板還原的比對結果、場的資料夾路徑
- 新開的修正 issue；有的話提醒可以跑 `/issue-triage`
