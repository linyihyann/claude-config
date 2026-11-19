# 審查之後：修正與寫進 MR（主對話做）

審查（第 1～6 步）回報後，由主對話做這兩步。

## 7. 修正

要修的項目：使用者執行 `/fw-review` 時由使用者選；自動執行時是全部的「必須修正」。主對話交給寫程式的 subagent（分工見 `rules/coding-rules-skill.md`；審查要修的項目開新的 subagent，不用 SendMessage 接回原本的）：

- 邏輯錯誤與缺測試的項目，先交給寫測試的 subagent 寫能重現問題、目前會失敗的測試（coding-rules「修 bug 先寫能重現的測試」），再交給寫正式程式的 subagent 修
- 修完並 commit 後，用新的審查 subagent 回到第 2 步，只審新的 commit
- 主對話認為某一項不該修（例如和 `docs/` 已決定的設計一致、回報有誤）時，不自己決定不修，寫進回覆請使用者決定；使用者決定不修的「必須修正」，請使用者說明原因，寫進紀錄
- 「必須修正」每一項都已經修正、或寫了不修的原因，才進到第 8 步。「建議修正」「需人工對照手冊」不擋，寫進紀錄

## 8. 寫進 MR 描述

glab 指令照 `references/glab.md`（有的 repo 用 `glab mr ...` 會回 404，改用 `glab api`）。

MR 描述的「改動說明」「Evidence」「Merge Danger」照 `pr` skill 的「韌體專案的補充」寫；這個步驟只負責審查紀錄那一段。

紀錄的格式以 repo 裡的 `.gitlab/merge_request_templates/fw-review.md` 為準。repo 沒有這個檔案時，問使用者要不要從這個 skill 目錄的 `mr-template.md` 複製過去（同意後列為這個分支要 commit 的改動），不另外寫一套格式。

1. 先 push 分支，確認 `git rev-parse HEAD` 和遠端分支一致：紀錄的 SHA 要是 MR 上看得到的 commit
2. 依範本填入這次的結果。補審時保留原本的項目，更新「審查到的 commit」，在「補審紀錄」加一列
3. 寫進 MR：
   - 還沒有 MR：開 MR，第 5 步找到的每個 issue，在「改動說明」寫一行 `Closes #N`
   - 已經有 MR：只替換描述裡 `<!-- fw-review:start -->` 到 `<!-- fw-review:end -->` 之間的內容，其他內容保留
4. 寫完讀回 MR，確認紀錄的 SHA 和 MR 最新的 commit 一致，把 MR 網址給使用者

使用者執行 `/fw-review` 時，開 MR、改 MR 描述前先把要寫的內容給使用者看過，同意後再執行；自動執行時不用先問。

## 自動執行時要不要自動合併

有以下任何一項時，開 MR 但**不設定通過後自動合併**，在回覆裡列出項目，請使用者處理後再合併（硬體判斷要人看）：

- 還有沒修的「必須修正」
- 有「需人工對照手冊」的項目
- 「沒有審到的部分」裡有要在硬體上確認的驗收條件

這些項目同時寫進 MR 描述的 Merge Danger，並說明為什麼沒設定自動合併。

都沒有時，照 `rules/auto-commit-push-mr.md` 設定通過後自動合併；「建議修正」寫進紀錄與回覆，不擋合併。
