---
name: fw-review
description: 開 MR 前審查韌體分支的改動：先用內建 /code-review（high）找邏輯錯誤，再檢查設計依據（rules/design-basis.md）、對照分支要完成的 issue 裡的 spec 找漏做與多做，分「必須修正／建議修正／需人工對照手冊」三組只回報、不修改；使用者選定要修的項目（或自動執行時由 Claude 修完必須修正）後，用 glab 把審查紀錄與審查到的 commit SHA 寫進 MR 描述。Use when the user runs /fw-review, or asks to 審查這個分支、開 MR 前審查、review 韌體改動、更新 MR 的審查紀錄, or before Claude opens an MR for a branch that changes .c/.h files (see 自動執行).
---

# 韌體 MR 審查（fw-review）

開 MR 前由 Claude 審查分支的改動，結果寫進 MR 描述，再由人核准合併。Claude 的審查不取代人工核准：Claude 看不到電路圖，也不一定有手冊，硬體相關的判斷要人看。

## 自動執行

Claude 照 `rules/auto-commit-push-mr.md` 自己開 MR、而且分支改到 `.c`／`.h` 時，開 MR 前自動跑這個審查，和使用者執行 `/fw-review` 的差別：

- 第 1～6 步交給一個新的 subagent 做（Agent 工具，`general-purpose`），prompt 寫明 repo 路徑、分支、要它載入 `fw-review` 做到第 6 步回報為止、不修改任何檔案。寫程式的對話已經認定自己的做法是對的，沒看過這段對話的 subagent 比較容易看出問題
- 第 1 步缺設定、或沒有 `.coding-rules.json` 時，不自動補，停下來在回覆裡問使用者，這個分支先不開 MR
- 第 7 步由主對話把所有「必須修正」交給寫程式的 subagent 修（分工見 `rules/coding-rules-skill.md`），修完回到第 2 步，用新的審查 subagent 只審新的 commit；主對話認為某一項不該修（例如和 `docs/` 已決定的設計一致、回報有誤）時，不自己決定不修，寫進回覆請使用者決定
- 第 8 步交給 PR 的 subagent，不用先給使用者看，照 `rules/auto-commit-push-mr.md` 直接開 MR、寫紀錄
- 有以下任何一項時，開 MR 但**不設定通過後自動合併**，在回覆裡列出項目，請使用者處理後再合併：還有沒修的「必須修正」、有「需人工對照手冊」的項目、最後一行「沒有審到的部分」裡有要在硬體上確認的驗收條件。這些是本段開頭說的硬體判斷，要人看
- 都沒有時，照 `rules/auto-commit-push-mr.md` 設定通過後自動合併；「建議修正」寫進紀錄與回覆，不擋合併

下圖是自動執行時，審查結果怎麼決定要不要自動合併：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart TD
    A["分支改到 .c／.h"] --> B["新的 subagent<br/>做第 1～6 步，只回報"]
    B --> C{"有必須修正？"}
    C -- 有，Claude 認為該修 --> D["寫程式的 subagent 修正<br/>回到第 2 步審新的 commit"]
    D --> B
    C -- 有，Claude 認為不該修 --> F["開 MR，不設定自動合併<br/>回覆裡請使用者決定"]
    C -- 沒有 --> E{"有需人工對照手冊、<br/>要在硬體上確認的項目？"}
    E -- 有 --> F
    E -- 沒有 --> G["PR 的 subagent 開 MR、寫紀錄<br/>設定通過後自動合併"]
```

審查只找三種問題，寫法規則（命名、巢狀、禁用函式、MISRA）不在這裡審，已經由 cppcheck、CRAP、行數檢查和 commit 前的 hook 負責：

- **邏輯錯誤**：在某個輸入或狀態下會得到錯的結果、當機、漏掉檢查
- **設計沒有依據**：判斷、格式、參數值、流程沒有寫出事先規定的依據，或是從結果回推的規則（依 `rules/design-basis.md`，對話開始時已經放進對話；沒看到時讀這個 skill 目錄的 `../../rules/design-basis.md`）
- **和 spec 不符**：這個分支要完成的 issue（`to-spec` 寫的 spec、`to-tickets` 拆的 ticket）裡的驗收條件漏做，或改了 issue 沒有要求、甚至寫在 Out of Scope 的東西

下圖是整個流程：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart TD
    A["1 讀設定<br/>.coding-rules.json"] --> B{"缺 target_branch、<br/>hal_dirs？"}
    B -- 缺 --> C["問使用者，<br/>同意後寫進設定檔"]
    C --> D
    B -- 不缺 --> D{"2 這個分支的 MR<br/>已經有審查紀錄？"}
    D -- 沒有 --> E["範圍：origin/目標分支...HEAD"]
    D -- 有，SHA 是 HEAD 的祖先 --> F["範圍：紀錄的 SHA..HEAD<br/>改到審過的函式就整個函式重審"]
    D -- 有，但 SHA 不是祖先 --> E
    E --> G["3 內建 /code-review high<br/>參數帶第 2 步的範圍"]
    F --> G
    G --> H["4 檢查設計依據"]
    H --> S{"5 分支有對應的 issue？"}
    S -- 有 --> T["逐條對照驗收條件<br/>找漏做、多做"]
    S -- 沒有 --> I
    T --> I["6 分三組回報，不修改"]
    I --> J["7 使用者選要修的項目<br/>邏輯錯誤先寫重現測試"]
    J --> K{"必須修正都修完<br/>或寫了不修的原因？"}
    K -- 否 --> J
    K -- 是 --> L["8 glab 寫進 MR 描述"]
```

## 1. 讀設定

讀 repo 根目錄的 `.coding-rules.json`，這次要用的欄位：

| 欄位 | 用途 |
|---|---|
| `target_branch` | MR 的目標分支，審查範圍的起點 |
| `hal_dirs` | HAL 層的目錄（glob），檢查邏輯層有沒有直接碰硬體時用（coding-rules「碰硬體的程式只放 HAL 層」） |
| `exclude` | 廠商產生的程式，不審查 |

- 使用者執行時另外指定目標分支，就以指定的為準（只用在這一次，不寫回設定檔）
- `target_branch` 或 `hal_dirs` 缺少時，停下來問使用者，使用者同意後寫進 `.coding-rules.json`，並把它列為這個分支要 commit 的改動。不從 git 歷史、分支名稱或目錄名稱推測
- 沒有 `.coding-rules.json` 時，表示這個專案還沒宣告要套用 coding-rules 的規則，先問使用者要不要建立

## 2. 決定審查範圍

先用 `glab mr list --source-branch <目前的分支>` 找這個分支開著的 MR，再讀它的描述（`glab mr view <編號>`），找 `<!-- fw-review:start -->` 與 `<!-- fw-review:end -->` 之間的紀錄：

比較的起點一律用遠端的目標分支：先 `git fetch`，範圍寫成 `origin/<target_branch>`。本機的目標分支可能落後，落後時會把別人已經合併的改動也算進這個分支（`glab --target-branch` 照舊用不帶 `origin/` 的名稱）。

- **沒有 MR，或描述裡沒有紀錄**：範圍是 `git diff origin/<target_branch>...HEAD`（三個點：從分叉點算起，只看這個分支多出的改動）
- **有紀錄，而且紀錄的「審查到的 commit」是 HEAD 的祖先**（`git merge-base --is-ancestor <SHA> HEAD` 成功）：只審新的 commit，範圍是 `git diff <SHA>..HEAD`。新 commit 改到的函式，如果先前審過的範圍（`<target_branch>...<SHA>`）也改過，就讀整個函式目前的內容，整個重審
- **有紀錄，但 SHA 不是 HEAD 的祖先**（rebase、force push 之後）：舊紀錄對不上現在的 commit，整個分支重審。例外：用 `git range-diff <舊的分叉點>..<紀錄的 SHA> origin/<target_branch>..HEAD` 確認審過的那些 commit 內容沒有變（每一列都是 `=`）時，沿用舊的審查結果，只審新的 commit，並在紀錄寫出舊 SHA 對應的新 SHA

範圍內扣掉 `exclude` 的檔案。範圍裡沒有任何改動時，告訴使用者並停止。

## 3. 找邏輯錯誤

用 Skill 工具呼叫內建的 `code-review`，等級 `high`，參數一定要帶第 2 步的範圍，例如 `high origin/AB_Bank...HEAD`、`high 191f20c..HEAD`。不帶範圍時 code-review 會自己決定審什麼：2026-11-04 驗證時沒帶範圍，它審了整段舊的改寫，回報看起來正常，卻完全沒審到要審的改動。

`high` 的依據是 2026-11-04 用 bootloader 歷史上的 bug 驗證的結果（5 個找到 4 個，見導入計畫「用歷史上的 bug 驗證」）；漏掉的是要看 HAL 實作才知道的對齊問題。`max`、`ultra` 只有使用者明確要求時才用。

`code-review` 回報後，確認它審的檔案和第 2 步的範圍一致；不一致時（例如只審了未 commit 的改動），在回報裡寫出漏掉的檔案，自己補審那些檔案的邏輯，不假裝已經審過。

## 4. 檢查設計依據

對範圍內每個新增或修改的**判斷、格式、參數值、流程**檢查：

- **有沒有寫依據**：註解、commit 訊息或文件有沒有寫出規格、手冊章節、協定定義、需求、已決定的事項。只寫「實測可以」「目前的檔案是這樣」不算依據
- **依據對不對**：依據的文件在 repo 裡（例如 `docs/` 底下的手冊、規格），就打開那個章節，對照數值與條件；文件不在 repo 裡，或是要看電路圖、errata 才能確認的，列為「需人工對照手冊」，寫出要對照的文件與章節，不推測對錯
- **是不是回推**：從內容的特徵推測（看向量表位址判斷檔案對不對、看檔案大小猜類型）、資料用在它規定以外的用途、同一個判斷加了第二套依據的「保險」檢查
- **邏輯層有沒有直接碰硬體**：`hal_dirs` 以外的檔案直接存取暫存器或呼叫廠商 SDK。只檢查 `.coding-rules.json` 的 `cppcheck_projects` 裡 `project_dir` 底下的檔案（和 `tools/check_changes.py` 用同一個依據）：主機端測試的假 HAL（例如 `tools/test/fake/`）在 PC 上執行，不是韌體的邏輯層
- **和已經決定的事項衝突**：code-review 回報的項目如果和 repo 的 `docs/` 裡已經決定、寫明原因的設計衝突（例如「沒有 metadata 的 bank 不啟動」），不列為必須修正，改成在回報裡寫出那份文件的章節

## 5. 對照 spec

先找這個分支要完成的 issue，依序看：使用者執行時指定的 issue、第 2 步找到的 MR 描述裡的 `Closes #N`、這個分支的 commit 訊息裡的 `#N`。都沒有時，在回報最後一行寫「沒有對應的 issue，未對照 spec」，跳過這一步，不從分支名稱或改動內容推測是哪個 issue。

找到後用 `glab issue view <N> --comments` 讀 issue；issue 的 `## Parent` 指到 spec 時，也讀那份 spec。依下圖逐條對照第 2 步的範圍：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart TD
    A["issue 的一條驗收條件"] --> B{"範圍內有做到？"}
    B -- 有 --> C["不列"]
    B -- 沒有 --> D{"要硬體才能驗證？"}
    D -- 是 --> E["寫在最後一行的<br/>沒有審到的部分"]
    D -- 否 --> F["漏做：必須修正"]
    G["範圍內的一處改動"] --> H{"issue 有要求？"}
    H -- 有 --> C
    H -- 沒有 --> I{"寫在 Out of Scope？"}
    I -- 是 --> J["多做：必須修正"]
    I -- 否 --> K["多做：建議修正<br/>建議另開 issue"]
```

- **漏做**：issue 的 `## Acceptance criteria`（spec 是 `## User Stories` 與 `## Implementation Decisions`）裡，範圍內找不到對應改動的項目。要燒錄、HIL、量測才能確認的條件，讀程式看不出有沒有做到，不列為漏做，寫在最後一行「沒有審到的部分」，請使用者在硬體上確認
- **多做**：範圍內的改動，issue 裡找不到要求它的項目。為了完成驗收條件必須跟著改的地方（例如介面改了，呼叫端跟著改）不算多做
- 例子：ticket 的驗收條件是「收到版本較舊的韌體時拒絕更新」與「拒絕時回錯誤碼 0x05 給 PC 工具」，範圍裡只有拒絕的判斷、沒有回錯誤碼 → 第二條是漏做；範圍裡另外改了 LoRa 的重送次數 → issue 沒有要求，是多做

## 6. 回報

**只回報，不修改程式碼。** code-review 回報的寫法問題（magic number、命名、`static`、重複的程式）不列：不在這個審查的範圍。分三組列出，每一項寫：`檔案:行號`、問題、會在什麼情況出錯（具體的輸入或狀態 → 錯的結果）、建議的修法：

1. **必須修正**：有具體出錯情境的邏輯錯誤；完全沒有依據的判斷或數值；依據的文件在 repo 裡，對照後不一致；spec 的漏做、改了 Out of Scope 的多做（位置寫 issue 的驗收條件，例如 `#12 驗收條件 2`）
2. **建議修正**：可能有問題但說不出具體出錯情境；依據寫得不完整（例如只寫手冊名稱沒寫章節）；issue 沒有要求的其他多做
3. **需人工對照手冊**：依據的文件不在 repo 裡、硬體時序、暫存器、errata

最後一行寫各組數量、審查到的 commit（`git rev-parse HEAD`）、對照的 issue，以及沒有審到的部分。

## 7. 修正

使用者選要修哪幾項後，主對話把這些項目交給寫程式的 subagent（分工見 `rules/coding-rules-skill.md`）：

- subagent 改程式前先載入 skill：寫測試的載入 `coding-rules`、`tdd`，寫正式程式的只載入 `coding-rules`（見各自的定義檔）
- 修邏輯錯誤時先寫一個能重現問題、目前會失敗的測試，確認它失敗後再修（coding-rules「修 bug 先寫能重現的測試」）
- 修完並 commit 後，回到第 2 步只審新的 commit
- 使用者決定不修的「必須修正」，請使用者說明原因，寫進紀錄
- 「必須修正」每一項都已經修正，或寫了不修的原因，才進到第 8 步。「建議修正」「需人工對照手冊」不擋，寫進紀錄

## 8. 寫進 MR 描述

紀錄的格式以 repo 裡的 `.gitlab/merge_request_templates/fw-review.md` 為準。repo 沒有這個檔案時，問使用者要不要從這個 skill 目錄的 `mr-template.md` 複製過去（同意後列為這個分支要 commit 的改動），不自己另外寫一套格式。

1. 先 push 分支，確認 `git rev-parse HEAD` 和遠端分支一致：紀錄的 SHA 要是 MR 上看得到的 commit
2. 依範本填入這次的結果。補審時保留原本的項目，更新「審查到的 commit」，在「補審紀錄」加一列
3. 寫進 MR：
   - 還沒有 MR：`glab mr create --source-branch <分支> --target-branch <target_branch> --title "<標題>" --description "<內容>"`；第 5 步找到的每個 issue，在「改動說明」寫一行 `Closes #N`
   - 已經有 MR：只替換描述裡 `<!-- fw-review:start -->` 到 `<!-- fw-review:end -->` 之間的內容，其他內容保留，再用 `glab mr update <編號> --description "<內容>"` 寫回
4. 寫完用 `glab mr view <編號>` 確認紀錄的 SHA 和 MR 最新的 commit 一致，把 MR 網址給使用者

使用者執行 `/fw-review` 時，開 MR、改 MR 描述前先把要寫的內容給使用者看過，使用者同意後再執行；自動執行時照上面「自動執行」一段，不用先問。
