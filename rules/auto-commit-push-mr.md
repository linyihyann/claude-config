# commit、push、MR 由 Claude 直接做

工作做完要提交時，commit、push、開 MR、合併 MR 都由 Claude 直接執行，不用先列清單等使用者確認：

- 用 glab 開 MR、合併 MR、查 pipeline 前，先讀 `D:\claude-config\references\glab.md`（API 路徑、會回 404 的指令、JSON 欄位名稱）
- 照 repo 的流程走：在預設分支或受保護的分支上時，先開 feature 分支，再 commit、push、開 MR
- commit 訊息、MR 的標題與描述不寫 Claude、AI 這類字眼，只寫改了什麼、為什麼改（使用者 2026-11-10 要求）
- commit 訊息照 `commit-message-style` 記憶的格式；一筆 commit 只放同一件事，不相關的變更分開 commit
- 一件工作開一個 MR，不是一個 commit 開一個 MR：同一件工作（或同一個對話裡相關的幾件小事）的 commit 累積在同一條分支，全部做完才 push、開 MR。commit 照上一條分開，MR 不分開
- 開 MR 時就設定「pipeline 通過後自動合併」，不在對話裡等 CI：`glab api -X PUT "projects/:id/merge_requests/<iid>/merge" -f merge_when_pipeline_succeeds=true -f should_remove_source_branch=true`。設定前確認沒有衝突（`merge_status` 是 `can_be_merged`）；pipeline 沒通過時 GitLab 不會合併。repo 沒有 CI 時直接合併
- 分支改到 `.c`／`.h` 時，開 MR 前先照 `fw-review` 的「自動執行」審查（整個審查交給新的 subagent；寫測試、寫正式程式也各由獨立的 subagent 做，commit／push／開 MR 由主對話做，分工見 `coding-rules-skill.md`）；有沒修的必須修正、需人工對照手冊、要在硬體上確認的項目時，開 MR 但不設定自動合併，在回覆裡列出來。原因：寫程式的對話已經認定自己的做法是對的，換一個沒看過對話的審查比較容易看出問題；硬體相關的判斷 Claude 看不到電路圖，要人看（使用者 2026-11-16 授權）
- PR 的時機：下面全部成立才 commit、push、開 MR，一件工作只做一次
  - 測試都通過（看寫正式程式的 subagent 回報的實際輸出）；沒改 `.c`／`.h` 的工作免這項與下一項
  - `fw-review` 跑完，必須修正都修好；修完後請審查的 subagent 再看修正的 diff，因為 MR 描述寫的審查 commit SHA 要和最後的程式一致
  - repo 的前置檢查都跑過、沒有失敗：repo 有 `docs/agents/pr-checklist.md` 就逐項執行，每項的實際輸出寫進回覆，失敗的修好再開；沒有清單的 repo，讀 `.gitlab-ci.yml` 與它 include 的範本，列出 check／verify／lint 階段本機跑得了的 job 先跑過，並在回覆建議補清單。跑不了的項目寫「未跑」與原因，不寫成通過
  - 同一件工作的其他改動（文件、設定）都做完：MR 開了再推會重跑 CI，合併到發行約 70 分鐘
  - 不在下面情況開 PR：每做完一筆 commit 就開、審查還沒跑完或要修的還沒修完就開（自動合併可能在修正推上去前合併舊版）
  - 審查留下需人工對照手冊、要在硬體上確認的項目時，仍照時機開 MR，但不設定自動合併，把這些項目寫進 MR 描述與回覆
  - 開 MR 前查記憶裡有沒有要寫進這個 repo 下一個 MR 的事項（例如 `Closes #N`）
- 對話開始、或要在同一個 repo 開新工作時，先查自己之前開的 MR：已合併的，照 `worktree-cleanup.md` 刪本機的 worktree 和分支；pipeline 失敗而沒合併的，在回覆裡說明失敗的 job，修好再 push 同一條分支
- 合併後把用完的 worktree、本機分支、remote 分支都刪掉（見下面「沒有用的分支」與 `worktree-cleanup.md`）
- 做完在回覆裡寫出：每筆 commit 的標題、包含的檔案、推到哪條分支、MR 的連結、已合併或已設定通過後自動合併
- 不在授權範圍內、仍要先問使用者的：不經 MR 直接推到受保護的分支、force push、刪除還有用的分支。這些會改到別人在用的分支，或做了很難復原
- 工作樹裡有不是這次工作改的檔案時，不放進 commit，在回覆裡說明還留著哪些檔案

## Issue

GitLab issue 的操作也由 Claude 直接做（issue 開在哪個 project、label 的意思見各 repo 的 `docs/agents/issue-tracker.md`）：

- 開 issue：`to-spec`、`to-tickets` 產出的草稿，先給使用者看過、確認一次，再直接開；搬待辦時一份文件確認一次，整份一起開
- 更新 issue 內文、留言、加或拿掉 label：直接做，不用問
- issue 的標題、內文、留言、label 不寫 Claude、AI、agent 這類字眼：issue 是整個團隊看的，只寫要做什麼、怎麼驗證，不寫由誰或什麼工具做（使用者 2026-11-10 要求）
- 關 issue：只透過 MR 描述寫 `Closes #N`，MR 合併時由 GitLab 關掉；不直接關 issue。這樣每個關掉的 issue 都對得到解決它的 MR

## 卡住的 CI job

卡住的 CI job 或 pipeline，Claude 直接取消再 retry，不用問：

- 判斷卡住：job 跑的時間遠超過同一個 job 以前成功時的時間（用 `glab api "projects/:id/jobs?scope[]=success"` 查），而且 log 最後一段一直沒有新輸出。只有一項成立時（例如跑得比較久，但 log 還在動），不取消
- 取消與 retry：`glab api -X POST "projects/:id/jobs/<id>/cancel"`、`.../jobs/<id>/retry`；整條用 `.../pipelines/<id>/cancel`、`.../pipelines/<id>/retry`
- 會發行版本的 job（例如 `release:version`）被取消、又沒有較新的 pipeline 接手時，retry 它，確認版本有發出去
- 回覆裡寫出：取消了哪些 job、為什麼判斷卡住（跑了多久、以前多久、log 停在哪）、retry 後的 job id
- 同一個 job retry 後又在同一步卡住，就不再 retry，在回覆裡寫出卡住的位置，請使用者到 runner 上處理
- 自動模式的權限檢查會擋下取消 job 的指令，`settings.json` 的 `autoMode.allow` 要有允許 `glab api -X POST .../cancel`、`.../retry` 的說明（設定內容見 `permissions-settings.md`）

原因：卡住的 job 會一直占著 D182 上的 runner，後面的 pipeline 都要等；使用者要求卡住的 pipeline 直接取消、retry，不用問。

## 沒有用的分支

沒有用的分支（本機或 remote）直接刪除，不用問。「沒有用」要同時符合：

- 每個 commit 都已經在目標分支裡：`git cherry <目標分支> <分支>` 沒有 `+`（目標分支以 remote 上的為準，例如 `origin/main`）
- 不是長期分支：`main`、`master`、`AB_Bank`、`LoRa_Collision` 這類主線，以及受保護的分支，不刪
- 記憶裡沒有寫明要留著（例如 `cmc-test-auto-version-stays-unmerged`）

刪除方式：本機用 `git branch -d`（不用 `-D`，沒合併時 git 會拒絕），remote 用 `git push origin --delete <分支>`。有任何一項不符合就不刪，在回覆裡寫出那個分支還有哪些 commit 沒進目標分支。刪了哪些分支寫在回覆裡。

原因：使用者授權 commit、push、開 MR、合併 MR、刪除沒有用的分支、上面「Issue」一段的操作都由 Claude 直接做，不用確認。一個 MR 合併到發行要跑分支、AB_Bank、tag 三條 pipeline（約 70 分鐘），每個 commit 開一個 MR、在對話裡等 CI 很浪費時間，所以一件工作一個 MR，開 MR 時設定通過後自動合併。2026-11-19 ci-common 改 `toolkit/` 後漏更新校驗碼表，MR 的 pipeline 才失敗；CI 的檢查多半本機跑得了，所以開 MR 前先照 repo 的前置檢查清單跑過。
