# glab 與 git 在這台電腦的注意事項

用 glab 開 MR、合併 MR、查 pipeline 前先讀這份；Git Bash 與 git 身分的設定也寫在這裡。內部 GitLab 是 `10.10.2.6`，版本 14.6.1-ee。

## 環境

- 執行檔：`C:\Users\02172\AppData\Local\Programs\glab\glab.exe`（v1.116.0）。安裝後要登出 Windows 再登入，PATH 才會生效；還沒生效時用完整路徑
- 設定檔：`C:\Users\02172\AppData\Local\glab-cli\config.yml`（不是說明裡寫的 `~/.config/glab-cli/config.yml`）
- 已用 `louis` 登入 `10.10.2.6`，token 存在 Windows 認證管理員。git 走 ssh，API 走 https
- `10.10.2.6` 要保持 `skip_tls_verify: "true"`：憑證的 SAN 只有 `rdgitlab.com`、沒有 IP，這台電腦也沒有權限改 `hosts`。設定指令：`glab config set skip_tls_verify true --host 10.10.2.6`

## 路徑

- `glab api` 的路徑前面不加斜線：`glab api user` 可以，`glab api /user` 會回 404
- 一般 repo 用 `projects/:id/...` 代表目前的 repo，下面的指令都這樣寫
- ci-common（project id 130）不能用 `:id`：在它的 clone 裡執行 `glab api "projects/:id"` 會回 `Unable to expand placeholder in path: 404 Not Found`（2026-11-19 實測）。下面的指令在 ci-common 一律把 `:id` 換成 `130`
- ci-common 用 `glab mr ...` 也會回 404（2026-11-09 實測），`glab issue ...`、`glab label ...` 一樣，改用 `glab api projects/130/merge_requests/...`、`glab api projects/130/issues...`、`glab api projects/130/labels...`
- GitLab 14.6 的 protected_branches 不支援用 PATCH 改 `allowed_to_push`，要先 DELETE 再 POST

- 用 Python 處理 glab 輸出的 JSON 時，前面加 `PYTHONIOENCODING=utf-8`（例如 `PYTHONIOENCODING=utf-8 python -c ...`）：Windows 預設 cp950，中文會變亂碼（2026-11-24 實測）

- `glab api --paginate` 只取得到第 1 頁（最多 100 筆）：第 2 頁起連到 `rdgitlab.com`，這台電腦解析不到，報 `no such host`（2026-12-27 實測，controller 開著的 issue 有 119 張，少了 19 張）。超過 100 筆時自己帶 `per_page=100&page=N`，取到少於 100 筆為止
- 開著的 issue 能不能開工、缺什麼 label、前置完成沒：在 repo 裡執行 `python D:/claude-config/tools/issue_status.py --branch <目標分支>`

## MR

- 開 MR：用 `skills/open-mr/open_mr.py create`（先檢查，再 push、`glab api -X POST projects/:id/merge_requests` 開出），不直接下 `glab mr create`；它帶 `source_branch`、`target_branch`、`title`、`description`，不設定自動合併
- 查能不能合併：`glab api "projects/:id/merge_requests/<iid>"` 的 `merge_status`（例如 `can_be_merged`）。`glab mr view -F json` 沒有 `merge_status`，它的 `detailed_merge_status` 在 GitLab 14.6 一律是空字串（這個欄位 15.6 才加入）
- 確認 pipeline 通過後合併，並刪來源分支：`glab api -X PUT "projects/:id/merge_requests/<iid>/merge" -f sha=<測過的 head sha> -f should_remove_source_branch=true`。`sha` 要和來源分支現在的 head 相同，不同時 GitLab 拒絕合併，所以合併的一定是測過的那一版
- repo 沒有 CI 時直接合併：同一個路徑，不帶 `sha` 也可以
- 通過後自動合併（`-f merge_when_pipeline_succeeds=true`）目前流程不用：push 新 commit 後會不會保留這個設定沒有查證（GitLab 14.6）

## 改 issue／MR 的內文

- 整段替換內文一律用 `python D:/claude-config/tools/put_description.py <專案 id> <issues|merge_requests> <iid> <UTF-8 描述檔>`，不直接下 `glab api -X PUT ... -F description=@檔`、`glab issue update --description`：腳本拒絕空檔與比現有內文短一半以上的內容（確定要大幅刪減時加 `--allow-shrink`）、PUT 前把原內文備份到 `%TEMP%\claude-description-backups`、PUT 後讀回比對。`hooks/check_description_put.py` 會擋下直接下的指令
- 描述檔用 Write 寫，或用 `open(檔, "rb").read().decode("utf-8")` 讀 glab 的 JSON：`python -I` 忽略 `PYTHONIOENCODING`，從 `sys.stdin` 讀中文會用 cp950 解碼而丟例外，檔案寫成 0 byte（2026-12-16 bootloader #35 內文因此被清空）
- 留言（`.../notes`）、合併（`.../merge`）、關閉與改 label（沒有 description 欄位）、開新的 issue／MR 不受影響

## Job 與 pipeline

- 查以前成功的 job（用來比對跑的時間）：`glab api "projects/:id/jobs?scope[]=success"`
- job 的 log 與 artifact：`glab api "projects/:id/jobs/<id>/trace"`、`glab api "projects/:id/jobs/<id>/artifacts"`
- 取消、重跑一個 job：`glab api -X POST "projects/:id/jobs/<id>/cancel"`、`glab api -X POST "projects/:id/jobs/<id>/retry"`
- 取消、重跑整條 pipeline：`glab api -X POST "projects/:id/pipelines/<id>/cancel"`、`glab api -X POST "projects/:id/pipelines/<id>/retry"`

## 合併後的 pipeline

- 目標分支最近的 pipeline：`glab api "projects/:id/pipelines?ref=<目標分支>&per_page=3"`，看 `status`、`sha`、`created_at`
- 最近的 tag pipeline（發行）：`glab api "projects/:id/pipelines?scope=tags&per_page=3"`，`ref` 是 tag 名稱（例如 `v6.1.0-beta.10`）
- 失敗的 job：`glab api "projects/:id/pipelines/<id>/jobs?scope[]=failed&per_page=100"`
- 這個 repo 的 MR pipeline 是來源分支自己的 pipeline（`workflow:` 擋掉 `merge_request_event`），`release:version` 只在 `main`、`AB_Bank` 上跑（2026-11-27 讀 basestation 的 `.gitlab-ci.yml`）

## 排程的 mutation

MR pipeline 不跑 mutation（2026-11-20 決定），只有排程的 `test:mutation` 跑。排程設在各專案的 pipeline schedule。`cron_timezone`：2026-12-04 查到 schedule 5、6、7 是 `UTC`、schedule 10 是 `Taipei`（改時間時要把 `cron_timezone` 一起設，不要沿用舊值）。GitLab 不在 cron 時間當下觸發，而是在 cron 時間之後、排程 worker 下一次醒來時觸發。觀察到整點的 cron 都在 :03 觸發，`cron` 設 :15 時 `next_run_at` 是 :23（推測 worker 每 20 分鐘醒來一次，沒有看到伺服器設定）。2026-11-24 使用者指定的時間（整點，從 17:00 開始，各隔 1、4 小時）：

| 專案 | schedule id | 分支 | `cron`（照 `cron_timezone` 解讀；下面括號的時間是 2026-11-24 使用者指定的台灣時間，5、6、7 的 `cron_timezone` 是 `UTC`，實際觸發時間沒有對過，啟用前要核對） |
|---|---|---|---|
| basestation | 5 | `AB_Bank` | `0 17 * * *`（17:00，約 17:03 觸發） |
| bootloader | 6 | `AB_Bank` | `0 18 * * *`（18:00） |
| controller | 7 | `LoRa_Collision` | `0 22 * * *`（22:00） |
| controller（通訊安全） | 10 | `LoRa_Security` | `0 2 * * *`（02:00，2026-12-04 新增，和其他排程一樣暫停至 2026-12-14；時間沒有依據，接在 22:00 的排程之後） |

- 查排程有沒有啟用、下次執行時間：`glab api "projects/:id/pipeline_schedules"` 的 `active`、`next_run_at`。`active` 是 `false` 時排程不會跑；2026-11-20 發現三個專案的排程都停著，最後一次排程 pipeline 是 11-09
- 查某個排程最近一次建出的 pipeline：`glab api "projects/:id/pipeline_schedules/<id>"` 的 `last_pipeline`（`id`、`status`、`sha`、`created_at`；沒跑過是 `null`）。`pipelines?source=schedule` 是整個專案的清單，不分排程也不分分支（controller 有 schedule 7 與 10 兩個排程），不能用來判斷某個排程有沒有跑；`pipeline_schedules/<id>/pipelines` 在這台 GitLab 回 404
- 查那次的 `test:mutation`：`glab api "projects/:id/pipelines/<id>/jobs"`，挑 `name` 是 `test:mutation` 的，看 `status`、`duration`
- 哪幾個 mutant 不符合：`glab api "projects/:id/jobs/<job id>/trace"`，找 `SURVIVED`、`COLLATERAL`、`TIMEOUT` 開頭的行
- 某個 commit 有沒有被排程跑過：`git merge-base --is-ancestor <commit> <pipeline 的 sha>`，exit 0 表示那次排程跑的程式碼包含這個 commit
- 改排程時間：`glab api -X PUT "projects/:id/pipeline_schedules/<id>" -f cron="15 17 * * *" -f cron_timezone="Taipei"`（`cron` 換成要的時間）
- 被取消的 `test:mutation` 不算跑過：bootloader 2026-11-04、11-09 的排程在排隊時被取消，沒有任何結論

## Git Bash

- MSYS 的路徑轉換會把 `git show rev:path` 的冒號弄壞，前面加 `export MSYS_NO_PATHCONV=1`
- 新 clone 的 repo 沒有 git 身分，要在 repo 裡設 `user.name=Louis`、`user.email=louis.lin@cubelec.com`（GitLab 帳號的 email）
