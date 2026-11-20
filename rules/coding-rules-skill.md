# 程式寫法的規則

程式寫法的規則放在三個個人 skill（`D:\claude-config\skills\` 底下）：`coding-rules`（共用：新舊程式碼範圍、命名、註解、格式）、`coding-rules-production`（正式程式專用）、`coding-rules-test`（測試程式專用）：

- 寫程式或改程式之前（包括只改一行、在回覆裡提出程式碼修改），先載入 `coding-rules`，再依要改的檔案種類載入 `coding-rules-production`（正式程式）或 `coding-rules-test`（測試程式），照裡面的規則寫；哪些檔案是測試程式，由 repo 的 `.coding-rules.json` 的 `test_dirs` 宣告，缺少時先問使用者，不從檔名或目錄名稱推測
- 新增或修改程式寫法的規則時，寫進這個 skill，不寫在這個檔案
- 寫程式或改程式之前，也載入 `tdd`（寫正式程式的 `fw-code-writer` 例外：只改正式程式，用不到 tdd 的測試寫法，hook 只檢查 `coding-rules` 與 `coding-rules-production`），照 TDD 的順序做（先寫會失敗的測試，再寫程式讓它通過）；測試做不到的修改，照 `coding-rules` 的「修 bug 先寫能重現的測試」在回覆裡寫出重現步驟和預期結果
- 寫測試、寫正式程式、`fw-review` 各由一個獨立的 subagent 執行，主對話不自己做；PR（commit、push、開 MR、設定自動合併）由主對話做。三個 subagent 用 `D:\claude-config\agents\`（`~/.claude/agents` 是指向它的 junction）的定義，`subagent_type` 指定名稱；載入哪些 skill、能改哪些檔案、回報格式、model、effort 都寫在定義檔（各步驟的設定見 `dev-workflow.md` 的「每一步的 model 與 effort」），prompt 不重寫，只寫這次的內容
  - 寫測試（TDD 的紅）：`fw-test-writer`。prompt 寫要做的行為、預期結果與依據、相關檔案與行號，以及**情境清單**：主對話先用 Grep 找出這次要改的函式的每個呼叫端，和 issue 驗收條件裡的每個邊界值與失敗路徑，一項一行（呼叫端寫 `檔案:行號` 與走到那裡的條件，例如三桿模式、發給所有桿）。清單上的每一項都要有測試；測試做不到的寫原因
  - 寫正式程式（TDD 的綠）：`fw-code-writer`。prompt 寫要做的行為、測試檔路徑、紅的輸出、相關檔案與行號。它認為測試有錯而停下時，主對話交回 `fw-test-writer` 判斷
  - 綠之後、審查之前：主對話自己跑 `python tools/test/engine/mutate.py --coverage` 與 `--changed origin/<目標分支>`（只讀不改檔，不用開 subagent）。有測試沒有 mutant、或 mutant 不符合（`SURVIVED`、`COLLATERAL`、`TIMEOUT`）時，開新的 `fw-test-writer` 補 mutant 或測試，prompt 寫不符合的 mutant id 與輸出；全部符合才交審查。repo 沒有 `mutate.py` 時寫「未跑」與原因
  - `fw-review`：`fw-reviewer`，做審查的第 1～6 步（包括依改到的檔案種類載入 `coding-rules`、`coding-rules-production`、`coding-rules-test` 檢查工具查不到的寫法規則）；第 7、8 步（修正、寫進 MR）由主對話照 `fw-review/after-review.md` 做。prompt 寫 repo 路徑、分支、目標分支、要完成的 issue；它沒有 Edit／Write，只回報結果，要修的項目由主對話交給寫測試或寫正式程式的 subagent 修（缺測試的交給寫測試的，先紅再綠）
  - 定義檔沒有用 frontmatter 的 `skills` 預先載入：那樣不一定在 transcript 留下 Skill 的呼叫，hook 會擋下 Edit；定義檔改寫成「先用 Skill 載入」
  - 一次呼叫只做一個 issue 的一組測試（或對應的一段正式程式）：同一個 subagent 連續做好幾件事，對話會從約 3.5 萬 tokens 長到 15～20 萬，每一輪都重送。mutant 目錄的修正、跑 mutate 補 kills 另開一次呼叫；文件（`.md`、README）不交給這兩個 subagent，由主對話照 `docs-humanizer.md` 寫
  - 審查要修或要補的項目、測試有錯的判斷，一律開新的 subagent，不用 SendMessage 接回原本的：prompt 寫審查回報的項目、前一輪改過的檔案路徑與行號、紅的輸出（缺測試時）。原因：重讀幾段檔案約 1.5～3 萬 tokens 一次，接回原本的 subagent 則讓後面每一輪都背著 10 萬以上的舊對話
  - PR：主對話照 `auto-commit-push-mr.md` 的「PR 的時機」做，PR 描述照 `pr` skill 寫
  - 主對話負責拆工作、把需要的內容寫進每個 subagent 的 prompt、對照 subagent 回報的實際輸出、做 PR、轉述給使用者
- 改 `.c`／`.h` 一律用 Edit／Write，不用 Bash（sed、腳本）改：`settings.json` 的 PreToolUse hook（`skills/coding-rules/hooks/require_coding_rules.py`）只在 Edit／Write 之前檢查有沒有載入 `coding-rules`、`tdd` 和該檔案種類的那一份（`coding-rules-production` 或 `coding-rules-test`）
- 設計依據的規則在 `rules/design-basis.md`，和這個檔案一樣在每次對話開始時自動載入

原因：使用者 2026-11-05 要求「以後 workflow 不放 skill，skill 都是個人使用」（放置位置見 `rules-location.md`）。使用者 2026-11-06 要求「讓 tdd skill 在每次 coding 前都執行」，所以 hook 也檢查 `tdd`。2026-11-16 使用者要求「寫程式時 tdd 與 fw-review 都由獨立的 subagent 執行」：寫程式的對話會認定自己的做法是對的，審查換一個沒看過對話的 subagent 比較容易看出問題；寫程式交給 subagent，主對話也不會被測試輸出和 diff 撐大。同一天使用者要求「寫程式與 pr 也由另一個 subagent，hook 要可以正常執行」，hook 改成在 subagent 裡讀 subagent 自己的 transcript。同一天使用者要求「tdd 和正式版程式要分開兩個 subagent」：同一個 subagent 寫測試又寫程式，容易把測試寫成配合自己的實作，或在程式寫不出來時改測試讓它通過；分開後，測試只照主對話給的行為與依據寫，正式程式只能靠通過測試證明做對。同一天使用者要求「把 PR 從 subagent 拿掉」：commit、push、開 MR 照規則做，不需要沒看過對話的判斷，開 subagent 只多付一次載入 rules 與重新了解工作的 token；glab 的輸出短，留在主對話不會撐大對話，主對話也最清楚 commit 該怎麼分。同一天使用者要求三個 subagent 寫成固定的定義檔，寫測試與寫正式程式 effort 用 medium、審查用 high：角色規則寫在定義檔就不會漏寫（漏寫載入 skill 會被 hook 擋下重來），審查拿掉 Edit／Write 讓「只回報」由工具保證，回報固定只給摘要，主對話不會被測試輸出撐大。2026-11-17 使用者要求每一步各自指定 model 與 effort，定義檔改成：寫測試 Opus／high（綠只看測試有沒有通過，測試寫弱就沒有人把關）、寫正式程式 Sonnet／medium（有紅的測試擋著）、審查 Opus／high（和寫程式的 model 不同，盲點不同）。2026-11-18 使用者要求寫測試與審查的 effort 都改成 medium，model 不變。 2026-11-18 使用者要求「把 coding-rules 分為寫正式程式與測試程式兩種」：寫測試的 subagent 原本要讀整份只和正式程式有關的規則，每一輪都重送；拆開後只載入共用與測試那份。測試程式另訂兩條（預期值寫字面數字、測試函式內不放分支與迴圈），其餘正式程式規則不用在測試上。2026-11-19 使用者查 fw-test-writer 的 token：本專案 9 次紀錄裡，小任務 5～33 輪、約 0.1～2M cache read，大任務 101～179 輪、10～23M（最大一次 179 輪約 2,287 萬）；工具輸出加總只約 3～8 萬 tokens，成本來自輪數乘上越長越大的對話，且大任務被 SendMessage 接力 4～5 次、範圍含 mutant、README。所以要求 A 一次呼叫只做一件事、B 審查要修的項目改開新 subagent（原本「用 SendMessage 接回，因為已讀過檔案」的取捨在大任務上是虧的）。
