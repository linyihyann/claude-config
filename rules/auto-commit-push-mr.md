# commit、push、MR 由 Claude 直接做

工作做完要提交時，commit、push、開 MR、合併 MR 都由 Claude 直接執行，不用先列清單等使用者確認：

- glab 的指令、API 路徑、會回 404 的情況、JSON 欄位名稱都在 `D:\claude-config\references\glab.md`，開 MR、合併 MR、查 pipeline 前先讀；這份規則只寫決定，不重寫指令
- 照 repo 的流程走：在預設分支或受保護的分支上時，先開 feature 分支，再 commit、push、開 MR
- commit 訊息、MR 的標題與描述不寫 Claude、AI 這類字眼，只寫改了什麼、為什麼改（使用者 2026-11-10 要求）
- commit 訊息照 `C:\Users\02172\.claude\projects\C--Users-02172\memory\commit-message-style.md` 的格式（這份記憶只在家目錄的對話載入，其他專案要自己讀）；一筆 commit 只放同一件事，不相關的變更分開 commit
- MR 描述照 `pr` skill 寫（最後一段「韌體專案的補充」說明欄位與填法）；改到 `.c`／`.h` 的分支，描述最後接 `fw-review` 的審查紀錄
- 一件工作開一個 MR，不是一個 commit 開一個 MR：同一件工作（或同一個對話裡相關的幾件小事）的 commit 累積在同一條分支，全部做完才 push、開 MR。commit 照上一條分開，MR 不分開。用 `/implement-spec` 做的一份 spec 算一件工作：所有 ticket 合進同一條整合分支，開一個 MR（使用者 2026-11-27 決定：每個 MR 合併到發行約 70 分鐘，一張 ticket 一個 MR 時，後面的 ticket 要等前一張合併）
- 開 MR 時不設定「通過後自動合併」。開出後載入 `ci-fix` skill，用背景指令監看這個 MR 的 pipeline（等待不占對話 token）：全部通過、沒有衝突，才由 Claude 用 `skills/ci-fix/merge_mr.py` 合併；失敗時讀 log、修正、push 同一條分支，最多 3 輪；確認 MR 已合併後，才清理 worktree 與分支。repo 沒有 CI 時開出後直接合併。流程、停止條件、回報內容都寫在 `skills/ci-fix/SKILL.md`。`hooks/remind_ci_fix.py` 在 MR 開出後提醒這件事，看到提醒就照做。原因：使用者 2026-11-27 要求 pipeline 都通過、確認過再合併，失敗時自動修到通過；自動合併設定在 push 新 commit 後會不會保留沒有查證，也不保證合併的是測過的那一版
- 只改文件的變更不等、不重跑 pipeline（使用者 2026-12-25 決定）。「文件」指 `.md`、`.html`、圖片檔，以及發行 commit 改的 `CHANGELOG.md`、`VERSION`；用 `git diff --name-only` 列出檔案，有任何一個其他檔案就不適用：
  - MR 的全部改動只有文件：開出後不監看，直接執行 `merge_mr.py`（它在 `merge_status` 是 `can_be_merged` 時帶 `sha` 合併，再取消這個 MR 來源分支還在跑或排隊的 pipeline）。GitLab 因為 pipeline 沒通過而拒絕合併時，照上一條監看
  - 目標分支在 MR 開出後只多了文件：不併入、不重跑，直接合併
  - pipeline 通過後來源分支只再推了文件：不等新的 pipeline，帶新的 head `sha` 合併
  - 下一條的不合併情況照舊；合併後目標分支自己觸發的 pipeline 不取消（發行在那一條）
  - 原因：引擎測試每段 13～60 分鐘，只改文件時等它沒有意義。代價：CI 若有檢查文件的 job，錯誤到合併後才發現
- 不合併的情況：審查留下沒修、也沒另開 issue 追蹤的必須修正（處理欄寫「另開 #N」的不擋，使用者 2026-12-18 決定）、需人工對照手冊、要在硬體上確認的項目（條件以 `fw-review/after-review.md` 的「自動執行時要不要合併」為準）。這時仍照下面的時機開 MR、監看 pipeline，但通過後不合併，把這些項目寫進 MR 描述與回覆。原因：硬體相關的判斷 Claude 看不到電路圖，要人看（使用者 2026-11-16 授權）
- 分支改到 `.c`／`.h` 時，開 MR 前先照 `fw-review` 的「自動執行」審查（整個審查交給新的 subagent；寫測試、寫正式程式、commit／push／開 MR 的分工見 `coding-rules-skill.md`）。原因：寫程式的對話已經認定自己的做法是對的，換一個沒看過對話的審查比較容易看出問題
- PR 的時機：下面全部成立才 push、開 MR，一件工作只做一次。commit 在審查之前先做在 feature 分支（還不 push）：審查紀錄對的是 commit SHA，`check_headers.py` 也只看已 commit 的內容（使用者 2026-12-22 決定）
  - 測試都通過（看寫正式程式的 subagent 回報的實際輸出）；沒改 `.c`／`.h` 的工作免這項與下一項
  - `fw-review` 跑完，必須修正都修好；修完後請審查的 subagent 再看修正的 diff，因為 MR 描述寫的審查 commit SHA 要和最後的程式一致；審查之後只改註解或 `.md` 時不用補審，由 `open_mr.py` 比對去掉註解後的程式（使用者 2026-12-24 決定）
  - repo 的前置檢查都跑過、沒有失敗：repo 有前置檢查清單就逐項執行（清單先找 repo 內的 `docs/agents/pr-checklist.md`，沒有時讀 `D:\claude-config\repos\<主 repo 的資料夾名>\<目標分支>\pr-checklist.md`；worktree 的資料夾名每次不同，主 repo 用 `git rev-parse --git-common-dir` 找，`open_mr.py` 照這個順序找），每項的實際輸出（摘要行）寫進回覆，也寫進 MR 描述的 Evidence，失敗的修好再開（MR 描述留著紀錄，`ci-fix` 在新對話接手時才分得出「忘了執行」與「想的不對」）；沒有清單的 repo，讀 `.gitlab-ci.yml` 與它 include 的範本，列出 check／verify／lint 階段本機跑得了的 job 先跑過，並在回覆建議補清單。跑不了的項目寫「未跑」與原因，不寫成通過
  - 同一件工作的其他改動（文件、設定）都做完：MR 開了再推會重跑 CI，合併到發行約 70 分鐘
  - 審查還沒跑完、或要修的還沒修完時不開 MR：MR 開了就會跑 CI，修正推上去又要重跑
  - 開 MR 前查記憶裡有沒有要寫進這個 repo 下一個 MR 的事項（例如 `Closes #N`）
- 能機械判斷的項目由腳本檢查，開 MR 也走腳本：載入 `open-mr` skill，先用 `open_mr.py check` 檢查 MR 描述檔，沒有 FAIL 才用 `open_mr.py create` push 並開 MR，不直接用 `glab mr create` 或 `glab api` 開。腳本確認審查紀錄的 SHA 之後沒改過程式（註解與 `.md` 除外）、前置檢查每項都有輸出而且之後沒改過程式、描述沒有範本佔位與 Claude／AI 字眼、工作樹的狀態；不確認輸出的內容對不對，那一項仍看 subagent 回報的實際輸出。原因：上面的時機只是規則文字，會忘了執行（例如漏更新校驗碼表、輸出之後又改了程式沒重跑），`errors-once.md` 規定忘了執行優先用腳本
- 對話開始、或要在同一個 repo 開新工作時，先查自己之前開的 MR：已合併的，照 `worktree-cleanup.md` 刪本機的 worktree 和分支；目標不是預設分支時，關掉 MR 描述裡每一個 `Closes` 的 issue，並拿掉 `integrated` label（`/implement-spec` 開的 MR 會一次列好幾張 ticket，MR 合併時對話早已結束）；pipeline 失敗而沒合併的，照 `ci-fix` skill 處理（說明失敗的 job，修好再 push 同一條分支）；通過而沒合併的（對話在合併前結束），照 `ci-fix` 第 6 步確認後合併
- 同時查已合併的 MR 之後，目標分支與最近 tag 的 pipeline（指令見 `glab.md` 的「合併後的 pipeline」）：`release:version` 與發行映像只在合併後才跑，MR 的 pipeline 測不到。失敗、被取消或卡住的，在回覆裡寫出失敗的 job；卡住的照 `stuck-ci-jobs.md`，失敗的另開 MR 修。原因：使用者 2026-11-27 決定不在對話裡等合併後的 pipeline（約 70 分鐘），改在下次對話開始時查
- 同時看這個 repo 最近一次排程的 `test:mutation`：MR pipeline 不跑 mutation，結論只來自排程。basestation、bootloader、controller 由 `SessionStart` hook `check_mutation_schedules.py` 檢查，看對話開頭的輸出，標「需要處理」（包括沒檢查成功）時才用指令查（`glab.md` 的「排程的 mutation」）；其他 repo 直接用指令查。排程沒有啟用、最近沒跑過、被取消或失敗時，在回覆裡寫出來；失敗時寫出哪幾個 mutant 不符合（`SURVIVED`、`COLLATERAL`、`TIMEOUT`），再開 MR 處理。原因：mutation 只由排程檢查（使用者決定），排程停了不會有人察覺
- 合併後把用完的 worktree、本機分支、remote 分支都刪掉，沒有用的分支也直接刪，不用問（條件與做法見 `worktree-cleanup.md`）
- 做完在回覆裡寫出：每筆 commit 的標題、包含的檔案、推到哪條分支、MR 的連結、pipeline 的結果、已合併或沒合併的原因
- 不在授權範圍內、仍要先問使用者的：不經 MR 直接推到受保護的分支、force push、刪除還有用的分支。這些會改到別人在用的分支，或做了很難復原
- `git add` 一律列明路徑，commit 後用 `git show --stat` 確認只含這次的檔案。工作樹裡有不是這次工作改的檔案時，不放進 commit，在回覆裡說明還留著哪些檔案

## Issue

GitLab issue 的操作也由 Claude 直接做（issue 開在哪個 project、label 的意思見各 repo 的 `docs/agents/issue-tracker.md`，沒有時讀 `D:\claude-config\repos\<主 repo 的資料夾名>\issue-tracker.md`）：

- 開 issue：`to-spec`、`to-tickets` 產出的草稿，先給使用者看過、確認一次，再直接開；搬待辦時一份文件確認一次，整份一起開
- 開 issue 一律交 `issue-writer`（Sonnet／medium，`agents/issue-writer.md`）：主對話照舊擬草稿、取得需要的確認，再交派，不自己下 `glab issue create` 或 `glab api` POST；`hooks/check_issue_create.py` 擋下其他對話與 agent。使用者 2026-12-30 指定
- 更新 issue 內文、留言、加或拿掉 label：直接做，不用問
- 開 issue 時（`to-spec`、`to-tickets`、審查建議修正另開的都算），除了原本的 label，再加分支名稱的 label：這張 issue 的改動要合併進去的目標分支，label 名稱和分支完全相同（例如 `AB_Bank`、`LoRa_Security`、`Auto_Update`、`LoRa_Collision`、`main`）。取目標分支是因為開 issue 時功能分支還不存在。要合併進好幾條分支時每條各加一個；目標分支還沒決定時先問使用者；project 沒有這個 label 時先建。原因：使用者 2026-12-23 要求開 ticket 時除了原有的 label 還要加上分支名稱
- controller、basestation、bootloader 的 bug issue 再加一個來源 label，只加一個：`found:host-test`（主機端測試）、`found:review`（審查）、`found:ci`、`found:hardware`（實機）、`found:field`（現場）。標的是第一次在哪裡發現，不是哪裡造成。依據要能寫進 issue 內文；看不出來就不加，不猜。不是 bug 的 issue（新功能、實驗、實機驗證工作）不加。原因：要比較「實機、現場才發現」的比例有沒有下降（ci/firmware-workflow#53）
- issue 的標題、內文、留言、label 不寫 Claude、AI、agent 這類字眼：issue 是整個團隊看的，只寫要做什麼、怎麼驗證，不寫由誰或什麼工具做（使用者 2026-11-10 要求）
- 關 issue：只透過 MR 描述寫 `Closes #N`，MR 合併時由 GitLab 關掉；不直接關 issue。這樣每個關掉的 issue 都對得到解決它的 MR。例外：併進另一張 issue 的，內容搬過去、留言「併入 #N」後由 Claude 直接關（使用者確認過合併方案）；MR 的目標不是預設分支（例如 `AB_Bank`、`LoRa_Collision`、`LoRa_Security`、`Auto_Update`）時 GitLab 不會關，合併後由 Claude 關掉 MR 描述裡 `Closes` 列的 issue（見上面「對話開始」一條）；只做實測、沒有 MR 的 issue，每條驗收條件都有實測紀錄（留言寫明受測的 commit）、使用者看過結果同意後，由 Claude 直接關（見 `skills/issue-bench/SKILL.md`；原因：沒有改動可以開 MR，不關會一直累積）

## 卡住的 CI job

卡住的 CI job 或 pipeline，Claude 直接取消再 retry，不用問。怎麼判斷卡住、取消與 retry 的步驟、回覆要寫什麼，讀 `D:\claude-config\references\stuck-ci-jobs.md`；指令在 `glab.md` 的「Job 與 pipeline」。

原因：使用者授權 commit、push、開 MR、合併 MR、刪除沒有用的分支、上面「Issue」一段的操作都由 Claude 直接做，不用確認。一個 MR 合併到發行要跑分支、AB_Bank、tag 三條 pipeline（約 70 分鐘），每個 commit 開一個 MR、在對話裡等 CI 很浪費時間，所以一件工作一個 MR，開 MR 後由背景監看（`ci-fix`），通過再合併。CI 的檢查多半本機跑得了，所以開 MR 前先照 repo 的前置檢查清單跑過。指令只放 `glab.md`、刪分支的條件只放 `worktree-cleanup.md`、卡住 CI 的步驟拆到 `stuck-ci-jobs.md`，同一件事不在兩處各寫一次。卡住的 job 占著 D182 上的 runner，後面的 pipeline 都要等，所以使用者要求卡住的 pipeline 直接取消、retry，不用問。

清單與 issue tracker 設定放 claude-config 的原因：使用者 2026-12-15 決定（只有使用者一個人使用）。basestation、bootloader、controller 的 `docs/agents/` 被 `.git/info/exclude` 排除，新 worktree 沒有這些檔案，`open_mr.py` 找不到清單就只給 INFO，前置檢查的機械檢查會被跳過。`ci-common`、`firmware-workflow` 的清單進版控，維持在 repo 內。
