# claude-config 的 GitLab 與 GitHub 要一起更新

`D:\claude-config` 的 `origin` 有兩個 push 網址：GitLab `louis/claude-config` 和 GitHub `https://github.com/linyihyann/claude-config.git`（Private）。fetch 只從 GitLab 取。`git push` 一次推兩邊，兩邊都要更新：

- 照 `auto-commit-push-mr.md` 的流程推分支、開 MR、合併到 GitLab 的 `main`；`git push origin <分支>` 會同時把分支推到 GitHub
- 合併後執行 `pwsh D:\claude-config\tools\sync-github.ps1`（要 PowerShell 7）。MR 在 GitLab 上合併，GitHub 不會自動收到，這支腳本做三件事：
  1. 取回 GitLab 的 `main`，本機 `main` 快轉
  2. 把 `main` 推到兩個網址（GitLab 已是最新，GitHub 前進）
  3. 刪 GitHub 上已合併進 `origin/main`、GitLab 已不存在的分支（GitLab 的來源分支由 MR 合併時移除）。還有 commit 不在 `origin/main` 的分支只警告、不刪
- 腳本不用 force push；GitHub 的 `main` 不是 GitLab `main` 的祖先時會停下來，這時問使用者，不自己處理。`-DryRun` 只列出動作
- 兩邊都推完才算完成；回覆裡寫出兩邊的 `main` 各在哪個 commit（腳本最後兩行會印）
- 一個網址推送失敗時（憑證、登入、網路），寫出錯誤，不略過、不改成「只推 GitLab 就算完成」
- 不用 `git push origin --delete <分支>` 刪分支：它會對兩個網址都執行，GitLab 那份已被 MR 移除而報錯
- 推 GitHub 要用 Windows 憑證庫（`http.sslBackend=schannel`），否則出現 `unable to get local issuer certificate`；不關閉 `sslVerify`
- push 網址與 `http.sslBackend` 存在 `.git/config`，不會跟著 repo 同步。換電腦或重新 clone 後，跑一次 `install.ps1`（它的「git remote」一段會補上，已設好的略過）

原因：使用者 2026-11-24 要求「以後 push `D:\claude-config`，GitHub 與 GitLab repo 要一起更新」，並指定 GitHub repo 是 `linyihyann/claude-config`；接著要求「讓 git push 一次推兩邊」，所以 `origin` 設兩個 push 網址。再要求處理三個遺留問題：合併後 GitHub 不會自動更新、GitHub 的同名分支要手動刪、push 網址不會跟著 repo 同步，所以前兩項寫成 `tools/sync-github.ps1`，第三項放進 `install.ps1`。GitLab push mirror 能自動同步，但要把 GitHub 的存取 token 交給內網 GitLab，且 GitLab 14.6 的 push mirror 是否可用沒有確認，所以沒有採用。GitLab 是內網，只在公司網路或 VPN 才連得到，GitHub 當作另一份備份。repo 內有內網位址與各專案的 memory，所以 GitHub 的 repo 要維持 Private。
