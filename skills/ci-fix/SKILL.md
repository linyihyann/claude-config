---
name: ci-fix
description: MR 開出後監看它的 pipeline，失敗時讀失敗 job 的 log、修正、push 同一條分支，直到 pipeline 全部通過，確認後由 Claude 合併 MR 並清理分支。開 MR 後由 Claude 自動啟動；使用者輸入 /ci-fix [MR iid] 也可接手。
---

# CI Fix

輸入：一個已開出的 MR（iid）。目標：MR 的 pipeline 通過、MR 合併。一輪＝一次失敗的 pipeline → 一次修正 commit → push。指令寫在 `references/glab.md`（ci-common 的 `:id` 換 `130`），這份只寫順序與判斷。

## 0. 記下起點

- MR iid、目標分支、head sha
- 這個 MR 通過後可不可以合併：審查留下人工項目時不合併（`fw-review/after-review.md` 的「自動執行時要不要合併」），這些項目寫在 MR 描述的 Merge Danger。接手別人開的 MR 時讀那一段；有人工項目就只監看、回報，不合併
- MR 的全部改動只有文件（定義見 `auto-commit-push-mr.md`）時：不做第 1～5 步，第 6 步只看第 2～4 項
- 已修輪數：`glab api "projects/:id/merge_requests/<iid>/pipelines"` 中 `status` 為 `failed` 的條數減 1

## 1. 背景監看

用 Bash 的 `run_in_background` 執行（等待期間不占對話 token，結束時 Claude 被喚醒）：

```
python D:/claude-config/skills/ci-fix/wait_pipeline.py <iid> --sha <head sha> [--project <專案 id>] [--max-wait <分鐘>]
```

- `--project`：目前資料夾不在那個 MR 的 repo 裡時要帶，不帶會查到目前資料夾的專案而回 404；ci-common 一律帶 `--project 130`
- `--max-wait`：預設 90 分鐘。repo 的 `.gitlab-ci.yml` 有 job 的 `timeout` 超過 90 分鐘時要帶，值不小於最長的那個 `timeout`（例如 controller 的 `Auto_Update` 有 `timeout: 2h`，帶 `--max-wait 120` 以上），否則正常的 pipeline 會被當成逾時

它在 pipeline 到終態、或 MR 被關閉（`mr_state` 是 `closed`）時印出 JSON：`status`、`failed_jobs`（`id`、`name`、`failure_reason`）、`mr_state`、`merge_status`。結束碼 2（超過 `--max-wait` 還在跑）→ 照 `stuck-ci-jobs.md` 判斷是不是卡住；結束碼 3（glab 連續失敗）→ 停下回報。

預設 90 分鐘的依據：一個 MR 合併到發行三條 pipeline 約 70 分鐘（`auto-commit-push-mr.md`），MR 的那一條只是其中一段；這是推測的上限，不是量測值。

## 2. 依結果分流

| `status` | 做什麼 |
|---|---|
| 任何 `status`，`mr_state` 是 `closed`（有人關掉 MR，沒合併） | 停下回報，不修、不 push、不清理；worktree 和分支留著，問使用者要重開還是放棄。原因：MR 關閉後再修只是白跑一輪 CI |
| `success`，`mr_state` 是 `opened`，可以合併 | 第 6 步 |
| `success`，起點記錄是有人工項目 | 回報人工項目與 pipeline 結果，結束；不合併、不清理 |
| `success`，`mr_state` 已是 `merged`（別人先合併） | 第 7 步 |
| `canceled` | 照 `stuck-ci-jobs.md` retry，回到第 1 步 |
| `failed` | 第 3 步 |

## 3. 診斷：分出環境失敗與真正的失敗

對 `failed_jobs` 每一個（`allow_failure` 為 `true` 的略過）讀 log：`glab api "projects/:id/jobs/<id>/trace"`，用 grep 或 tail 篩出第一個錯誤與最後的摘要行，不整份印進對話。

| 條件 | 類型 | 處理 |
|---|---|---|
| `failure_reason` 是 `runner_system_failure`、`stuck_or_timeout_failure`、`api_failure`、`scheduler_failure`、`job_execution_timeout`；或 log 只有網路、拉不到映像、runner 斷線 | 環境 | retry 那個 job（`glab.md`「Job 與 pipeline」），不改程式、不算一輪，回到第 1 步。同一個 job 再失敗而且停在同一步，停下回報 |
| `script_failure`，同一個 job 在目標分支最近的 pipeline 也失敗（`glab api "projects/:id/pipelines?ref=<目標分支>&per_page=5"` 再查它的 jobs） | 目標分支本來就壞 | 不修，回報 job 名稱與目標分支的 pipeline 連結 |
| `script_failure`，其餘 | 這個 MR 造成 | 記下原因（下一節），再進第 4 步 |

### 分析原因、想出解決方案：設計有問題、沒想清楚，還是忘了執行

照 `rules/errors-once.md`：同一個錯誤可以出現一次，不可以出現兩次。每個「這個 MR 造成」的失敗，在進第 4 步修正之前，先分析原因並想出「怎麼做才不會再發生」。問「PR 前，抓得到這個錯的檢查有沒有跑？」，依序判斷，第一個成立的就是類別（類別歸入三類根因：設計有問題、沒想清楚、忘了執行）：

| 順序 | 條件 | 類別 |
|---|---|---|
| 1 | 失敗的 job 在 `pr-checklist.md` 沒有對應項目 | `missing-in-checklist`：清單沒有 |
| 2 | 有對應項目，但 PR 前的回覆沒有這一項的實際輸出（沒跑、寫「未跑」而本機跑得了），或輸出之後又改了程式沒重跑 | `skipped-step`：忘了執行 |
| 3 | 有跑、輸出已經看得出失敗，或預期值與 issue 的 spec 不符，仍開了 MR | `wrong-logic`：想的不對 |
| 4 | 有跑、本機通過，CI 的同一個 job 失敗 | `local-ci-mismatch`：本機與 CI 不一致 |

- 判斷依據是 PR 前的回覆，或 MR 描述 Evidence 裡的前置檢查摘要行（規則要求每項都貼）。兩處都沒有紀錄時記 `unknown`，不猜
- 第 4 步修正後同一個 job 的第一個錯誤行沒變，另記一筆 `wrong-fix`：修正方向錯
- 環境失敗記 `env`，目標分支本來就壞記 `base-broken`
- 解決方案要實作，不只是記下來：把它放進 repo 或設定庫的檔案（`pr-checklist.md`、情境清單的規則、腳本、hook），用一般的 MR 流程提交。方案有多種做法、而且會改規則或設定時，先列方案請使用者決定
- 方案強度與各欄位的意思見 `rules/errors-once.md`
- 記錄：`python D:/claude-config/skills/ci-fix/log_failure.py add --repo "<repo 路徑>" --mr <iid> --job <job> --type <種類> --category <類別> --evidence "<看到了什麼>" --solution "<怎麼做才不會再發生>" --level <強度> --where <檔案> [--quote "<寫進檔案的一句>"] [--scenario "<該補進情境清單的情境>"] [--fix <sha>]`。`wrong-logic` 要填 `--scenario`
- 同一個 `--type` 第二次出現，代表上次的方案沒擋住：腳本印出上次的方案，並拒絕強度沒有更高的。先分析為什麼沒擋住，再選更強的；上次已是 `hook` 還發生，查 hook 為什麼沒觸發
- 失敗的是審查本該抓到的（改到 `.c`／`.h`，MR 描述有審查紀錄卻沒提到）：另記一筆 `--stage fw-reviewer`，下次審查開工前會讀到
- 看哪一種錯誤重複最多：`python D:/claude-config/skills/ci-fix/log_failure.py summary [--repo "<repo 路徑>"] [--category <類別>]`
- 記錄檔在 `D:\claude-config\logs\ci-failures.jsonl`，每台電腦各自一份，不進 repo

## 4. 修正

1. 失敗 job 對應 `pr-checklist.md`（位置見 `auto-commit-push-mr.md` 的「PR 的時機」）的哪一項（清單的每一項都標了對應的 job 名稱）；沒有清單的 repo 讀 `.gitlab-ci.yml` 找那個 job 的 `script`。照那個指令在本機重現，確認本機也失敗；本機通過而 CI 失敗時，差別（工具版本、環境變數、路徑）就是要查的原因
2. 判斷錯在哪一邊，依據是 issue 的 spec 與手冊（`design-basis.md`）：測試的預期值與 spec 不符才改測試，不依這次輸出調整預期值
3. 修正的做法：
   - 要改 `.c`／`.h`（正式程式或測試）：照 `references/subagent-dispatch.md`（交派前先讀整份）開新的 `fw-test-writer`（缺測試或測試有錯，先紅）或 `fw-code-writer`（再綠），prompt 寫失敗 job 的 log 摘要、本機重現的輸出、相關檔案與行號。修完開新的 `fw-reviewer` 看這輪的修正 diff，MR 描述的審查 commit SHA 更新成最後的程式
   - 不改 `.c`／`.h`（`.gitlab-ci.yml` 的 `changes:` 清單、文件、設定）：主對話直接改
   - `toolkit:*` 失敗（ci-common 副本被改）：還原副本，`git checkout origin/<目標分支> -- <被改的路徑>`；改動是刻意的，就要改 ci-common，停下回報
   - `commit-msg:lint` 失敗：要改寫已推的 commit 訊息，等於 force push，未授權；停下回報，列出不合格的 commit
4. 修正的標準：失敗的檢查照原本的條件通過。測試、門檻、baseline、`allow_failure`、job 的 `rules` 都維持原樣；做不到就停下回報，不改檢查讓它過

## 5. push

1. 先在本機跑 `pr-checklist.md` 與改到的路徑有關的項目，全部通過才 push：每一輪 push 都重跑一次 MR pipeline，本機先擋掉才不會白跑
2. 新 commit（不 amend、不 force push），格式照 `commit-message-style.md`，一輪一筆；push 同一條分支
3. 取得新的 head sha，回到第 1 步（`--sha` 帶新的）

## 6. 確認都通過，再合併

五項都成立才合併，任何一項不成立就不合併，回報原因。只改文件的例外照 `auto-commit-push-mr.md`：第 1 項在 MR 全部是文件、或通過後只再推了文件時不檢查；第 5 項在目標分支只多了文件時不檢查。

1. 這個 head sha 的 pipeline `status` 是 `success`，且 `failed_jobs` 沒有 `allow_failure` 為 `false` 的 job（`allow_failure` 為 `true` 而失敗的 job，寫進回覆）
2. `glab api "projects/:id/merge_requests/<iid>"` 的 `merge_status` 是 `can_be_merged`
3. 來源分支現在的 head 就是第 1 項測過的 sha（別人在監看期間 push 過就不合併，回到第 1 步監看新的）
4. 起點記錄沒有人工項目
5. 目標分支沒有在 MR 開出後前進：`git fetch origin` 後，`git merge-base --is-ancestor origin/<目標分支> origin/<來源分支>` 的結束碼是 0。這個 repo 的 `workflow:` 擋掉 MR pipeline，pipeline 測的是來源分支本身；目標分支前進時，合併出來的程式沒有被測過

第 5 項不成立時：在來源分支的 worktree 執行 `git merge origin/<目標分支>`（不 rebase、不 force push），有衝突就停下回報；沒有衝突就跑 `pr-checklist.md` 相關項目、push，回到第 1 步監看新的 sha。這一輪不算修正輪數。

檢查與合併一律用腳本做，不自己下合併的 API（自己下時，檢查沒過而指令寫在同一行仍會照樣合併）：

```
python D:/claude-config/skills/ci-fix/merge_mr.py <iid> --sha <測過的 head sha> --no-manual-items [--project <專案 id>]
```

- `--no-manual-items` 代表第 4 項：起點記錄有人工項目時不執行這支
- 其餘四項與只改文件的例外由腳本檢查，任一項 `FAIL` 就不合併；全部 `PASS` 才帶 `sha` 與 `should_remove_source_branch=true` 合併，並確認 `state` 是 `merged`。只改文件的 MR 合併後，腳本取消來源分支還沒跑完的 pipeline
- 結束碼 0 才進第 7 步；1 照 `FAIL` 那一項處理；3 是 glab 失敗（包括 GitLab 拒絕合併），停下回報
- `--dry-run` 只檢查不合併

## 7. 確認 MR 已合併，再清理 worktree 與分支

`state` 不是 `merged` 就不清理（pipeline 通過只代表可以合併；停下回報或通過後不合併的情況，worktree 和分支都要留給後續處理）。先確認，再照 `worktree-cleanup.md` 刪：

1. 確認合併：`glab api "projects/:id/merge_requests/<iid>"` 的 `state` 是 `merged`，`merge_commit_sha`（或 `squash_commit_sha`）有值
2. `git fetch`，把本機的目標分支快轉到 remote（做法見 `worktree-cleanup.md`），再確認三件事：`git status` 沒有未 commit 的變更、`git cherry <目標分支> HEAD` 沒有 `+`、目標分支已在 remote
3. 都成立：`git worktree remove <路徑>`，再 `git branch -d <分支>`（不用 `-D`）。remote 的來源分支由 MR 合併時移除（`should_remove_source_branch`），用 `git ls-remote --heads origin <分支>` 確認已不在；還在而且 `git cherry` 沒有 `+` 時才用 `git push origin --delete <分支>`（`claude-config` 例外：照 `claude-config-github-mirror.md`，不用這個指令）
4. 任何一項不成立：不刪，回覆寫出還剩什麼沒做
5. MR 的目標不是預設分支（例如 `AB_Bank`、`LoRa_Collision`、`LoRa_Security`、`Auto_Update`）時：關掉 MR 描述裡每個 `Closes` 的 issue，並拿掉 `integrated` label
6. 回覆寫出：這個 MR 失敗過幾次、每次的原因類別與判斷依據；MR 已合併、刪了哪些 worktree 與分支（本機、remote），以及「合併後目標分支與 tag 的 pipeline 沒有在這個對話監看（`release:version`、發行映像只在合併後才跑），下次對話開始時查」

## 停下回報

任何一項成立就停止 push，回覆寫出：MR 連結、每一輪失敗的 job 與修正的 commit、現在卡在哪裡、需要使用者決定什麼。

- 已修 3 輪，pipeline 還是失敗（3 輪是使用者 2026-11-27 的選擇，沒有規格依據；每輪 push 都重跑 CI）
- 修正後同一個 job 失敗，而且第一個錯誤行和上一輪相同：修正方向沒有作用到
- 需要 force push、動受保護分支、改 ci-common
- 錯在目標分支、或需要硬體上確認
- 修正會超出這個 MR 的範圍（改到別張 issue 的行為）
