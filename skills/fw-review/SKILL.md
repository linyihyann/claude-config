---
name: fw-review
description: 開 MR 前審查韌體分支的改動（邏輯錯誤、設計依據、對照 issue 的 spec、工具查不到的 coding-rules），只回報不修改，結果寫進 MR 描述。Use when the user runs /fw-review, or asks to 審查這個分支、開 MR 前審查、review 韌體改動、更新 MR 的審查紀錄, or before Claude opens an MR for a branch that changes .c/.h files (see 自動執行).
---

# 韌體 MR 審查（fw-review）

開 MR 前審查分支的改動，結果寫進 MR 描述，再由人核准合併。審查不取代人工核准：Claude 看不到電路圖，也不一定有手冊，硬體相關的判斷要人看。

## 誰做哪一步

- **第 1～6 步（審查）**：`fw-reviewer` subagent 做，只回報、不修改、不寫 MR。沒看過寫程式那段對話的 subagent 比較容易看出問題
- **第 7～8 步（修正、寫進 MR）**：主對話做，讀 [after-review.md](after-review.md)

自動執行：Claude 照 `rules/auto-commit-push-mr.md` 自己開 MR、而且分支改到 `.c`／`.h` 時，開 MR 前由主對話交派 `fw-reviewer`。第 1 步缺設定、或沒有 `.coding-rules.json` 時，不自動補，停下來在回覆裡問使用者，這個分支先不開 MR。使用者執行 `/fw-review` 時流程相同，要修的項目由使用者選。

## 審查找什麼

- **邏輯錯誤**：在某個輸入或狀態下會得到錯的結果、當機、漏掉檢查
- **設計沒有依據**：判斷、格式、參數值、流程沒有寫出事先規定的依據，或是從結果回推的規則（依 `rules/design-basis.md`；對話裡沒看到時讀這個 skill 目錄的 `../../rules/design-basis.md`）
- **和 spec 不符**：分支要完成的 issue 裡的驗收條件漏做，或改了 issue 沒有要求、甚至寫在 Out of Scope 的東西
- **違反工具查不到的寫法規則**：見第 4 步最後一項。禁用函式、MISRA、cppcheck 已由 commit 前的 hook 檢查，CRAP 由 CI 檢查，這裡不重複

## 1. 讀設定

讀 repo 根目錄的 `.coding-rules.json`：

- `target_branch`：MR 的目標分支，審查範圍的起點。使用者另外指定時以指定的為準（只用這一次，不寫回）
- `hal_dirs`：HAL 層的目錄（glob），檢查邏輯層有沒有直接碰硬體時用
- `test_dirs`：測試程式的目錄（glob），第 4 步決定每個檔案用哪一份寫法規則審查
- `exclude`：廠商產生的程式，不審查

`target_branch`、`hal_dirs` 或 `test_dirs` 缺少時，停下來回報，不從 git 歷史、分支名稱或目錄名稱推測；使用者同意後寫進 `.coding-rules.json`，列為這個分支要 commit 的改動。沒有 `.coding-rules.json`，表示專案還沒宣告套用 coding-rules，回報並問要不要建立。

## 2. 決定審查範圍

glab 指令照 `references/glab.md`（有的 repo 用 `glab mr ...`、`glab issue ...` 會回 404，改用 `glab api`）。

先 `git fetch`，起點一律用 `origin/<target_branch>`：本機的目標分支可能落後，會把別人已合併的改動算進來。找這個分支開著的 MR，讀描述裡 `<!-- fw-review:start -->` 與 `<!-- fw-review:end -->` 之間的紀錄：

- **沒有 MR，或沒有紀錄**：範圍是 `git diff origin/<target_branch>...HEAD`（三個點：從分叉點算起）
- **有紀錄，而且紀錄的「審查到的 commit」是 HEAD 的祖先**（`git merge-base --is-ancestor <SHA> HEAD` 成功）：範圍是 `git diff <SHA>..HEAD`。新 commit 改到的函式，如果先前審過的範圍（`<target_branch>...<SHA>`）也改過，讀整個函式目前的內容整個重審
- **有紀錄，但 SHA 不是 HEAD 的祖先**（rebase、force push 之後）：整個分支重審。例外：`git range-diff <舊的分叉點>..<紀錄的 SHA> origin/<target_branch>..HEAD` 每一列都是 `=` 時，沿用舊結果只審新的 commit，並在回報寫出舊 SHA 對應的新 SHA

範圍內扣掉 `exclude` 的檔案。範圍裡沒有改動時，回報並停止。

## 3. 找邏輯錯誤

用 Skill 呼叫內建的 `code-review`，等級 `high`，參數一定帶第 2 步的範圍（例如 `high origin/AB_Bank...HEAD`、`high 191f20c..HEAD`）：不帶範圍時它會自己決定審什麼，曾經審了別的改動，回報看起來正常卻沒審到要審的。參數也要帶 `repo=<要審的 repo 的絕對路徑>`，路徑含空白時加引號（例如 `high 191f20c..HEAD repo="D:/01. Project/xxx"`；這台電腦的 repo 路徑都含空白）：code-review 審的是目前資料夾的 git，subagent 的資料夾不能切換，和要審的 repo 不同時審不到要審的內容。`fw-reviewer` 呼叫時，`hooks/check_review_cwd.py` 核對 `repo=` 等於目前資料夾的 git 根目錄，不同或沒寫就擋下；擋下時不呼叫 code-review，改用 `git -C <repo> diff <範圍>` 逐行審，並在回報「沒有審到的部分」寫「code-review 未跑：目前資料夾不是要審的 repo」。`max`、`ultra` 只有使用者明確要求時才用。`high` 的依據：用 bootloader 歷史上的 5 個 bug 驗證找到 4 個（漏掉的是要看 HAL 實作才知道的對齊問題）；這是以前的量測，之後換過模型，沒有重測的紀錄。內建的 `code-review` 現在預設不列小問題與改動之前就有的 bug。

回報後確認它審的檔案和第 2 步的範圍一致；不一致時（例如只審了未 commit 的改動）自己補審漏掉的檔案，並在回報寫出補審了哪些。

## 4. 檢查設計依據與寫法規則

對範圍內每個新增或修改的**判斷、格式、參數值、流程**檢查：

- **有沒有寫依據**：註解、commit 訊息或文件有沒有寫出規格、手冊章節、協定定義、需求、已決定的事項。「實測可以」「目前的檔案是這樣」不算依據
- **依據對不對**：依據的文件在 repo 裡（例如 `docs/` 底下的手冊、規格），打開那個章節對照數值與條件；文件不在 repo 裡、或要看電路圖、errata 才能確認的，列為「需人工對照手冊」，寫出要對照的文件與章節，不推測對錯
- **是不是回推**：從內容的特徵推測（看向量表位址判斷檔案對不對、看檔案大小猜類型）、資料用在它規定以外的用途、同一個判斷加了第二套依據的「保險」檢查
- **邏輯層有沒有直接碰硬體**：`hal_dirs` 以外的檔案直接存取暫存器或呼叫廠商 SDK。只檢查 `.coding-rules.json` 的 `cppcheck_projects` 裡 `project_dir` 底下的檔案（和 `tools/check_changes.py` 同一個依據）：主機端測試的假 HAL（例如 `tools/test/fake/`）不是韌體的邏輯層
- **和已經決定的事項衝突**：code-review 回報的項目和 repo 的 `docs/` 裡已決定、寫明原因的設計衝突（例如「沒有 metadata 的 bank 不啟動」）時，不列為必須修正，寫出那份文件的章節
- **寫法規則**：依範圍內改到的檔案種類載入（種類由 `test_dirs` 決定，不從檔名推測），只看改到的地方（照 `coding-rules` 開頭的「新舊程式碼的範圍」；標頭檔例外，見下面「標頭檔」）：
  - 一律用 Skill 載入 `coding-rules`（共用：命名、註解、格式）
  - 有正式程式（不在 `test_dirs` 的 `.c`／`.h`）：再載入 `coding-rules-production`，並讀它「特定情況的規則」列的六份檔案。對新增或改到的函式，檢查工具查不到的規則：函式行數與巢狀層數、`switch` 與狀態機的寫法、`if` 條件、邊界檢查、中斷與共用資料、錯誤處理（回傳值、輪詢逾時）、斷電後收斂、HAL 層不自己 reset、`#define` 常數、函式的參數與行為（參數不超過 4 個、不用 `bool` 參數切換行為、`is_`／`get_` 不改狀態）
  - 標頭檔：分支改到的正式程式 `.h` 整份檢查，不只看改到的行（`coding-rules-production` 的「標頭檔只放對外的函式」節內規定）；`generated_headers`、`vendor_headers` 列出的標頭不照這節檢查。先在 repo 根目錄執行 `python ~/.claude/skills/coding-rules/tools/check_headers.py --repo . --base <目標分支的 remote ref>`，輸出的 `FAIL` 每一項列為必須修正；`CHECK` 逐項依該節的例外判斷（`const` 結構指標的函式是不是原本參數超過 4 個、前置處理指令是否必要），不符例外的列為必須修正；`INFO` 的常數標頭用 Grep 確認每個常數有兩個以上的 `.c` 使用，只有一個的列為必須修正。`CHECK` 的 `註解:` 項（超過 6 行、沒有接著宣告的模組說明）只對本分支新增或改到的註解列為必須修正（內容移到 `.c` 或刪減）；既有的註解不在這個分支改，列在回報另開 issue。腳本看不出的再人工看：註解只寫對外函式的說明（模組的整體說明、封包格式、內部狀態放 `.c`），照 `coding-rules` 的四項格式。腳本的摘要行（`check_headers: ...`）貼進回報；腳本跑不了時寫「check_headers 未跑」與原因，改成逐項人工檢查
  - 有測試程式（在 `test_dirs` 的檔案）：再載入 `coding-rules-test`，只用它審查測試檔；不用 `coding-rules-production` 的規則審查測試（例如預期值寫字面數字不算違反 `#define` 常數）
  - 兩種都有時三份都載入，各自只用在對應的檔案
  - 共用規則的檢查：變數名稱、註解

## 5. 對照 spec

找分支要完成的 issue，依序看：使用者指定的 issue、第 2 步 MR 描述裡的 `Closes #N`、分支 commit 訊息裡的 `#N`。都沒有時，回報最後一行寫「沒有對應的 issue，未對照 spec」，跳過這一步，不從分支名稱或改動內容推測。

讀 issue 與留言；issue 的 `## Parent` 指到 spec 時也讀 spec。逐條對照第 2 步的範圍：

- **漏做**：issue 的 `## Acceptance criteria`（spec 是 `## User Stories` 與 `## Implementation Decisions`）裡，範圍內找不到對應改動的項目 → 必須修正。要燒錄、HIL、量測才能確認的條件，讀程式看不出有沒有做到，不列為漏做，寫在最後一行「沒有審到的部分」
- **多做**：範圍內的改動，issue 裡找不到要求它的項目。寫在 Out of Scope 的 → 必須修正；其他 → 建議修正，建議另開 issue。為了完成驗收條件必須跟著改的地方（例如介面改了，呼叫端跟著改）不算多做
- 例子：驗收條件是「收到版本較舊的韌體時拒絕更新」與「拒絕時回錯誤碼 0x05 給 PC 工具」，範圍裡只有拒絕的判斷、沒有回錯誤碼 → 第二條是漏做；範圍裡另外改了 LoRa 的重送次數 → 多做

## 6. 回報

**只回報，不修改程式碼、不寫 MR。** 分三組，每項寫：`檔案:行號`、問題、會在什麼情況出錯（具體的輸入或狀態 → 錯的結果）、建議的修法、優先順序（照 `D:\claude-config\references\priority-matrix.md` 標 P1～P4，三組都標）；缺測試的項目註明：

1. **必須修正**：有具體出錯情境的邏輯錯誤；完全沒有依據的判斷或數值；依據的文件在 repo 裡、對照後不一致；spec 的漏做、改了 Out of Scope 的多做（位置寫 issue 的驗收條件，例如 `#12 驗收條件 2`）
2. **建議修正**：可能有問題但說不出具體出錯情境；依據寫得不完整（例如只寫手冊名稱沒寫章節）；issue 沒有要求的其他多做；違反寫法規則（寫出違反的 coding-rules 章節）；改到的函式內，照 `coding-rules-production`「多餘的步驟要刪除」可以刪的步驟（寫出依據、讀者 Grep 的結果，處理欄標「本 MR 刪」；碰硬體或斷電收斂的步驟不標，照一般的建議修正另開 issue，issue 寫明要人工確認）
3. **需人工對照手冊**：依據的文件不在 repo 裡、硬體時序、暫存器、errata

「必須修正」的每一項另外標出原因分類（工具／寫法規則／情境／專案知識／一次性，定義見 `after-review.md` 第 7.5 步）和一句理由，例如「工具：改動的行可以用 regex 找出沒檢查的回傳值」；分類是「寫法規則」而 coding-rules 已經有這條時，寫出章節，主對話會改放到工具那一層。

最後一行寫各組數量、審查到的 commit（`git rev-parse HEAD`）、對照的 issue，以及沒有審到的部分。
