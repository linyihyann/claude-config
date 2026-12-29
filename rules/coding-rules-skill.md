# 程式寫法的規則

程式寫法的規則放在三個個人 skill（`D:\claude-config\skills\` 底下）：`coding-rules`（共用：新舊程式碼範圍、命名、註解、格式）、`coding-rules-production`（正式程式專用）、`coding-rules-test`（測試程式專用）：

- 寫程式或改程式之前（包括只改一行、在回覆裡提出程式碼修改），先載入 `coding-rules`，再依要改的檔案種類載入 `coding-rules-production`（正式程式）或 `coding-rules-test`（測試程式），照裡面的規則寫；哪些檔案是測試程式，由 repo 的 `.coding-rules.json` 的 `test_dirs` 宣告，缺少時先問使用者，不從檔名或目錄名稱推測
- 新增或修改程式寫法的規則時，寫進這個 skill，不寫在這個檔案
- 寫程式或改程式之前，也載入 `tdd`（寫正式程式的 `fw-code-writer` 例外：只改正式程式，用不到 tdd 的測試寫法，hook 只檢查 `coding-rules` 與 `coding-rules-production`），照 TDD 的順序做（先寫會失敗的測試，再寫程式讓它通過）；測試做不到的修改，照 `coding-rules` 的「修 bug 先寫能重現的測試」在回覆裡寫出重現步驟和預期結果
- 寫測試、寫正式程式：幾次工具呼叫就做得完的（讀幾段檔案、改幾處、一組測試），主對話直接做，照樣先紅再綠、先載入該載入的 skill；範圍大、可以獨立交付的才交 subagent，第一次就把 prompt 寫完整，回報後不重做它做過的事。寫 mutant 與 `fw-review` 一律各由一個獨立的 subagent 執行。PR（commit、push、開 MR、確認 pipeline 通過後合併）由主對話做。四個 subagent 用 `D:\claude-config\agents\`（`~/.claude/agents` 是指向它的 junction）的定義，`subagent_type` 指定名稱；載入哪些 skill、能改哪些檔案、回報格式、model、effort 都寫在定義檔（各步驟的設定見 `dev-workflow.md` 的「每一步的 model 與 effort」），prompt 不重寫，只寫這次的內容
  - 寫測試（TDD 的紅）：`fw-test-writer`。prompt 寫：
    - 要做的行為、預期結果與依據、相關檔案與行號、判斷用的規格原文（章節編號加用到的句子，不貼整章；`fw-test-writer` 不自己讀整份設計文件）
    - **情境清單**：先讀 `D:\claude-config\references\scenario-checklist.md`，逐項問清單上的每一點，適用的才列；主對話先 Grep 再列，一項一行。每一項都要有測試，測試做不到的寫原因
    - 指定新的公開函式或型別時，先讀 `coding-rules-production` 的「標頭檔只放對外的函式」：參數不超過 4 個、輸出不包進結構、不新增列舉；多個值用基本型別的輸出或每個欄位一個查詢函式（controller #155、#157）
    - 新模組要用既有模組已有的常數（頁號、位址、大小）時，寫明先 Grep 既有定義、改用共用標頭（bootloader #19）
    - 合併兩條分支時（不只衝突的行），一邊改收或送怎麼解讀資料（長度取自哪個 byte、讀幾個 byte），另一邊改封包格式：列「整條路徑」情境，用合併後的真模組從硬體緩衝走到執行指令，新格式的最短與最長封包各一項（bootloader #54：合併沒有衝突、兩邊測試各自通過，ESM 封包卻全部收不到）
    - 既有測試為了配合新功能被改動時，要求回報改了哪幾處，是規則改變的結果，還是遮住行為變化（ci-common #41）
    - `check_headers.py` 只看已 commit 的內容，commit 之後、請審查之前先對分支跑一次（pr-checklist 的 Headers 項）
  - 兩個 subagent 的建置與測試都用 `tools/host_test.py`（寫在定義檔），prompt 只給測試檔名，不寫 `cmake`、`ctest` 指令；檔案路徑從 repo 根目錄寫完整
  - 寫正式程式（TDD 的綠）：`fw-code-writer`。prompt 寫要做的行為、測試檔路徑、紅的輸出、相關檔案與行號。它認為測試有錯而停下時，主對話交回 `fw-test-writer` 判斷
  - **mutant 一律不在本機跑**（所有專案，主對話與 subagent 都一樣，使用者 2026-12-22 指定）：只由排程的 `test:mutation` 跑，本機只跑不跑 mutant 的 `--coverage`、`--reach`。repo 的前置檢查清單或其他文字要求本機跑時以這條為準，指出衝突並把那段文字改掉；`hooks/check_local_mutate.py` 在實際跑 mutant 之前詢問使用者
  - 寫 mutant（綠之後、審查之前，新增行為或改了判斷邏輯時）：`fw-mutant-writer`。`/implement-spec` 的 ticket 不各自寫：全部 ticket 綠完、審查之前，對整合分支預熱一次，每個正式程式檔呼叫一次，prompt 列改到這個檔案的每張 ticket 的規格與測試名稱（`skills/implement-spec/SKILL.md` 第 4a 步，firmware-workflow #44）。只改常數、註解、重構（不改行為）時不開；repo 沒有 `mutate.py` 時不開，寫「未跑」與原因。prompt 寫 repo 路徑、目標分支、issue 的規格（章節與條文）、這次新增的測試名稱與**一個**正式程式檔；改到好幾個正式程式檔時，每個檔開一次呼叫，依序做（不平行：同一個 repo 的 coverage 建置會互相覆蓋）。**預熱**：只在兩個以上正式程式檔要寫 mutant（map 會重用）時做；只有一個檔時（map 只用一次，重建成本全由這次負擔），不預熱，prompt 寫「不跑 `--reach`」，`kills` 依規格與測試名稱判斷、沒把握的不填並在回報列出，只跑 `--coverage`（使用者 2026-12-18 決定）。要預熱時，repo 的 `mutate.py` 把 `--reach` 的 map 存檔（`tools/test/out/reach-map.json`，ci-common v4.12.0 起）時，綠之後、第一次呼叫 `fw-mutant-writer` 之前，主對話在那個 repo 的 worktree 用 `run_in_background` 執行 `python tools/test/engine/mutate.py --reach > <scratchpad>/reach-warm.txt`，等完成通知（不寫 sleep／until 輪詢），確認結束碼 0 後才開 `fw-mutant-writer`，prompt 寫「map 已預熱」；之後每個正式程式檔的呼叫都讀存檔，`--reach` 只花數秒。從預熱開始到最後一個 `fw-mutant-writer` 交件，不改正式程式、CMake 與 `tools/test/` 底下的任何檔案，README 也算（輸入雜湊包含整個資料夾，改了會讓存檔失效；bootloader #94 因此重建 347 秒）；不同 worktree 的預熱與 `--reach` 也不同時跑（2026-12-06～07 兩個同時跑的紀錄，耗時 2～6 倍，推測是搶 CPU）。repo 還沒同步 v4.12.0（`mutate.py` 沒有 `reach-map`）時不預熱，照原本的做法。新測試也可能打死改到同一段程式的**既有** mutant，所以它除了補新 mutant，也要照規格更新既有 mutant 的 `kills`（定義檔有寫，prompt 不重寫）。測試連結真的下層模組時，新測試也打得死沒改到的正式程式檔的既有 mutant：改動的測試程式在 `CMakeLists.txt` 連結到哪些正式程式檔，那些檔的 mutant 都要各開一次呼叫更新 `kills`，先前的回報指出別的 mutant 檔有候選時也一樣，不因為那個檔沒改就略過（bootloader#23～#28：回報指出 `lora_counter.c`、`key_store_page.c` 有候選，主對話略過，審查退回）。合併目標分支之後，目標分支新增或改的丟棄、擋下條件，會讓所在函式的既有 mutant 的 `kills` 失效（controller !144：目標分支在 `Iot_request_take()` 的 SELF 路徑先丟掉新請求，改壞後面 BASE 擋下檢查的 mutant 對 SELF 的測試就打不死，排程會判 `SURVIVED`；mutant 檔以 id 三方合併只會取 `kills` 的聯集，不會重推）：prompt 不只列引用被改測試的 mutant，要寫明那個函式，要求對 `find` 落在該函式的全部 mutant 逐一重推 `kills`；一個 mutant 的 `replace` 蓋住另一個 mutant 的 `find` 時，前者的 `kills` 至少要包含後者的。它照規格與正式程式的 diff 寫 mutant，填 `kills` 前跑 `mutate.py --reach` 查候選（repo 的 `mutate.py` 有 `--reach`、prompt 沒寫「不跑 `--reach`」時；不跑 mutant），再跑 `--coverage`（不跑 mutant；其他情況不跑 `--changed`、`--filter`），只改 `tools/test/mutants/*.json`。交件前它再跑 `check_mutant_build.py`（新增或改過的 mutant 編不編得過）與 `check_mutant_kills.py`（`kills` 裡從沒跑過那一行的測試），兩支都不跑 mutant（定義檔有寫，prompt 不重寫）；主對話自己用腳本改 mutant 檔之後，也要跑這兩支。回報沒有 mutant 的測試時，開新的 `fw-test-writer` 或照原因處理；`--coverage` 通過就交審查。`SURVIVED`、`COLLATERAL`、`TIMEOUT` 由排程的 `test:mutation` 發現，發現後另開 MR 處理（開新的 `fw-test-writer` 補測試或 `fw-mutant-writer` 改 `kills`）。主對話對照回報的摘要行，不自己改 mutant。完整的 mutation 仍只由排程 pipeline 跑（見 `auto-commit-push-mr.md` 與 `skills/coding-rules/testing.md`）
  - `fw-review`：`fw-reviewer`，做審查的第 1～6 步（包括依改到的檔案種類載入 `coding-rules`、`coding-rules-production`、`coding-rules-test` 檢查工具查不到的寫法規則）；第 7、8 步（修正、寫進 MR）由主對話照 `fw-review/after-review.md` 做。prompt 寫 repo 路徑、分支、目標分支、要完成的 issue；它沒有 Edit／Write，只回報結果，要修的項目由主對話交給寫測試或寫正式程式的 subagent 修（缺測試的交給寫測試的，先紅再綠）
  - 定義檔沒有用 frontmatter 的 `skills` 預先載入：那樣不一定在 transcript 留下 Skill 的呼叫，hook 會擋下 Edit；定義檔改寫成「先用 Skill 載入」
  - `fw-test-writer`、`fw-code-writer` 不跑整組（定義檔規定，`check_ctest_filter.py` 擋下 `host_test.py --all`），prompt 不用寫。整組由主對話在審查之後、最後一次程式修改之後只跑一次（`pr-checklist.md`；沒有清單的 repo 在開 MR 前用 `host_test.py --all`），MR 的 CI 會再跑一次。原因：原本定義檔預設「最後一次修改後跑全部」，大型 repo 的例外靠主對話寫在 prompt；ci-common #41 整組跑了三次，controller #208、#147（2026-12-23）又因 prompt 沒寫而發生（使用者 2026-12-23 決定改預設並用 hook 擋）。代價：改假周邊弄壞別的測試要到開 MR 前才發現
  - 一次呼叫只做一個 issue 的一組測試（或對應的一段正式程式）：同一個 subagent 連續做好幾件事，對話會從約 3.5 萬 tokens 長到 15～20 萬，每一輪都重送。mutant 交給 `fw-mutant-writer`，不交給寫測試或寫正式程式的 subagent；文件（`.md`、README）不交給這幾個 subagent，由主對話照 `docs-humanizer.md` 寫
  - 審查要修或要補的項目、測試有錯的判斷，交給 subagent 時開新的，不用 SendMessage 接回原本的：prompt 寫審查回報的項目、前一輪改過的檔案路徑與行號、紅的輸出（缺測試時）。原因：重讀幾段檔案約 1.5～3 萬 tokens 一次，接回原本的 subagent 則讓後面每一輪都背著 10 萬以上的舊對話
  - PR：主對話照 `auto-commit-push-mr.md` 的「PR 的時機」做，PR 描述照 `pr` skill 寫
  - 同一個錯誤不可以出現兩次（`errors-once.md`）：四個 subagent 開工前都執行 `log_failure.py lessons --stage <自己的名稱>`（定義檔寫了，prompt 不重寫），回報最後有「這次自己犯的錯」一項。主對話對每個回報的錯，用 `log_failure.py add --stage <該 subagent 的名稱>` 記錄（欄位見 `errors-once.md`）；審查退回的必須修正照 `fw-review/after-review.md` 第 7.5 步記錄
  - 主對話負責拆工作、把需要的內容寫進每個 subagent 的 prompt、對照 subagent 回報的實際輸出、做 PR、轉述給使用者
  - subagent 回報「沒有依據的數值」時，主對話在 commit 之前處理：找出依據，或照 `design-basis.md` 和使用者決定，或要求改成不需要這個數值的做法。不帶著沒有依據的數值進審查（ci-common #34：`fw-code-writer` 回報 `SLOT_POLL_S = 0.1` 沒有依據，主對話照常 commit，審查才退回；輪詢本身也沒有作用，是結構上可以拿掉的）
  - 主對話在 prompt 說某段程式是「死程式」「不可達」「只為舊版存在」時，先用 Grep 查呼叫端、用測試或讀程式證明，證據寫進 prompt；沒有證據的理由不寫（controller #95 的 `Handle_IOT_RW` else 分支，前一個對話的理由沒有證據，審查才證明它確實不可達）。`git add` 一律列明路徑，commit 後用 `git show --stat` 確認只含這次的檔案
- 改 `.c`／`.h` 一律用 Edit／Write，不用 Bash（sed、腳本）改：`settings.json` 的 PreToolUse hook（`skills/coding-rules/hooks/require_coding_rules.py`）只在 Edit／Write 之前檢查有沒有載入 `coding-rules`、`tdd` 和該檔案種類的那一份（`coding-rules-production` 或 `coding-rules-test`）；`hooks/check_bash_source_edit.py` 擋下四個 `fw-*` subagent 用 `sed -i`、重新導向、`Set-Content` 等寫 `.c`／`.h` 的指令（見 `permissions-settings.md`）
- 設計依據的規則在 `rules/design-basis.md`，和這個檔案一樣在每次對話開始時自動載入

原因（只寫現行規則的理由；歷次調整的經過見 git log，model 與 effort 的設定和理由只寫在 `dev-workflow.md`）：

- 規則放個人 skill：使用者 2026-11-05 要求 workflow 不放 skill，skill 都是個人使用（放置位置見 `rules-location.md`）。hook 也檢查 `tdd`，因為使用者 2026-11-06 要求每次寫程式前都走 TDD。hook 在 subagent 裡讀 subagent 自己的 transcript
- 審查由獨立的 subagent 做，範圍大的寫程式工作也交出去：寫程式的對話會認定自己的做法是對的，換一個沒看過對話的 subagent 審查比較容易看出問題；主對話也不會被測試輸出和 diff 撐大
- 交給 subagent 時，測試與正式程式分開（主對話自己做時，確認紅之後不改測試來讓它通過）：同一個 subagent 寫測試又寫程式，容易把測試寫成配合自己的實作，或在程式寫不出來時改測試讓它通過；分開後，測試只照主對話給的行為與依據寫，正式程式只能靠通過測試證明做對
- PR 留在主對話：commit、push、開 MR 照規則做，不需要沒看過對話的判斷，開 subagent 只多付一次載入 rules 與重新了解工作的 token；glab 的輸出短，主對話也最清楚 commit 該怎麼分
- 角色寫成固定的定義檔：角色規則就不會漏寫（漏寫載入 skill 會被 hook 擋下重來）；審查拿掉 Edit／Write，讓「只回報」由工具保證；回報固定只給摘要
- `coding-rules` 拆成正式程式與測試兩份（2026-11-18）：寫測試的 subagent 不用每一輪重送只和正式程式有關的規則。測試程式另訂兩條（預期值寫字面數字、測試函式內不放分支與迴圈），其餘正式程式規則不用在測試上
- 一次呼叫只做一件事、要修的項目開新 subagent：成本來自輪數乘上越長越大的對話，不是工具輸出。小任務約 0.1～2M cache read；連續做好幾件事、或用 SendMessage 接力的大任務是 10～23M
- mutant 由 `fw-mutant-writer` 寫：mutant 是檢查測試有沒有測到規格，由寫測試的一方出題，容易挑自己測試抓得到的改法。mutant 檔是 `.json`，hook 不檢查，這個 subagent 不用載入 `coding-rules`、`tdd`
- `fw-mutant-writer` 要更新既有 mutant 的 `kills`：新測試會打死改到同一段程式的既有 mutant，`kills` 沒更新就會是 `COLLATERAL`，而 MR pipeline 不跑 mutation，要等排程才發現。`TIMEOUT` 可能是機器忙造成的偶發，先重跑一次再判定；`TIMEOUT` 的餘裕（最慢測試 × 1.25 + 4 秒）要不要調大，待使用者決定
- `fw-mutant-writer` 用 `--reach` 查候選、一次一個正式程式檔：為了填 `kills` 整份讀測試檔、自己搭 gcov，會讓對話越長越貴。代價是每個正式程式檔的呼叫各多約 3～4 分鐘（controller）。省下的 token 與多出的時間是否划算待比較，基準與比較方式在 firmware-workflow #27、#31。`--reach` 只列「跑過那一行的測試」，不是判定，`kills` 仍照規格填
- 交件前的兩支檢查：編不過的 mutant 與打不死的 `kills`，`--coverage` 都查不到，不在交件前查就要等排程才發現
- `fw-mutant-writer` 除了 `--reach` 只跑 `--coverage`：使用者要求 mutation 不影響開發時間，而 `--changed` 在改到 mutant 檔時會退化成跑整個 json，在負載下要數小時。代價：寫錯的 `kills`、測不到的規格要等當晚的排程才知道，修正要另開 MR
- `fw-mutant-writer` 的 `--reach` 由主對話先預熱、map 存檔重用：不存檔時每次呼叫都要重建 map，等待會占掉大半的工具時間。存檔以輸入內容雜湊判斷能不能用（不含 mutant 檔），輸入有任何變動就整個重建；預熱放在綠之後，因為只有綠之後的正式程式才是 `--reach` 要查的程式。單一正式程式檔不預熱：map 只用一次，沒有重用的效益。效果待比較，基準在 firmware-workflow #41
