# 程式寫法的規則

程式寫法的規則放在三個個人 skill（`D:\claude-config\skills\` 底下）：`coding-rules`（共用：新舊程式碼範圍、命名、註解、格式）、`coding-rules-production`（正式程式專用）、`coding-rules-test`（測試程式專用）：

- 寫程式或改程式之前（包括只改一行、在回覆裡提出程式碼修改），先載入 `coding-rules`，再依要改的檔案種類載入 `coding-rules-production`（正式程式）或 `coding-rules-test`（測試程式），照裡面的規則寫；哪些檔案是測試程式，由 repo 的 `.coding-rules.json` 的 `test_dirs` 宣告，缺少時先問使用者，不從檔名或目錄名稱推測
- 新增或修改程式寫法的規則時，寫進這個 skill，不寫在這個檔案
- 寫程式或改程式之前，也載入 `tdd`（寫正式程式的 `fw-code-writer` 例外：只改正式程式，用不到 tdd 的測試寫法，hook 只檢查 `coding-rules` 與 `coding-rules-production`），照 TDD 的順序做（先寫會失敗的測試，再寫程式讓它通過）；測試做不到的修改，照 `coding-rules` 的「修 bug 先寫能重現的測試」在回覆裡寫出重現步驟和預期結果
- 寫測試、寫正式程式：幾次工具呼叫就做得完的（讀幾段檔案、改幾處、一組測試），主對話直接做，照樣先紅再綠、先載入該載入的 skill；範圍大、可以獨立交付的才交 subagent，第一次就把 prompt 寫完整，回報後不重做它做過的事。寫 mutant 與 `fw-review` 一律各由一個獨立的 subagent 執行。PR（commit、push、開 MR、確認 pipeline 通過後合併）由主對話做。
- 交派任何 `fw-*` subagent 之前（預熱 `--reach` 也算），先用 Read 讀整份 `D:\claude-config\references\subagent-dispatch.md`：每個 subagent 的 prompt 要寫什麼、預熱的時機、回報後怎麼處理都在那裡。對話壓縮之後要重讀；`hooks/check_dispatch_rules.py` 在交派前檢查，沒讀過就擋下。subagent 自己不用讀
- **mutant 一律不在本機跑**（所有專案，主對話與 subagent 都一樣，使用者 2026-12-22 指定）：只由排程的 `test:mutation` 跑，本機只跑不跑 mutant 的 `--coverage`、`--reach`。repo 的前置檢查清單或其他文字要求本機跑時以這條為準，指出衝突並把那段文字改掉；`hooks/check_local_mutate.py` 在實際跑 mutant 之前詢問使用者
- 改 `.c`／`.h` 一律用 Edit／Write，不用 Bash（sed、腳本）改：`settings.json` 的 PreToolUse hook（`skills/coding-rules/hooks/require_coding_rules.py`）只在 Edit／Write 之前檢查有沒有載入 `coding-rules`、`tdd` 和該檔案種類的那一份（`coding-rules-production` 或 `coding-rules-test`）；`hooks/check_bash_source_edit.py` 擋下四個 `fw-*` subagent 用 `sed -i`、重新導向、`Set-Content` 等寫 `.c`／`.h` 的指令（見 `permissions-settings.md`）
- 設計依據的規則在 `rules/design-basis.md`，和這個檔案一樣在每次對話開始時自動載入

原因：交派的細節只有主對話交派時用得到，而 `rules/` 會載入每個對話與每個 subagent，每一輪都重送，所以放在 `references/`（使用者 2026-12-29 同意）；各條規則的理由寫在那份的最後一段。
