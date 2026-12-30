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
- `SessionStart` hook `hooks/check_mutation_schedules.py`：開工時查三個專案、四個 mutation 排程（basestation 5、bootloader 6、controller 7 與 10〔`LoRa_Security`〕），停用沒標記、標記過期、超過 2 天沒跑、被取消或失敗、GitLab 查不到時標出「需要處理」。只讀 GitLab，不改任何東西，`timeout` 設 30 秒（三個專案平行查，每次 glab 呼叫上限 8 秒）。原因：排程停了沒有人會發現，規則文字擋不住
- `Stop` hook `hooks/check_reply_language.py`：每一輪結束時檢查最後一則回覆，去掉程式碼、網址、路徑後有英文字母卻沒有任何中文字，就擋下並要求用中文重寫；重寫的那一次不再檢查，hook 本身出錯時放行。只擋整則英文是使用者決定的門檻，分不出簡體與繁體。原因：回覆用中文只寫在規則裡會被忘記
- `PreToolUse` hook `hooks/check_review_cwd.py`（matcher `Skill`）：`fw-reviewer` 呼叫 `code-review` 時，核對參數的 `repo=<路徑>`（路徑含空白時加引號；沒加引號時取到字串結尾）等於 subagent 目前資料夾的 git 根目錄，不同或沒寫就擋下（結束碼 2），訊息說明改成逐行審 diff 並在回報寫「code-review 未跑」。只管 `agent_type` 是 `fw-reviewer` 的呼叫；hook 本身出錯時放行。原因：`code-review` 審的是目前資料夾，在別的 repo 執行時審不到要審的分支，清單擋不住
- `PreToolUse` hook `hooks/check_scratch_location.py`（matcher `Bash|PowerShell`）：`fw-code-writer` 的指令把檔名含 `scratch_` 的暫存檔寫到 scratchpad 與 git 工作樹（repo、worktree、build 目錄）以外時擋下（結束碼 2），指令裡的 `cd` 與相對路徑會跟著解析；路徑含變數、`~` 或解析不了時放行，hook 本身出錯也放行。只管 `agent_type` 是 `fw-code-writer` 的呼叫，只認 `scratch_` 開頭的檔名。原因：寫到共用資料夾時，不同 worktree 的工作會讀到彼此的檔案，定義檔的文字擋不住
- `PreToolUse` hook `hooks/check_description_put.py`（matcher `Bash|PowerShell`）：`glab api` 對 `issues/<iid>`、`merge_requests/<iid>` 帶 `description` 欄位（或 PUT／PATCH 搭配 `--input`），以及 `glab issue update`、`glab mr update` 帶 `--description`／`-d`，擋下（結束碼 2），訊息指向 `tools/put_description.py`。合併、留言、關閉、改 label、開新的 issue／MR 放行；hook 本身出錯時放行。原因：描述檔是空的時候會清空內文，GitLab 14.6 沒有內文版本可還原
- `PreToolUse` hook `hooks/check_bash_source_edit.py`（matcher `Bash|PowerShell`）：`fw-code-writer`、`fw-test-writer`、`fw-mutant-writer`、`fw-reviewer` 的指令用 `sed -i`、`perl -i`、`>`／`>>`、`tee`、PowerShell 的 `Set-Content`／`Add-Content`／`Out-File`／`Tee-Object`／`[IO.File]::Write*` 寫 `.c`／`.h` 時擋下（結束碼 2），訊息要求改用 Edit／Write；目標在 scratchpad 底下（同一個指令裡指定的變數與 `cd` 會代進去判斷；`require_coding_rules.py` 對 scratchpad 的 `.c`／`.h` 也不檢查，因為驗證紅燈要用暫時的墊片）、主對話與其他 subagent 放行，hook 本身出錯也放行。只涵蓋這些寫法：在 python、awk 的指令裡自己寫檔的情況無法逐一列舉，由審查看 diff。原因：`require_coding_rules.py` 只在 Edit／Write 之前檢查有沒有載入規則，用 Bash 改檔會繞過檢查
- `PreToolUse` hook `hooks/check_polling_sleep.py`（matcher `Bash|PowerShell`）：`fw-code-writer`、`fw-test-writer`、`fw-mutant-writer` 的指令裡，命令位置（`&&`、`||`、`;`、`|`、換行切開的片段，去掉開頭的 `do`、`then` 和 `powershell -Command`／`pwsh -c` 之後）第一個字是 `sleep`、`Start-Sleep`、`Wait-Process`、`until` 時擋下（結束碼 2），訊息說明改成前景執行，被系統轉到背景時等完成通知。主對話與其他 subagent 放行；grep、echo 的參數裡的 sleep 不擋，`python -c` 裡的 `time.sleep` 不在範圍；hook 本身出錯時放行。原因：每次輪詢都要重送一次對話，定義檔的文字擋不住
- `PreToolUse` hook `hooks/check_ctest_filter.py`（matcher `Bash|PowerShell`）：主對話與所有 subagent 的 `ctest -R`／`--tests-regex` 帶測試檔名或檔名去掉 `test_` 的模組名稱（`lora_link` 對 `test_lora_link.c`）、而且選不到那個檔案的全部測試函式時擋下（結束碼 2），訊息寫出選得到幾個與該用的函式名稱開頭。CTest 以函式名稱登記測試，函式名稱以檔名開頭的檔案照常放行；`-N` 只列名稱時放行；路徑含變數、引號不成對時放行，hook 本身出錯也放行。擋不到沒有對應測試檔的名稱（例如 `-R test_lora_rx` 比對到 `test_uart` 的測試），那一類仍靠定義檔與教訓的文字。同一支也擋下 `fw-test-writer`、`fw-code-writer` 的 `host_test.py --all`（結束碼 2）：整組由主對話在開 MR 前跑一次；併進這一支，不讓每個指令多啟動一個行程
- `PreToolUse` hook `hooks/check_local_mutate.py`（matcher `Bash|PowerShell`）：主對話與所有 subagent 的指令執行 `mutate.py` 而沒帶 `--coverage`、`--reach`、`--help` 時，回 `permissionDecision: ask` 詢問使用者；只提到檔名的指令（grep、git、`python -m`、heredoc 與引號裡的文字）放行；路徑放在變數裡、或用另一層 shell 啟動時看不出來，放行；hook 本身出錯時放行。用詢問不用擋下：使用者要求重跑某個 mutant 時還能跑。原因：mutant 只由排程跑（使用者要求所有專案都照這個規則），在本機完整跑可能超過 20 小時，定義檔與清單文字擋不住
- `PreToolUse` hook `hooks/check_whole_file_output.py`（matcher `Bash|PowerShell|Read`）：掛在 `agents/fw-mutant-writer.md` 的 frontmatter，不在 `settings.json`，只在這個 subagent 執行時觸發。`cat`、`Get-Content` 同一個指令整份印出的檔案合計超過 30000 個字元，或 `Read` 超過 30000 個字元的檔案而沒帶 `limit` 時擋下（結束碼 2），訊息說明改印哪些欄位；接管線、導到檔案、只取前後幾行時放行，hook 本身出錯時放行。30000 是 Bash 輸出的截斷上限。擋不到 python 腳本、grep、git diff 自己印出的大量內容，那一類仍靠定義檔的文字。掛在 frontmatter 是因為放在 `settings.json` 時，每個對話的每次 `Read` 都要多等一個行程
- `PreToolUse` hook `hooks/check_dispatch_rules.py`（matcher `Agent`）：主對話交派 `fw-*` subagent 時，最後一次壓縮之後沒有用 Read 讀過整份 `references/subagent-dispatch.md` 就擋下（結束碼 2）；帶 `limit`、`offset` 的不算，其他 subagent 放行，hook 本身出錯時放行。原因：交派規則從 `rules/` 移到 `references/` 之後不會自動出現在對話裡，只靠文字提醒會漏讀（使用者 2026-12-29 同意）
- `PreToolUse` hook `hooks/check_board_writes.py`（matcher `Bash|PowerShell`）：`agent_type` 不是 `bench-runner` 時，擋下（結束碼 2）`pytest --hardware`、`STM32_Programmer_CLI` 的寫入／抹除／改 option bytes、用 python 執行 `tools/board_test/` 的腳本；只讀 option bytes、讀回 flash、不帶 `--hardware` 的 pytest 放行，hook 本身出錯時放行。變數、包裝腳本、GDB 寫 flash 擋不到。用擋下不用詢問：使用者 2026-12-30 要求 HIL 流程自動化，被擋時主對話自己改交 `bench-runner`；要手動操作板子時使用者在終端機或用 `!` 自己執行
- `PreToolUse` hook `hooks/check_issue_create.py`（matcher `Bash|PowerShell`）：`agent_type` 不是 `issue-writer` 時，擋下（結束碼 2）`glab issue create`／`new`，以及 `glab api` 對 `projects/<id>/issues` 的 POST；查詢、留言、改 label、關閉、開 MR 放行，hook 本身出錯時放行。擋不到 python 腳本自己呼叫 glab（`tools/open_mutation_issues.py` 照常可用）、變數裡的路徑、另一層 shell。原因：使用者 2026-12-30 要求開 issue 用 Sonnet／medium 的 agent
- `Stop`、`SubagentStop`（matcher `bench-log-analyst`）、`SessionStart` hook `hooks/check_board_test_analysis.py`：讀 `D:\04. Test Report\*\result.json`（ci-common `toolkit/board-test/hw_report.py` 寫的）。這個對話跑的實機測試和預期不同、還沒分析時，`Stop` 擋下並要求交 `bench-log-analyst`；agent 結束時 `SubagentStop` 把回報存成同資料夾的 `analysis.md`，當作已分析；`SessionStart` 列出所有還沒分析的，包括手動跑的。同一份最多擋 3 次（`analysis-requests.txt` 計數），agent 一直失敗時對話才停得下來。agent 或測試還在跑時放行，hook 本身出錯時放行。沒有 `result.json` 的（臨時腳本、`--report-dir` 指到別處）看不到。原因：交派時機只寫在文字裡會忘記（使用者 2026-12-30 同意）
- `autoCompactWindow`：400000。視窗 400K 時約 367K tokens 自動壓縮（官方文件 model-config 的數字；subagent 推測也適用）。`modelSettings` 裡某個 model 另外寫了值時，以那個值為準，所以改這個設定時要連 `modelSettings` 一起改。原因：使用者 2026-12-30 指定全部改為 400K，取代 2026-12-29 選的 200000。代價：近 7 天主對話的 cache read 有 70% 花在 20 萬以上，這一段用量不會減少
- `PostToolUse` hook `check_after_edit.py`（matcher `Edit|Write`）除了禁用函式與排版，改 `tools/test/mutants/*.json` 之後，以及改 `.c`／`.h` 之後（只查指向這個檔的 mutant），也檢查 `find` 剛好對到一處（`check_mutant_find.py`），不另外加一支 hook
- 每支 hook 的 `timeout` 至少 30 秒（`check_after_edit.py` 是 90 秒；30 秒是使用者決定的，沒有規格可依）。原因：hook 逾時只會取消檢查或提醒，指令照常執行；在 D182 上跑一支 hook 要約 5 秒，每個 Bash／PowerShell 指令又同時跑好幾支，設 10 秒時常逾時
- `git reset --hard`、force push、推到受保護的分支：由 `git-guardrails-claude-code` 的 hook 先詢問，不寫成 deny，因為有時候確實要用

## 不適用的做法

- 本機 sandbox：只支援 macOS、Linux、WSL2，原生 Windows 不支援
- 雲端 session：連不到內網的 GitLab，也沒有 S32DS 可以建置

原因：使用者 2026-11-16 要求把 Lydia Hallie 的演講〈Rethinking Claude Code Best Practices〉加入 workflow。演講說明 auto mode 在測試裡大約有一成的危險指令沒擋到，要保證不做的事只能用 deny 規則；auto mode 預設只信任目前的資料夾和 repo，其他信任的位置要寫進 `autoMode` 設定。
