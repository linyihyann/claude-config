# claude-config 的 GitLab 與 GitHub 要一起更新

`D:\claude-config` 的 `origin` 有兩個 push 網址：GitLab `louis/claude-config` 和 GitHub `https://github.com/linyihyann/claude-config.git`（Private）。fetch 只從 GitLab 取。`git push` 一次推兩邊，兩邊都要更新：

- 照 `auto-commit-push-mr.md` 的流程推分支、開 MR、合併到 GitLab 的 `main`；`git push origin <分支>` 會同時把分支推到 GitHub
- 合併後，取回 `main` 並再推一次，讓 GitHub 的 `main` 跟上：

  ```
  git -C D:\claude-config fetch origin
  git -C D:\claude-config checkout main
  git -C D:\claude-config merge --ff-only origin/main
  git -C D:\claude-config push origin main
  ```

  MR 在 GitLab 上合併，GitHub 不會自動收到，所以這一步不能省；GitLab 那一邊已是最新，推送時只會顯示 `Everything up-to-date`
- 兩邊都推完才算完成；回覆裡寫出兩邊的 `main` 各在哪個 commit
- 一個網址推送失敗時（憑證、登入、網路），寫出錯誤，不略過、不改成「只推 GitLab 就算完成」
- 分支合併後，GitLab 的來源分支由 MR 移除，GitHub 上同名的分支要另外刪：`git push https://github.com/linyihyann/claude-config.git --delete <分支>`。不用 `git push origin --delete`，它會對兩個網址都執行，GitLab 那份已被移除而報錯
- 不用 force push；GitHub 的 `main` 不是 GitLab `main` 的祖先時，停下來問使用者
- 這個 repo 已設定 `http.sslBackend=schannel`（用 Windows 憑證庫），否則推 GitHub 會出現 `unable to get local issuer certificate`；換電腦後沒有這項設定時，補上再推，不關閉 `sslVerify`
- 換電腦重新 clone 時，要補上第二個 push 網址（push 網址設定不會跟著 repo 同步），先加 GitLab 再加 GitHub：

  ```
  git config --add remote.origin.pushurl git@10.10.2.6:louis/claude-config.git
  git config --add remote.origin.pushurl https://github.com/linyihyann/claude-config.git
  ```

原因：使用者 2026-11-24 要求「以後 push `D:\claude-config`，GitHub 與 GitLab repo 要一起更新」，並指定 GitHub repo 是 `linyihyann/claude-config`；同日又要求「讓 git push 一次推兩邊」，所以改成 `origin` 設兩個 push 網址，取代原本另設的 `github` remote。GitLab 是內網，只在公司網路或 VPN 才連得到，GitHub 當作另一份備份。repo 內有內網位址與各專案的 memory，所以 GitHub 的 repo 要維持 Private。
