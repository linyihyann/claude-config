---
name: implement-spec
description: 把一份 spec 底下的所有 ticket 依依賴圖一張一張做完（紅、綠、mutant），合進同一條整合分支，最後審查一次、開一個 MR。
disable-model-invocation: true
---

# Implement Spec

輸入：`/implement-spec #<spec>`。目標：spec 的每張 ticket 都做在同一條**整合分支**上，最後只開一個 MR。從開始到開 MR 中間不停下來問使用者；唯一的例外是第 1 步的停止條件。

每張 ticket 的紅、綠、mutant、審查分別交給 subagent，PR 由主對話做，照 `rules/coding-rules-skill.md` 與 `rules/dev-workflow.md`；這份只寫多張 ticket 要怎麼串起來。主對話的 model／effort 見 `dev-workflow.md` 的表。

## 名詞

- **ticket**：描述裡 `## Parent` 指向這份 spec 的 issue，只算目前這個 repo 的。其他 project 的 ticket 只當前置條件看（關了沒），不在這次做；要做就到那個 repo 再執行一次
- **前置**：ticket 描述的 `## Blocked by`
- **完成**：ticket 已關閉，或有 `integrated` label。`integrated` 的意思只是「已合進整合分支」，不代表已經審查
- **前緣**：還沒完成、沒有卡住、前置都完成的 ticket
- **卡住**：做不下去的 ticket，以及依賴它的 ticket（前置裡有卡住的 ticket，就跟著卡住）

## 1. 開始前的檢查

讀 spec 和所有 ticket，建立依賴圖。

- **停下來回報**（整份不開始做）：依賴圖有循環；spec 沒寫目標分支（例如 `AB_Bank`）。目標分支只問一次，問完照常往下做，不用開始時所在的分支當作目標分支
- **個別 ticket 當作卡住**，其他照常做：缺少預期行為、依據、邊界或失敗路徑（`to-tickets` 的「Firmware repos」）
- 已經有 `feat/<spec 編號>-<slug>` 整合分支時沿用（這是中斷後重跑）；沒有就從 `origin/<目標分支>` 開一條，放在自己的 worktree（記憶 `check-other-sessions-before-worktree`）
- 有 ticket 留下沒合併的 ticket 分支（上次中斷）：當作卡住，保留它並寫進回報，不刪、不重做

做完的條件：每張 ticket 都歸類為完成、卡住或待做。

## 2. 做前緣上的一張 ticket

一次只做一張。前緣有好幾張時，先做 label 是 `P1` 的。

1. 從整合分支的最新 commit 開 ticket 分支 `<整合分支>--<ticket 編號>` 和它的 worktree
2. 有改 `.c`／`.h` 的 ticket：
   - 主對話列出情境清單，交給 `fw-test-writer`（紅）
   - 交 `fw-code-writer`（綠）
   - 新增行為或改了判斷邏輯時，交 `fw-mutant-writer`（填 `kills` 前跑 `--reach`、再跑 `--coverage`；一個正式程式檔一次呼叫）
   - 這張 ticket 不做審查，審查在第 4 步一次做
3. 只改文件、設定的 ticket：主對話照 `docs-humanizer.md`、`docs-flowcharts.md` 直接寫，commit 到 ticket 分支
4. 合併條件：
   - `fw-test-writer` 的「情境 → 測試」對照表涵蓋清單上每一項
   - `fw-code-writer` 貼出的測試實際輸出全部通過
   - `fw-mutant-writer` 的 `--coverage` 通過，或照定義檔的條件跳過
   - repo 有 CRAP 與 requirement 檢查時（`crap.py`、`check_requirements.py`，見 repo 的 `docs/agents/pr-checklist.md`），合併前在 ticket 分支各跑一次，exit 0。覆蓋率的 `ctest` 要用 `-j1`（`-j4`／`-j8` 會寫壞 gcda，CRAP 讀到錯的覆蓋率）。原因：通訊安全第 2 階段（controller #101）的這兩項檢查留到收尾才跑，才發現 5 個函式超過 CRAP 門檻、181 個測試沒有 `§` 標記，要在整合分支上一起補
   - 只改文件的 ticket，條件只有 commit 完成
5. 符合條件：在整合分支的 worktree 執行 `git merge --no-ff <ticket 分支>`，幫 ticket 加 `integrated` label，再用 `git worktree remove` 和 `git branch -d` 刪掉 ticket 的 worktree 與分支（`worktree-cleanup.md` 的「implement-spec 的 ticket 分支」）
6. 不符合條件、subagent 停下來、需要人判斷：這張 ticket 卡住。保留分支與 worktree，記下原因，不合併、不加 label
7. 主對話只留一行摘要：ticket、合併後的 SHA 或卡住的原因。對話太長時，在 ticket 之間用 `/compact`，保留整合分支、HEAD、已完成和卡住的 ticket 與原因

## 3. 重複

回到第 2 步，直到前緣空了。做完的條件：每張 ticket 都是完成或卡住。

## 4. 審查整條分支

沒有任何 ticket 合併時，跳到第 5 步。

1. 交 `fw-reviewer` 審查整合分支，和目標分支比較
2. 要修正的項目依它所屬的 ticket 分組。每組從整合分支開一個新的 ticket 分支：缺測試的交新的 `fw-test-writer`（先紅），再交新的 `fw-code-writer`；合併條件與做法同第 2 步
3. 全部修完後，交一個新的 `fw-reviewer`，一次看完所有修正的 diff；還有要修的就重複第 2 步
4. 修不好的必須修正：歸到所屬的 ticket，那張 ticket 算卡住，MR 通過後不合併

做完的條件：沒有必須修正，或剩下的都已經記成卡住；最後一次審查的 SHA 就是整合分支的 HEAD。

## 5. PR

照 `auto-commit-push-mr.md` 的「PR 的時機」與 `pr` skill 做：

- push 整合分支，跑 `docs/agents/pr-checklist.md` 的每一項
- MR 描述：
  - 每張已合併的 ticket 和 spec 各寫一行 `Closes #N`
  - 卡住的 ticket 另外寫一段，列出原因和保留的分支
  - spec 在這次沒有全部做完時，spec 不寫 `Closes`
  - 最後接上第 4 步的審查紀錄
- 開 MR 後照 `ci-fix` 監看 pipeline，通過再合併。下列情況通過後不合併，並寫進 MR 描述：有卡住的 ticket、有 `needs-hardware` 的 ticket、`fw-review/after-review.md` 規定不能合併的項目
- 合併後關 issue、拿掉 `integrated` label：`ci-fix` 確認合併時做；對話在合併前結束時，在下一次對話開始時做（`auto-commit-push-mr.md`）

## 6. 回報

- 每張 ticket 的結果：合併的 SHA，或卡住的原因與分支
- 每筆 commit、MR 連結、pipeline 的結果、已合併或沒合併的原因
- 保留下來的 worktree

## 中斷後重跑

再執行一次 `/implement-spec #<spec>`：第 1 步會沿用整合分支，有 `integrated` 的 ticket 略過，留下的 ticket 分支當作卡住。
