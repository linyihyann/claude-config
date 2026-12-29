# worktree 與分支用完要刪除

worktree 裡的工作完成後，就把 worktree 和本機分支刪除，不要留在本機：

- 「完成」的意思：分支已經合併進目標分支（例如 `AB_Bank`、`LoRa_Collision`），合併結果也推上 remote 了
- 確認前先 `git fetch`，把本機的目標分支 fast-forward 到 remote（例如 `git fetch origin AB_Bank:AB_Bank`；目標分支正在某個 worktree 裡使用時，git 會拒絕這樣更新，改到那個 worktree 執行 `git merge --ff-only origin/AB_Bank`）。本機目標分支落後時，`git cherry` 會出現 `+`，`git branch -d` 也會回 not fully merged
- 刪除前先確認三件事：
  - `git status` 沒有還沒 commit 的變更
  - `git cherry <目標分支> HEAD` 沒有 `+`（每個 commit 都已經在目標分支裡）
  - 目標分支已經推上 remote
- 刪除用 `git worktree remove <路徑>`，再用 `git branch -d <分支>` 刪本機分支。用 `-d`，不用 `-D`：分支還沒合併時 git 會拒絕刪除，可以擋住判斷錯誤
- 三件事有任何一件不成立，就不刪，並在回覆裡寫出這個 worktree 還剩什麼沒做
- 合併或 commit 完成時，在同一個回覆裡把用完的 worktree 刪掉，或說明為什麼還不能刪

## implement-spec 的 ticket 分支

`/implement-spec` 的 ticket 分支合進本機的整合分支後，就刪掉它的 worktree 和本機分支，不用等整合分支推上 remote：目標分支改成整合分支，「目標分支已經推上 remote」這一項不檢查，另外兩項照常檢查。整合分支的 worktree 留著，ticket 的 commit 都在裡面，不會遺失；整合分支要等全部做完才 push（`auto-commit-push-mr.md`），每張都 push 會多跑分支 pipeline。整合分支本身照上一段的條件刪。卡住而沒合併的 ticket 分支不刪（使用者 2026-11-27 決定）。

## 沒有用的分支（本機與 remote）

沒有 worktree 的分支，本機或 remote 上沒有用的，直接刪除，不用問。「沒有用」要同時符合：

- 每個 commit 都已經在目標分支裡：`git cherry <目標分支> <分支>` 沒有 `+`（目標分支以 remote 上的為準，例如 `origin/main`）
- 不是長期分支：`main`、`master`、`AB_Bank`、`LoRa_Collision`、`LoRa_Security`、`Auto_Update` 這類主線，以及受保護的分支，不刪
- 記憶裡沒有寫明要留著（例如 `cmc-test-auto-version-stays-unmerged`）

刪除方式：本機用 `git branch -d`（不用 `-D`，沒合併時 git 會拒絕），remote 用 `git push origin --delete <分支>`。有任何一項不符合就不刪，在回覆裡寫出那個分支還有哪些 commit 沒進目標分支。刪了哪些分支寫在回覆裡。

原因：使用者 2026-11-02 看到 bootloader 的 `feat/flash-opsr-recover` 已經合併進 `AB_Bank`，worktree 卻還留在本機，要求「worktree 使用完要記得刪除，不要留在本機中」。2026-11-05 加上先 fetch：本機 `AB_Bank` 落後 remote 時，`git branch -d` 把已經合併的分支誤判成沒合併。沒有用的分支直接刪的授權原本寫在 `auto-commit-push-mr.md`，2026-11-19 併進這份，刪除條件只留一份。
