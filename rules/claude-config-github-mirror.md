# claude-config 的 GitLab 與 GitHub 要一起更新

`D:\claude-config` 有兩個 remote：`origin`（GitLab `louis/claude-config`）和 `github`（`https://github.com/linyihyann/claude-config.git`，Private）。這個 repo 的內容推送時，兩邊都要更新：

- 照 `auto-commit-push-mr.md` 的流程，先推分支、開 MR、合併到 GitLab 的 `main`
- 合併後，用 GitLab 的 `main` 更新 GitHub：

  ```
  git -C D:\claude-config fetch origin
  git -C D:\claude-config push github origin/main:refs/heads/main
  ```

  用 `origin/main` 當來源，是因為 MR 在 GitLab 上合併，本機的 `main` 可能還沒前進；從本機 `main` 推會漏掉剛合併的內容
- 只推 `main`，feature 分支不推到 GitHub
- 兩邊都推完才算完成；回覆裡寫出兩邊的 `main` 各在哪個 commit
- 推到 GitHub 失敗時（憑證、登入、網路），寫出錯誤，不略過、不改成「只推 GitLab 就算完成」
- 不用 force push；GitHub 的 `main` 不是 GitLab `main` 的祖先時，停下來問使用者
- 這個 repo 已設定 `http.sslBackend=schannel`（用 Windows 憑證庫），否則推 GitHub 會出現 `unable to get local issuer certificate`；換電腦後沒有這項設定時，補上再推，不關閉 `sslVerify`

原因：使用者 2026-11-24 要求「以後 push `D:\claude-config`，GitHub 與 GitLab repo 要一起更新」，並指定 GitHub repo 是 `linyihyann/claude-config`。GitLab 是內網，只在公司網路或 VPN 才連得到，GitHub 當作另一份備份。repo 內有內網位址與各專案的 memory，所以 GitHub 的 repo 要維持 Private。
