# 權限設定：做錯收不回來的事寫成規則

`~/.claude/settings.json` 是每台電腦各自一份，不會跟著這個 repo 同步。repo 的 `settings.json` 是新電腦的範本：`install.ps1` 只在本機沒有這個檔時複製，不覆蓋既有的。要新增或拿掉權限規則、hook 時，先更新這份，再改本機的 `settings.json` 和 repo 的範本；只適用某一台電腦的描述（例如 D182 是 CI runner 主機）不放進範本。

## 判斷要不要寫規則

看「Claude 做錯一次，能不能復原」：

- 能復原的（改程式、改文件、git 可以 revert 的變更）：交給 auto mode 判斷，不另外寫規則
- 收不回來的（讀出密鑰讓它留在對話紀錄裡、刪掉沒 commit 的變更、把資料送到外部）：寫成 `permissions.deny`，或用 hook 先詢問。deny 規則在 auto mode 之前檢查，比對到就擋下，不靠 auto mode 判斷
- 一定要做到的檢查（禁用函式、排版）：寫成 hook，失敗時回結束碼 2，Claude 才會回去修；回 1 會被當成完成

## 目前的設定

- `permissions.deny`
  - `Read(~/.ssh/**)`：SSH 私鑰
  - `Read(//c/GitLab-Runner/config.toml*)`：runner 的 token，備份檔 `config.toml.bak*` 裡也有，所以用 `*` 一起擋
  - Windows 的絕對路徑要寫成 `//c/...`；`//C:/...`、`C:\\...` 都比對不到（2026-11-16 在 D182 實測）。同一條規則也會擋住 shell 的 `cat`
- `autoMode.environment`：寫明 10.10.2.6 的 GitLab、`D:\claude-config`、`D:\handoff`、`D:\references`、`D:\01. Project` 是信任的位置，以及 D182 同時是 CI runner 主機
- `autoMode.allow`：用 `glab api` 取消、retry 卡住的 job 和 pipeline（依 `auto-commit-push-mr.md` 的「卡住的 CI job」與 `references/stuck-ci-jobs.md`）；開 MR、確認 pipeline 通過後合併 MR（依同一份的授權）；MR 合併進非預設分支（`AB_Bank`、`LoRa_Collision`）後，用 glab 在已修正的 issue 留言並關閉（GitLab 不會自動關，使用者 2026-11-20 要求加入）
- `autoMode.soft_deny`：使用者沒有在這次對話要求時，不改 `C:\GitLab-Runner` 底下的設定和服務
- `PostToolUse` hook `hooks/remind_ci_fix.py`（matcher `Bash|PowerShell`）：`glab mr create`、用 API 建立 MR、`open_mr.py create` 成功之後，把「載入 `ci-fix`、啟動監看」，以及「有審查回報時，核對建議修正表的處理欄都寫了已修正、另開 #N 或不修的原因，要開的 issue 都已開出」放進對話（2026-11-30 加後半：Claude 處理審查結果時沒讀 `after-review.md`，漏了另開 issue；`fw-reviewer` 是背景 subagent，完成時沒有 hook 可掛，所以放在開 MR 之後，那時補開 issue、更新 MR 描述不用新 commit）。hook 只能提醒，不能代替 Claude 啟動輪詢或開 issue；原因：`auto-commit-push-mr.md` 開 MR 後要啟動 `ci-fix` 這條只是規則文字，會被漏掉（使用者 2026-11-27 同意加入）
- `SessionStart` hook `hooks/check_mutation_schedules.py`：開工時查三個專案、四個 mutation 排程（basestation 5、bootloader 6、controller 7 與 10〔`LoRa_Security`〕），停用沒標記、標記過期、超過 2 天沒跑、被取消或失敗、GitLab 查不到時標出「需要處理」。只讀 GitLab，不改任何東西，`timeout` 設 30 秒（三個專案平行查，每次 glab 呼叫上限 8 秒）。原因：排程停了沒人發現已出現兩次（2026-11-20、2026-11-30），規則文字擋不住（使用者 2026-11-30 決定，firmware-workflow #17）
- `Stop` hook `hooks/check_reply_language.py`：每一輪結束時檢查最後一則回覆，去掉程式碼、網址、路徑後有英文字母卻沒有任何中文字，就擋下並要求用中文重寫；重寫的那一次不再檢查，hook 本身出錯時放行。只擋整則英文是使用者決定的門檻，分不出簡體與繁體。原因：回覆用中文只寫在規則裡會被忘記
- `PreToolUse` hook `hooks/check_review_cwd.py`（matcher `Skill`）：`fw-reviewer` 呼叫 `code-review` 時，核對參數的 `repo=<路徑>`（路徑含空白時加引號；沒加引號時取到字串結尾）等於 subagent 目前資料夾的 git 根目錄，不同或沒寫就擋下（結束碼 2），訊息說明改成逐行審 diff 並在回報寫「code-review 未跑」。只管 `agent_type` 是 `fw-reviewer` 的呼叫，主對話與其他 subagent 不受影響；hook 本身出錯時放行。原因：`fw-reviewer` 在 2026-12-04（ci-common !31）、2026-12-05 兩次都在 basestation 的資料夾執行 `code-review`，審不到 ci-common 的分支；第一次的方案是清單（checklist 層），沒擋住，第二次改成 hook（使用者 2026-12-05 要求要有效的做法）
- `PreToolUse` hook `hooks/check_scratch_location.py`（matcher `Bash|PowerShell`）：`fw-code-writer` 的指令把檔名含 `scratch_` 的暫存檔寫到 scratchpad 與 git 工作樹（repo、worktree、build 目錄）以外時擋下（結束碼 2），指令裡的 `cd` 與相對路徑會跟著解析；路徑含變數、`~` 或解析不了時放行，hook 本身出錯也放行。只管 `agent_type` 是 `fw-code-writer` 的呼叫，只認 `scratch_` 開頭的檔名。原因：定義檔第 4 條已規定暫存檔放 scratchpad，2026-12-07 統計 89 次紀錄仍有 40 個指令把 `scratch_*.log`、`scratch_done*.txt` 寫到 `D:/01. Project`（不同 worktree 的工作會讀到彼此的檔案），規則文字擋不住，所以升級成 hook（`errors-once.md`，firmware-workflow #39）
- `PreToolUse` hook `hooks/check_description_put.py`（matcher `Bash|PowerShell`）：`glab api` 對 `issues/<iid>`、`merge_requests/<iid>` 帶 `description` 欄位（或 PUT／PATCH 搭配 `--input`），以及 `glab issue update`、`glab mr update` 帶 `--description`／`-d`，擋下（結束碼 2），訊息指向 `tools/put_description.py`。合併、留言、關閉、改 label、開新的 issue／MR 放行；hook 本身出錯時放行。原因：2026-12-16 bootloader #35 的內文被 0 byte 的描述檔清空，GitLab 14.6 沒有內文版本可還原；原本只有 basestation 專案的記憶提醒，其他專案的對話看不到，規則文字擋不住忘了執行（`errors-once.md`），所以用腳本加 hook（使用者 2026-12-16 要求）
- `PreToolUse` hook `hooks/check_bash_source_edit.py`（matcher `Bash|PowerShell`）：`fw-code-writer`、`fw-test-writer`、`fw-mutant-writer`、`fw-reviewer` 的指令用 `sed -i`、`perl -i`、`>`／`>>`、`tee`、PowerShell 的 `Set-Content`／`Add-Content`／`Out-File`／`Tee-Object`／`[IO.File]::Write*` 寫 `.c`／`.h` 時擋下（結束碼 2），訊息要求改用 Edit／Write；目標在 scratchpad 底下（同一個指令裡指定的變數與 `cd` 會代進去判斷；`require_coding_rules.py` 對 scratchpad 的 `.c`／`.h` 也不檢查，2026-12-23 起，原因：驗證紅燈要用暫時的墊片，加入 hook 之後仍撞上 10 次）、主對話與其他 subagent 放行，hook 本身出錯也放行。只涵蓋這些寫法：在 python、awk 的指令裡自己寫檔的情況無法逐一列舉，由審查看 diff。原因：`require_coding_rules.py` 只在 Edit／Write 之前檢查有沒有載入規則，`coding-rules-skill.md` 規定改 `.c`／`.h` 一律用 Edit／Write，但 Bash 改檔會繞過檢查，規則文字擋不住（使用者 2026-12-17 決定擴充）
- `PreToolUse` hook `hooks/check_polling_sleep.py`（matcher `Bash|PowerShell`）：`fw-code-writer`、`fw-test-writer`、`fw-mutant-writer` 的指令裡，命令位置（`&&`、`||`、`;`、`|`、換行切開的片段，去掉開頭的 `do`、`then` 和 `powershell -Command`／`pwsh -c` 之後）第一個字是 `sleep`、`Start-Sleep`、`Wait-Process`、`until` 時擋下（結束碼 2），訊息說明改成前景執行，被系統轉到背景時等完成通知。主對話與其他 subagent 放行；grep、echo 的參數裡的 sleep 不擋，`python -c` 裡的 `time.sleep` 不在範圍；hook 本身出錯時放行。原因：三份定義檔都規定不用 sleep、until 輪詢，`fw-mutant-writer` 在 controller !138 仍用 sleep 等背景工作 3 次（2026-12-18 記錄為 `skipped-step`，方案強度 rule，記錄時寫明同一階段再發生就升級），規則文字擋不住忘了執行（`errors-once.md`；使用者 2026-12-19 同意加入）。`Wait-Process` 與剝掉 `powershell -Command` 是 2026-12-24 加的：2026-12-22 寫 mutant 時用 `powershell -Command "Wait-Process ..."` 等背景程序，原本的清單沒擋到
- `PreToolUse` hook `hooks/check_ctest_filter.py`（matcher `Bash|PowerShell`）：主對話與所有 subagent 的 `ctest -R`／`--tests-regex` 帶測試檔名或檔名去掉 `test_` 的模組名稱（`lora_link` 對 `test_lora_link.c`，2026-12-22 `fw-code-writer` 這樣寫，只比對完整檔名時沒擋到）、而且選不到那個檔案的全部測試函式時擋下（結束碼 2），訊息寫出選得到幾個與該用的函式名稱開頭。CTest 以函式名稱登記測試，函式名稱以檔名開頭的檔案照常放行；`-N` 只列名稱時放行；路徑含變數、引號不成對時放行，hook 本身出錯也放行。擋不到沒有對應測試檔的名稱（例如 basestation 2026-12-20 的 `-R test_lora_rx` 比對到 `test_uart` 的測試），那一類仍靠定義檔與教訓的文字。原因：拿檔名去篩出現 3 次（2026-12-15、2026-12-21、2026-12-22），前兩次的方案是規則與清單文字，照 `errors-once.md` 升級成 hook（使用者 2026-12-22 同意加入） 同一支也擋下 `fw-test-writer`、`fw-code-writer` 的 `host_test.py --all`（結束碼 2）：整組由主對話在開 MR 前跑一次。原因：定義檔原本預設跑整組，大型 repo 的例外靠 prompt 提醒，controller #208、#147（2026-12-23）兩次忘了寫；併進這一支，不讓每個指令多啟動一個行程（使用者 2026-12-23 同意）
- `PreToolUse` hook `hooks/check_local_mutate.py`（matcher `Bash|PowerShell`）：主對話與所有 subagent 的指令執行 `mutate.py` 而沒帶 `--coverage`、`--reach`、`--help` 時，回 `permissionDecision: ask` 詢問使用者；只提到檔名的指令（grep、git、`python -m`、heredoc 與引號裡的文字）放行；路徑放在變數裡、或用另一層 shell 啟動時看不出來，放行；hook 本身出錯時放行。用詢問不用擋下：使用者要求重跑某個 mutant 時還能跑。原因：mutant 只由排程跑，本機仍跑了 2 次（`fw-reviewer` 2026-12-04、bootloader 主對話 2026-12-22，後者照清單跑 277 個 mutant、估超過 20 小時），定義檔與清單文字擋不住（使用者 2026-12-22 要求所有專案都照這個規則）
- `PreToolUse` hook `hooks/check_whole_file_output.py`（matcher `Bash|PowerShell|Read`）：掛在 `agents/fw-mutant-writer.md` 的 frontmatter，不在 `settings.json`，只在這個 subagent 執行時觸發。`cat`、`Get-Content` 同一個指令整份印出的檔案合計超過 30000 個字元，或 `Read` 超過 30000 個字元的檔案而沒帶 `limit` 時擋下（結束碼 2），訊息說明改印哪些欄位；接管線、導到檔案、只取前後幾行時放行，hook 本身出錯時放行。30000 是 Bash 輸出的截斷上限。擋不到 python 腳本、grep、git diff 自己印出的大量內容，那一類仍靠定義檔的文字。原因：`fw-mutant-writer` 一次印出太多內容記錄了 12 次，方案都是紀錄與規則文字（使用者 2026-12-28 同意加入）。掛在 frontmatter 是因為放在 `settings.json` 時，每個對話的每次 `Read` 都要多等一個行程
- `PostToolUse` hook `check_after_edit.py`（matcher `Edit|Write`）除了禁用函式與排版，改 `tools/test/mutants/*.json` 之後也檢查 `find` 剛好對到一處（`check_mutant_find.py`），不另外加一支 hook
- 每支 hook 的 `timeout` 至少 30 秒（`check_after_edit.py` 是 90 秒；使用者 2026-12-22 決定，30 秒沒有規格可依）。原因：hook 逾時只會取消檢查或提醒，指令照常執行。原本多數設 10 秒，到 2026-12-22 為止對話紀錄裡有 825 次 hook 逾時（其中 `guard_git.py` 148 次、`check_description_put.py` 48 次）；當天量到 D182 上 PowerShell 執行 `python -c pass` 要 1.5～2.1 秒，Git Bash 跑一支 hook（bash 加 python）要 4.8～5.8 秒，而每個 Bash／PowerShell 指令要同時跑 6 支。先只改那 6 支，同一天 `require_coding_rules.py`、`check_review_cwd.py` 又在 10 秒逾時，才把其餘的一起改
- `git reset --hard`、force push、推到受保護的分支：由 `git-guardrails-claude-code` 的 hook 先詢問，不寫成 deny，因為有時候確實要用

## 不適用的做法

- 本機 sandbox：只支援 macOS、Linux、WSL2，原生 Windows 不支援
- 雲端 session：連不到內網的 GitLab，也沒有 S32DS 可以建置

原因：使用者 2026-11-16 要求把 Lydia Hallie 的演講〈Rethinking Claude Code Best Practices〉加入 workflow。演講說明 auto mode 在測試裡大約有一成的危險指令沒擋到，要保證不做的事只能用 deny 規則；auto mode 預設只信任目前的資料夾和 repo，其他信任的位置要寫進 `autoMode` 設定。
