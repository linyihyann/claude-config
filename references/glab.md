# glab（GitLab CLI）注意事項

用 glab 開 MR、合併 MR、查 pipeline 前先讀這份。內部 GitLab 是 `10.10.2.6`，版本 14.6.1-ee。

## 環境

- 執行檔：`C:\Users\02172\AppData\Local\Programs\glab\glab.exe`（v1.116.0）。安裝後要登出 Windows 再登入，PATH 才會生效；還沒生效時用完整路徑
- 設定檔：`C:\Users\02172\AppData\Local\glab-cli\config.yml`（不是說明裡寫的 `~/.config/glab-cli/config.yml`）
- 已用 `louis` 登入 `10.10.2.6`，token 存在 Windows 認證管理員。git 走 ssh，API 走 https
- `10.10.2.6` 要保持 `skip_tls_verify: "true"`：憑證的 SAN 只有 `rdgitlab.com`、沒有 IP，這台電腦也沒有權限改 `hosts`。設定指令：`glab config set skip_tls_verify true --host 10.10.2.6`

## 指令

- `glab api` 的路徑前面不加斜線：`glab api user` 可以，`glab api /user` 會回 404
- ci-common 用 `glab mr ...` 會回 404，改用 `glab api projects/130/merge_requests/...`；`glab issue ...`、`glab label ...` 也一樣（2026-11-09 實測），改用 `glab api projects/130/issues...`、`glab api projects/130/labels...`
- 其他 repo 可以用 `projects/:id/...` 代表目前的 repo，例如取 job 的 log 與 artifact：`glab api "projects/:id/jobs/<id>/trace"`、`glab api "projects/:id/jobs/<id>/artifacts"`
- 查 MR 能不能合併：用 `glab api projects/<id>/merge_requests/<iid>` 的 `merge_status`（例如 `can_be_merged`）。`glab mr view -F json` 沒有 `merge_status`，它的 `detailed_merge_status` 在 GitLab 14.6 一律是空字串（這個欄位 15.6 才加入）
- GitLab 14.6 的 protected_branches 不支援用 PATCH 改 `allowed_to_push`，要先 DELETE 再 POST

## Git Bash

- MSYS 的路徑轉換會把 `git show rev:path` 的冒號弄壞，前面加 `export MSYS_NO_PATHCONV=1`
- 新 clone 的 repo 沒有 git 身分，要在 repo 裡設 `user.name=Louis`、`user.email=louis.lin@cubelec.com`（GitLab 帳號的 email）

## CI runner

- `build-pc-d182-ci-common`（id 5，tag `d182`），共用範本在 `ci/ci-common`
