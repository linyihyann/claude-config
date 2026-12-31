---
name: issue-implement
description: 把整理過（label 有 ready）的零散 issue 分批做完：每批合進一條整合分支，審查一次、開一個 MR，合併後做下一批。
disable-model-invocation: true
argument-hint: <repo> <P1-P4> | <repo> #N …
---

# Issue Implement

輸入：`/issue-implement <repo> <P1～P4>`（例如 `/issue-implement controller P1`），或 `/issue-implement <repo> #N #M …`。`<repo>` 的寫法與路徑見 `D:\claude-config\references\issue-repos.md`。缺 repo 或缺 P 時問使用者，不猜。目標：範圍內 `ready` 的 issue 每張都合併、等實測，或卡住並寫明原因。分好批之後不停下來問使用者。

一批 issue 的做法和 `/implement-spec` 的一份 spec 相同：先讀 `D:\claude-config\skills\implement-spec\SKILL.md`，它的 ticket 在這裡是 issue，spec 在這裡是**批**。這份只寫不同的地方。主對話的 model／effort 見 `rules/dev-workflow.md` 的表，不一樣時先停下來請使用者切。

## 1. 取 issue、分批

代替 `implement-spec` 第 1 步。先在 repo 裡執行 `python D:/claude-config/tools/issue_status.py --priority <P>`（指名 issue 時不帶 `--priority`），取得開著的 issue 的分類與缺什麼。再讀 `D:\claude-config\references\glab.md`，有 `ready` 的每張（包括前置未完成的，前置可能在同一批）都讀內文與留言。

**可開工 0 張**時不分批，回報整張表後結束：「要整理」裡每張標「前置都已完成」或「要讀內文」的，先讀內文、對照目標分支的程式碼，寫出實際還差什麼；只差 label 的明說「現在就能做，差 `/issue-triage`」。

- 指定 P 時只取有那個 P label 的；沒有 P label 的列出編號，回報要先跑 `/issue-triage`，不自己判斷優先
- 每張的目標分支看它的分支 label；沒有分支 label 或沒有 `ready` 的不做，回報要先跑 `/issue-triage`
- 略過並列出原因：已有 `integrated` 或 `bench`；`## Parent` 指向 spec；有兩個以上的分支 label（一個 MR 合併就會關掉 issue，另一條分支會漏做）；`## Blocked by` 的 issue 還沒關，也不在這次要做的範圍（寫出那張前置的 P，使用者才知道要下哪個指令）

先依目標分支分開（編號最小的那條先做，不同分支不混批），同一條分支再依序分成三類，每一類自成一批，不混：

1. **程式**：改程式或腳本，不用實機
2. **文件**：只改註解、文件、設定，不用實機
3. **實機**：有 `needs-hardware`。放最後，因為它的 MR 要等實測

一批最多 8 張（推測值，跑過幾批再調整）。超過時拆開，改同一個模組的放同一批；前置和依賴它的 issue 放同一批，或前置在比較前面的批。前置在實機批、依賴它的不在時，依賴它的這次略過。

每批從 `origin/<目標分支>` 開整合分支 `feat/issues-<批內最小編號>-<slug>`，放在自己的 worktree，並記下這批有哪些 issue，中斷後才接得回來：

`git config branch.<整合分支>.description "issue-implement <目標分支> <P 或 ->: #N #M …"`

輪到那一批時才開它的分支，前一批合併的內容才會在裡面。

做完的條件：取到的每張 issue 都在某一批，或在略過清單並有原因；在回覆列出分批結果，接著做，不等確認。

## 2. 做一批

照 `implement-spec` 第 2～4 步，差別如下。

**改腳本（`.py`、`.ps1`）**：有行為改變時和 `.c`／`.h` 一樣先紅再綠，由 `fw-test-writer`、`fw-code-writer` 做。

**不改行為的 issue**（常數後綴、宣告、刪沒用到的欄位、註解）寫不出會失敗的測試，不做紅：

- 正式程式交 `fw-code-writer`，測試檔與假件交 `fw-test-writer`；prompt 寫明不改行為、沒有紅的輸出，並附上 issue 的驗收條件
- 合併條件改成：issue 的每條驗收條件都有實際輸出（建置、Grep、既有測試、映像比對），既有測試的預期值沒有改
- 做的時候發現行為會變，這張就卡住

**要比對映像的驗收條件**：改前是這張 ticket 分支的起點，改後是它的 HEAD，兩次都在同一個 worktree 建置。這樣同一批其他 issue 的改動不會混進來。

**驗收條件要求寫進 MR 描述的內容**：合併這張時先記進 scratchpad 的描述草稿。

**卡住**：除了 `implement-spec` 的做法，在 issue 留言寫原因、已經試過什麼、保留的分支名稱，並拿掉 `ready`。下次 `/issue-triage` 會重新整理它，`/issue-implement` 不會一直重做同一張。

**文件批**：跳過 4a（mutant）。整條分支沒有改到 `.c`／`.h` 時也跳過 4b（審查）；註解改在 `.c`／`.h` 裡的仍要審，`open_mr.py` 會檢查審查紀錄。

審查另開的 issue 不加 `ready`，等下次 `/issue-triage`。

做完的條件：這批每張 issue 都是完成或卡住，而且 `implement-spec` 第 4 步適用的完成條件成立。

## 3. PR

照 `implement-spec` 第 5 步，差別如下：

- `Closes` 只列這批已合併進整合分支的 issue，沒有 spec
- 整批都卡住時不開 MR，刪掉沒有 commit 的整合分支與 worktree
- 實機批：pipeline 通過後不合併，這批的 issue 加 `bench`，等實測。Merge Danger 寫「不合併」、要在實機確認的驗收條件、用哪個 commit 建置
- MR 合併後，這批的 issue 拿掉 `ready`、`integrated`；目標不是預設分支時關掉 `Closes` 的 issue

做完的條件：MR 已合併而且 issue 與 label 都處理完，或 MR 通過後依規定等人處理。

## 4. 下一批

同一條目標分支的前一批 MR 合併後才開始下一批（不同分支的批互不相等），`git fetch` 後從新的 `origin/<目標分支>` 開分支。前一批沒有合併時：

- 通過但要等人處理：把下一批裡會改到那個 MR 同一批檔案的 issue 留到下次，其他照做
- `ci-fix` 停下回報（修不好、目標分支本來就壞）：那條目標分支不開下一批，回報原因；其他分支照做

## 5. 回報

- 每張 issue 一列：所屬的批、結果（已合併的 SHA、等實測、卡住、略過）、原因
- 每批的 commit、MR 連結、pipeline 結果、已合併或沒合併的原因
- 審查另開的 issue，與保留下來的分支和 worktree

有卡住或審查另開的 issue 時，提醒可以再跑 `/issue-triage`。

## 中斷後重跑

重下同一個指令。第 1 步分批之前，先用 `git config --get-regexp '^branch\..*\.description$' '^issue-implement '` 找出沒做完的批，只接 P 相同、或含有指名 issue 的，這些 issue 不再分進新的批：

- 已經有 MR：照 `ci-fix` 接手，合併後做第 3 步的 label 與關閉
- 還沒有 MR：有 `integrated` 的算完成；沒有 `integrated` 也沒有 `ready` 的算卡住；其餘接著做
- 還有 `ready` 但留著 ticket 分支的：分支上沒有 commit、工作樹也乾淨，刪掉重做；有內容時當作卡住，不刪
