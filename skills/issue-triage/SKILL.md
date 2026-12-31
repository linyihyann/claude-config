---
name: issue-triage
description: 整理 GitLab 上零散的 issue：對照程式碼分類、補驗收條件，一次問完要決定的事，確認後加上 label 交給後面的流程。
disable-model-invocation: true
argument-hint: <repo> [#N …]
---

# Issue Triage

輸入：`/issue-triage <repo>`，或 `/issue-triage <repo> #N #M …`。`<repo>` 的寫法與路徑見 `D:\claude-config\references\issue-repos.md`，一次只處理一個 repo。目標：讓通過的 issue 之後能自動做完，中途不用再問使用者，所以要使用者決定的事都在這裡問完。

使用者確認（第 4 步）之前不寫 GitLab。使用者說「試跑」時做到第 3 步為止。

## Label

- `ready`：整理過、可以開始改程式。同時有 `needs-hardware` 時，MR 要等實測通過才合併
- `bench`：只剩實測
- `external`：等外部的資料或動作
- `P1`～`P4`：優先順序，判斷條件在 `D:\claude-config\references\priority-matrix.md`

## 1. 取 issue

先在 repo 裡執行 `python D:/claude-config/tools/issue_status.py`，取得範圍與每張缺什麼。再讀 `D:\claude-config\references\glab.md`，每張要整理的 issue 的內文與留言（`issues/<iid>/notes`，略過 `system`）存成一個檔案放 scratchpad；要決定的事常寫在留言裡。

- 取這個 repo 全部開著的 issue（指名時只取指名的），每張的目標分支看它的分支 label；label 名稱和分支名稱寫法不同（例如 `Auto Update` 與 `Auto_Update`）時也算，並在清單指出
- 沒有分支 label 的一併整理：從內文與要改的檔案在哪條分支存在，建議目標分支，照建議的分支整理，在第 3 步請使用者決定；確認後在第 4 步加上分支 label。使用者選了別的分支時，只加分支 label、不加 `ready`（程式碼對照的不是那條分支）
- 標「前置都已完成」的優先整理：它等的條件已經成立
- 略過並列出原因：已有 `integrated`、`ready`、`bench`、`external`；本身是 spec；`## Parent` 指向 spec 的 ticket（由 `/implement-spec` 做）
- 略過的 issue 裡沒有 `P1`～`P4` label 的（`integrated` 與 spec 本身除外），只判優先：第 2 步照樣分組交派，prompt 寫明「只判優先」

做完的條件：每張開著、在範圍內的 issue 都歸為「要整理」或「略過」，要判優先的另外列出。

## 2. 交 `issue-triager`

1. 每條目標分支各開一個唯讀用的 worktree：`git worktree add --detach <scratchpad>/triage-<分支> origin/<分支>`（先 `git fetch`）。主工作樹可能落後或停在別的分支
2. 同一條分支的依改到的模組分組，每組 3～5 張（推測值，還沒有量測依據）；看不出模組的自成一組
3. 每組開一個 `issue-triager`，同一則訊息平行開。prompt 只寫：worktree 路徑、目標分支、GitLab 專案、這組的 issue 編號與內文檔路徑、同一批其他 issue 的編號與標題（用來找重複）

做完的條件：每張要整理的 issue 都有一份格式完整的回報。

## 3. 彙整成清單

- 抽查：分類是 `已過時` 的每一張，和其他類各至少一張，主對話自己讀證據的那一行。不符時整組重派
- 跨組比對：重複、互相等、改到同一段程式的，列出合併方案：留哪一張、併進哪幾張、同一張裡的步驟順序。合併後剩下的前置只能是分支合併方向或外部的等待（`rules/issue-converge.md`）
- 同一個決定影響好幾張 issue 時，合併成一題
- 合併後的 issue 照 `priority-matrix.md` 重算；已有 `P1`～`P4` label 的開著的 issue 一起重算

在回覆列出：

1. 每張一列的表，照 P1→P4→未定排序：優先、編號、標題、分類、一句理由（含重要與緊急的依據）；只判優先與優先改變的也列入，分類欄寫「—」；略過的寫張數與原因
2. 要使用者決定的題目，編號；每題附選項、好處與代價、建議與原因
3. 確認後會寫進 GitLab 的內容：補充的驗收條件（完整文字）、要加的 label（含 `P1`～`P4`）、建議關閉的 issue 與證據、合併方案

做完的條件：表上分類不是「—」的張數等於第 1 步「要整理」的張數，要判優先的每一張也都在表上。

## 4. 確認後寫回

使用者確認整份清單後：

- 補充的驗收條件與使用者的決定寫進 issue 內文，用 `tools/put_description.py`；決定寫明日期
- `可以做`、`先改再實測` 加 `ready`；`只要實測` 加 `bench`；`等外部` 加 `external`。`needs-hardware`／`no-hardware` 和判斷不同時改正。label 不存在時先建
- 每張加上清單裡的 `P1`～`P4`，拿掉舊的；「未定」的不加
- 使用者沒回答的題目，那張 issue 不加 `ready`；決定要先做別的工作（例如先改檢查工具）才能開始的也不加，在內文寫明前置
- 合併：被併的內文、驗收條件與留言裡的決定全部寫進留下的那張，讀回確認後，在被併的留言「併入 #N」再關閉（使用者在這次確認裡同意的才做）
- `已過時`：使用者在這次確認裡同意關閉的才關，先留言寫出證據
- issue 的文字照 `rules/auto-commit-push-mr.md` 的「Issue」

做完的條件：重新讀回每張改過的 issue，內文與 label 和確認的清單一致。最後回報各分類的張數。

第 2 步的 worktree 在流程結束時刪掉，試跑停在第 3 步時也一樣。
