# 程式寫法的規則

程式寫法的規則放在三個個人 skill（`D:\claude-config\skills\` 底下）：`coding-rules`（共用：新舊程式碼範圍、命名、註解、格式）、`coding-rules-production`（正式程式專用）、`coding-rules-test`（測試程式專用）：

- 寫程式或改程式之前（包括只改一行、在回覆裡提出程式碼修改），先載入 `coding-rules`，再依要改的檔案種類載入 `coding-rules-production`（正式程式）或 `coding-rules-test`（測試程式），照裡面的規則寫；哪些檔案是測試程式，由 repo 的 `.coding-rules.json` 的 `test_dirs` 宣告，缺少時先問使用者，不從檔名或目錄名稱推測
- 新增或修改程式寫法的規則時，寫進這個 skill，不寫在這個檔案
- 寫程式或改程式之前，也載入 `tdd`（寫正式程式的 `fw-code-writer` 例外：只改正式程式，用不到 tdd 的測試寫法，hook 只檢查 `coding-rules` 與 `coding-rules-production`），照 TDD 的順序做（先寫會失敗的測試，再寫程式讓它通過）；測試做不到的修改，照 `coding-rules` 的「修 bug 先寫能重現的測試」在回覆裡寫出重現步驟和預期結果
- 寫測試、寫正式程式、寫 mutant、`fw-review` 各由一個獨立的 subagent 執行，主對話不自己做；PR（commit、push、開 MR、確認 pipeline 通過後合併）由主對話做。四個 subagent 用 `D:\claude-config\agents\`（`~/.claude/agents` 是指向它的 junction）的定義，`subagent_type` 指定名稱；載入哪些 skill、能改哪些檔案、回報格式、model、effort 都寫在定義檔（各步驟的設定見 `dev-workflow.md` 的「每一步的 model 與 effort」），prompt 不重寫，只寫這次的內容
  - 寫測試（TDD 的紅）：`fw-test-writer`。prompt 寫要做的行為、預期結果與依據、相關檔案與行號，、判斷用的規格原文（章節編號加條文的句子，只貼用到的句子，不貼整章；`fw-test-writer` 不再自己讀整份設計文件，firmware-workflow #40），以及**情境清單**：主對話先用 Grep 找出這次要改的函式的每個呼叫端，和 issue 驗收條件裡的每個邊界值與失敗路徑，一項一行（呼叫端寫 `檔案:行號` 與走到那裡的條件，例如三桿模式、發給所有桿）。清單上的每一項都要有測試；測試做不到的寫原因。改的是共用函式的呼叫形式（旗標、參數、輸出檔名規則）時，Grep 的對象是那個共用函式，每個呼叫端各列一項，不只 issue 點名的函式（ci-common #33：點名 `_graph_lines`，同一個共用函式 `_gcov_sources` 的另一個呼叫端 `_executed_lines` 逐檔呼叫沒帶 `-p`，審查才發現）。要改的旗標或全域狀態可被另一個來源（MQTT、125K、CAN）改動時，也列「另一個來源正在用這個值時，這次的清除或設定會不會誤傷它」的情境（controller #95：`Base_reply_poll()` 每圈清 `iot_CMD_act`，把 MQTT 回覆等 PUBACK 時要的重開清掉）。輸出有「沒有／none／空」這類預設值時，另列「判斷不了」的情境（資料讀不到、結果未決定、不適用），並寫明各自印什麼：判斷不了不可以和「判斷過了、確實沒有」印成同一個值（ci-common #27：`--reach` 的 `unreached tests` 把覆蓋率讀不到的測試也印成 `none`，審查才發現）。測試要 patch 全域狀態（`tempfile.tempdir`、`os.cpu_count`、環境變數）時，另列「其他執行緒或呼叫也用同一個全域狀態」的情境，計數與斷言只看自己建的那一份（ci-common #34：patch 了 `tempfile.tempdir`，數快照時把 pool 執行緒在同一個資料夾建的 gcov 工作目錄也算進去，審查才發現）
  - 寫正式程式（TDD 的綠）：`fw-code-writer`。prompt 寫要做的行為、測試檔路徑、紅的輸出、相關檔案與行號。它認為測試有錯而停下時，主對話交回 `fw-test-writer` 判斷
  - 寫 mutant（綠之後、審查之前，新增行為或改了判斷邏輯時）：`fw-mutant-writer`。只改常數、註解、重構（不改行為）時不開；repo 沒有 `mutate.py` 時不開，寫「未跑」與原因。prompt 寫 repo 路徑、目標分支、issue 的規格（章節與條文）、這次新增的測試名稱與**一個**正式程式檔；改到好幾個正式程式檔時，每個檔開一次呼叫，依序做（不平行：同一個 repo 的 coverage 建置會互相覆蓋）。新測試也可能打死改到同一段程式的**既有** mutant，所以它除了補新 mutant，也要照規格更新既有 mutant 的 `kills`（定義檔有寫，prompt 不重寫）。它照規格與正式程式的 diff 寫 mutant，填 `kills` 前跑 `mutate.py --reach` 查候選（repo 的 `mutate.py` 有 `--reach` 時；不跑 mutant），再跑 `--coverage`（不跑 mutant；其他情況不跑 `--changed`、`--filter`），只改 `tools/test/mutants/*.json`。回報沒有 mutant 的測試時，開新的 `fw-test-writer` 或照原因處理；`--coverage` 通過就交審查。`SURVIVED`、`COLLATERAL`、`TIMEOUT` 由排程的 `test:mutation` 發現，發現後另開 MR 處理（開新的 `fw-test-writer` 補測試或 `fw-mutant-writer` 改 `kills`）。主對話對照回報的摘要行，不自己改 mutant。完整的 mutation 仍只由排程 pipeline 跑（見 `auto-commit-push-mr.md` 與 `skills/coding-rules/testing.md`）
  - `fw-review`：`fw-reviewer`，做審查的第 1～6 步（包括依改到的檔案種類載入 `coding-rules`、`coding-rules-production`、`coding-rules-test` 檢查工具查不到的寫法規則）；第 7、8 步（修正、寫進 MR）由主對話照 `fw-review/after-review.md` 做。prompt 寫 repo 路徑、分支、目標分支、要完成的 issue；它沒有 Edit／Write，只回報結果，要修的項目由主對話交給寫測試或寫正式程式的 subagent 修（缺測試的交給寫測試的，先紅再綠）
  - 定義檔沒有用 frontmatter 的 `skills` 預先載入：那樣不一定在 transcript 留下 Skill 的呼叫，hook 會擋下 Edit；定義檔改寫成「先用 Skill 載入」
  - 一次呼叫只做一個 issue 的一組測試（或對應的一段正式程式）：同一個 subagent 連續做好幾件事，對話會從約 3.5 萬 tokens 長到 15～20 萬，每一輪都重送。mutant 交給 `fw-mutant-writer`，不交給寫測試或寫正式程式的 subagent；文件（`.md`、README）不交給這幾個 subagent，由主對話照 `docs-humanizer.md` 寫
  - 審查要修或要補的項目、測試有錯的判斷，一律開新的 subagent，不用 SendMessage 接回原本的：prompt 寫審查回報的項目、前一輪改過的檔案路徑與行號、紅的輸出（缺測試時）。原因：重讀幾段檔案約 1.5～3 萬 tokens 一次，接回原本的 subagent 則讓後面每一輪都背著 10 萬以上的舊對話
  - PR：主對話照 `auto-commit-push-mr.md` 的「PR 的時機」做，PR 描述照 `pr` skill 寫
  - 同一個錯誤不可以出現兩次（`errors-once.md`）：四個 subagent 開工前都執行 `log_failure.py lessons --stage <自己的名稱>`（定義檔寫了，prompt 不重寫），回報最後有「這次自己犯的錯」一項。主對話對每個回報的錯，用 `log_failure.py add --stage <該 subagent 的名稱>` 記錄原因與解決方案並實作；審查退回的必須修正照 `fw-review/after-review.md` 第 7.5 步記錄。解決方案放進 `rule`、`checklist` 層才會被下一次的 subagent 在開工前讀到；放在 `script`、`hook` 層的由機器擋住
  - 主對話負責拆工作、把需要的內容寫進每個 subagent 的 prompt、對照 subagent 回報的實際輸出、做 PR、轉述給使用者
  - subagent 回報「沒有依據的數值」時，主對話在 commit 之前處理：找出依據，或照 `design-basis.md` 和使用者決定，或要求改成不需要這個數值的做法。不帶著沒有依據的數值進審查（ci-common #34：`fw-code-writer` 回報 `SLOT_POLL_S = 0.1` 沒有依據，主對話照常 commit，審查才退回；輪詢本身也沒有作用，是結構上可以拿掉的）
  - 主對話在 prompt 說某段程式是「死程式」「不可達」「只為舊版存在」時，先用 Grep 查呼叫端、用測試或讀程式證明，證據寫進 prompt；沒有證據的理由不寫（controller #95 的 `Handle_IOT_RW` else 分支，前一個對話的理由沒有證據，審查才證明它確實不可達）。`git add` 一律列明路徑，commit 後用 `git show --stat` 確認只含這次的檔案
- 改 `.c`／`.h` 一律用 Edit／Write，不用 Bash（sed、腳本）改：`settings.json` 的 PreToolUse hook（`skills/coding-rules/hooks/require_coding_rules.py`）只在 Edit／Write 之前檢查有沒有載入 `coding-rules`、`tdd` 和該檔案種類的那一份（`coding-rules-production` 或 `coding-rules-test`）
- 設計依據的規則在 `rules/design-basis.md`，和這個檔案一樣在每次對話開始時自動載入

原因（只寫現行規則的理由；歷次調整的經過見 git log，model 與 effort 的設定和理由只寫在 `dev-workflow.md`）：

- 規則放個人 skill：使用者 2026-11-05 要求 workflow 不放 skill，skill 都是個人使用（放置位置見 `rules-location.md`）。hook 也檢查 `tdd`，因為使用者 2026-11-06 要求每次寫程式前都走 TDD。hook 在 subagent 裡讀 subagent 自己的 transcript
- 寫程式與審查各由獨立的 subagent 做：寫程式的對話會認定自己的做法是對的，換一個沒看過對話的 subagent 審查比較容易看出問題；主對話也不會被測試輸出和 diff 撐大
- 測試與正式程式分開：同一個 subagent 寫測試又寫程式，容易把測試寫成配合自己的實作，或在程式寫不出來時改測試讓它通過；分開後，測試只照主對話給的行為與依據寫，正式程式只能靠通過測試證明做對
- PR 留在主對話：commit、push、開 MR 照規則做，不需要沒看過對話的判斷，開 subagent 只多付一次載入 rules 與重新了解工作的 token；glab 的輸出短，主對話也最清楚 commit 該怎麼分
- 角色寫成固定的定義檔：角色規則就不會漏寫（漏寫載入 skill 會被 hook 擋下重來）；審查拿掉 Edit／Write，讓「只回報」由工具保證；回報固定只給摘要
- `coding-rules` 拆成正式程式與測試兩份（2026-11-18）：寫測試的 subagent 不用每一輪重送只和正式程式有關的規則。測試程式另訂兩條（預期值寫字面數字、測試函式內不放分支與迴圈），其餘正式程式規則不用在測試上
- 一次呼叫只做一件事、要修的項目開新 subagent：2026-11-19 查 fw-test-writer 的 token，小任務 5～33 輪、約 0.1～2M cache read，大任務 101～179 輪、10～23M（最大一次約 2,287 萬）；工具輸出加總只約 3～8 萬 tokens，成本來自輪數乘上越長越大的對話，大任務被 SendMessage 接力 4～5 次、範圍含 mutant、README
- mutant 由 `fw-mutant-writer` 寫：mutant 是檢查測試有沒有測到規格，由寫測試的一方出題，容易挑自己測試抓得到的改法。mutant 檔是 `.json`，hook 不檢查，這個 subagent 不用載入 `coding-rules`、`tdd`
- `fw-mutant-writer` 要更新既有 mutant 的 `kills`：2026-11-24 controller 排程 job #8615 有 7 個 `COLLATERAL`，是 issue #56 新增的 `test_pub_*error*` 測試打死了既有 mutant，commit `7fadb0e` 只補了新 mutant；MR pipeline 不跑 mutation，3 天後排程才發現。同一個 job 的 `TIMEOUT` 重跑後正常 `killed`，是機器忙造成的偶發，所以先重跑一次再判定；`TIMEOUT` 的餘裕（最慢測試 × 1.25 + 4 秒）要不要調大，待使用者決定
- `fw-mutant-writer` 用 `--reach` 查候選、一次一個正式程式檔（firmware-workflow #27、#31，使用者 2026-12-04 決定）：2026-12-04 查 50 次紀錄，`fw-mutant-writer` 共 280.5M cache read，超過 50 輪的 15 次占 202.8M（最大一次 139 輪、43.2M），成本來自為了填 `kills` 整份讀測試檔、自己搭 gcov，再乘上越長越大的對話。`--reach` 在 controller 的 coverage map 從 515.8 秒縮到 195.0 秒（一次樣本）後才採用；代價是每個正式程式檔的呼叫各多約 3～4 分鐘牆鐘時間（controller），省下的 token 與多出的時間是否划算，要等定義檔改完後用 3 次以上實際工作比較（輪數、cache read、牆鐘時間、`COLLATERAL` 數），沒達標開新 issue。`--reach` 只列「跑過那一行的測試」，不是判定，`kills` 仍照規格填
- `fw-mutant-writer` 除了 `--reach` 只跑 `--coverage`：使用者 2026-11-26 要求 mutation 不影響開發時間；`--changed` 在改到 mutant 檔時會退化成跑整個 json（controller #53、#38 約 88～452 個 mutant，在負載下要數小時）。代價：寫錯的 `kills`、測不到的規格要等當晚的排程才知道，修正要另開 MR
