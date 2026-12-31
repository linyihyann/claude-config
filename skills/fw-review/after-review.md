# 審查之後：修正與寫進 MR（主對話做）

審查（第 1～6 步）回報後，由主對話做這兩步。

## 7. 修正

要修的項目：使用者執行 `/fw-review` 時由使用者選；自動執行時是全部的「必須修正」，加上下面可以一起修的「建議修正」。主對話交給寫程式的 subagent（分工見 `rules/coding-rules-skill.md`，交派前先讀 `D:\claude-config\references\subagent-dispatch.md`；審查要修的項目開新的 subagent，不用 SendMessage 接回原本的）：

- 邏輯錯誤與缺測試的項目，先交給寫測試的 subagent 寫能重現問題、目前會失敗的測試（coding-rules「修 bug 先寫能重現的測試」），再交給寫正式程式的 subagent 修
- 這一輪要修的全部修完並 commit 後，才用新的審查 subagent 回到第 2 步，只審新的 commit，一輪只補審一次。修正只改了註解或 `.md` 時不用補審：`open_mr.py check` 會比對去掉註解後的程式，印出「不用補審」才算
- 主對話認為某一項不該修（例如和 `docs/` 已決定的設計一致、回報有誤）時，不自己決定不修，寫進回覆請使用者決定；使用者決定不修的「必須修正」，請使用者說明原因，寫進紀錄；剩下的工作另開 issue 追蹤時，處理欄寫「不修：<原因>，另開 #N」，這一項不擋合併（見下面「自動執行時要不要合併」）
- 「必須修正」每一項都已經修正、或寫了不修的原因，並做完第 7.5 步，才進到第 8 步。「建議修正」「需人工對照手冊」不擋，寫進紀錄
- 「建議修正」依初審的結果處理：
  - 初審有「必須修正」要在這個 MR 修時：反正要補審，小的建議修正一起修，處理欄寫「已修正 `<commit>`」，和必須修正分開 commit。「小的」要同時符合：只動這個分支已經改到的檔案；不改變行為，例如註解、命名、`U` 後綴、沒用到的 `#include`、補強既有測試的斷言。拿不準時另開 issue
  - 初審沒有「必須修正」要修、或建議修正是補審才提出的：不修程式，另開 issue。只改註解的可以直接修（不用補審）
  - 不符合「小的」的：另開 issue
- 另開 issue 時，寫進 MR 描述的「建議修正」表，處理欄寫「另開 #N」，並照 `rules/auto-commit-push-mr.md` 的「Issue」另開 issue（一項一張，同一個檔案的可以併成一張），加上審查標的 `P1`～`P4` label（併成一張時取最前面的）。使用者在對話裡指定要修的，才在這個 MR 修。例外：審查標「本 MR 刪」的多餘步驟（`coding-rules-production`「多餘的步驟要刪除」），在這個 MR 刪：缺測試先交 `fw-test-writer`，再交 `fw-code-writer` 刪除並獨立 commit，刪完請審查再看 diff（使用者 2026-12-14 決定）。原因：沒有必須修正時，改了程式就要多審一次；basestation 125K 長度分支兩輪審查的必須修正都是「無」，第二輪只因為照建議修正改了註解與 mutant（使用者 2026-11-20 要求）。有必須修正時本來就要補審，另開 issue 反而多跑一次修改、審查與 MR：2026-12-07～23 的 40 次初審有 25 次有必須修正，25 次都同時有建議修正（使用者 2026-12-24 決定一起修）。補審才提出的一律另開 issue，是為了不讓審查一輪接一輪。補審不縮小成只核對修正項目：同期 37 次補審有 12 次又找到必須修正，5 次是正式程式的邏輯錯誤。效果待比較：初審與補審用量的中位數是 1.83M、1.17M cache read

## 7.5 回饋：讓同一類錯誤不再出現

第 7 步只修好這一次；寫程式的 subagent 每次都是新開的，看不到之前的審查。每個「必須修正」修好後，照審查回報的「原因分類」把防止方法放進最早擋得住它的一層：

| 分類 | 放哪裡 | 判斷 |
|---|---|---|
| 工具 | `skills/coding-rules/tools/check_changes.py`（或 cppcheck 的 MISRA 規則），附測試 | 錯誤是固定的程式樣式，可以只看改動的行判斷 |
| 寫法規則 | `coding-rules-production` 或 `coding-rules-test` | 工具查不到，但可以寫成不限這個 repo、不限這段程式的規則 |
| 情境 | `to-tickets` 的「Firmware repos」，或 `references/scenario-checklist.md` | 漏測、漏做的情境、邊界或失敗路徑，issue 或情境清單本來就該列出 |
| 專案知識 | repo 的 `docs/`、`GLOSSARY.md`、ADR | 只有這個專案才成立的事實（封包格式、硬體接法、已決定的設計） |
| 一次性 | 不加，第 7 步的重現測試就是防護 | 沒辦法寫成通用規則的邏輯錯誤 |

- 寫規則前先 Grep 有沒有已經涵蓋的規則：已經有規則還是犯錯，代表這一層擋不住，改放上面那一層（寫法規則 → 工具），不要在同一層再寫一次
- 拿不準是「寫法規則」還是「一次性」時選一次性：每多一條規則，每次都要跟著 skill 重送給 subagent，規則越多越容易被忽略
- 「建議修正」「需人工對照手冊」不用做這一步
- 「專案知識」改在這個 MR 的 repo，和修正放在同一個分支（同一件工作），commit 分開。「工具」「寫法規則」「情境」改在 `D:\claude-config`，另開分支與 MR，不擋這個 MR；「防止再犯」欄寫那個 MR 的連結
- 每一項都用 `log_failure.py` 記一筆（`rules/errors-once.md`）：`python D:/claude-config/skills/ci-fix/log_failure.py add --repo "<repo 路徑>" --stage <寫出這個錯誤的階段> --mr <MR 或 issue 編號> --job "review:<一句話>" --type <種類> --category <類別> --evidence "<審查回報的檔案:行號與問題>" --solution "<放進哪裡、寫了什麼>" --level <強度> --where <檔案> [--quote "<寫進檔案的一句>"] [--scenario "<該補進情境清單的情境>"]`
  - 階段：缺測試、情境漏了 → `fw-test-writer`；正式程式的邏輯或寫法 → `fw-code-writer`；mutant 的問題 → `fw-mutant-writer`；審查本該抓到卻漏看（後來由 CI 或使用者發現）→ `fw-reviewer`
  - 類別：已經有規則、工具或清單項目卻沒做到 → `skipped-step`；本來就沒有擋住它的檢查或情境 → `wrong-logic`（沒想清楚）或 `missing-in-checklist`（設計有問題）
  - 強度對應上表：工具 → `script`；寫法規則、專案知識 → `rule`；情境 → `checklist`；一次性（重現測試）→ `script`
  - 同一個錯誤第二次出現時，腳本會拒絕強度沒有高於上次的方案：先分析上次放的那一層為什麼沒擋住，再往上放
  - 下一次呼叫同一階段的 subagent 時，它開工前會執行 `lessons` 看到 `log`、`rule`、`checklist` 層的教訓
- 每一項的處理寫進審查紀錄「必須修正」表的「防止再犯」欄（第 8 步）。之後同一類錯誤又出現時，看這一欄就知道上次放在哪一層、這次要往上放

原因：使用者 2026-11-27 問怎樣讓 fw-review 抓到的錯下次不再出現。之前只手動做過一次（`hold_reply_for_slot()` 3 個呼叫端只測兩個 → 加了情境清單），沒有固定步驟時要靠每次想起來。

## 8. 寫進 MR 描述

glab 指令照 `references/glab.md`（有的 repo 用 `glab mr ...` 會回 404，改用 `glab api`）。

MR 描述的「改動說明」「Evidence」「Merge Danger」照 `pr` skill 的「韌體專案的補充」寫；這個步驟只負責審查紀錄那一段。

紀錄的格式以 repo 裡的 `.gitlab/merge_request_templates/fw-review.md` 為準。repo 沒有這個檔案時，問使用者要不要從這個 skill 目錄的 `mr-template.md` 複製過去（同意後列為這個分支要 commit 的改動），不另外寫一套格式。

改 `<!-- fw-review:start -->`、`<!-- fw-review:end -->` 標記時，同一件工作要改完下面各處，不然舊範本開出的 MR 對不上標記，`open_mr.py check` 找不到審查紀錄（firmware-workflow #7）：

- claude-config：`skills/open-mr/open_mr.py`（`FW_BLOCK`）與它的測試、`skills/fw-review/`、`skills/pr/SKILL.md`
- 各韌體 repo 的 `.gitlab/merge_request_templates/fw-review.md`：2026-12-21 查到 bootloader（`AB_Bank`、`LoRa_Security`）、controller（`LoRa_Collision`、`LoRa_Security`）有這個檔案，basestation 沒有。改之前用 `git ls-tree` 重查；這些 repo 與分支列在改標記的 MR 描述

1. 先 push 分支，確認 `git rev-parse HEAD` 和遠端分支一致：紀錄的 SHA 要是 MR 上看得到的 commit
2. 依範本填入這次的結果。補審時保留原本的項目，更新「審查到的 commit」，在「補審紀錄」加一列
3. 寫進 MR：
   - 還沒有 MR：用 `open-mr` skill 的 `open_mr.py check`、`create` 開 MR（`create` 會自己 push，上面第 1 步的確認改看它印出的「審查 SHA」那一項），第 5 步找到的每個 issue，在「改動說明」寫一行 `Closes #N`
   - 已經有 MR：讀回現有的描述存成檔案，只換掉 `<!-- fw-review:start -->` 到 `<!-- fw-review:end -->` 之間的內容，再用 `tools/put_description.py` 整份寫回（指令見 `references/glab.md` 的「改 issue／MR 的內文」）
4. 寫完讀回 MR，確認紀錄的 SHA 等於 MR 最新的 commit，或之後只改了註解與 `.md`（以 `open_mr.py check` 的「審查 SHA」為準），把 MR 網址給使用者

使用者執行 `/fw-review` 時，開 MR、改 MR 描述前先把要寫的內容給使用者看過，同意後再執行；自動執行時不用先問。

## 自動執行時要不要合併

有以下任何一項時，開 MR、監看 pipeline，但**通過後不合併**，在回覆裡列出項目，請使用者處理後再合併（硬體判斷要人看）：

- 還有沒修的「必須修正」。例外：處理欄寫了「另開 #N」，剩下的工作已有 issue 追蹤，不擋合併（使用者 2026-12-18 決定：controller !141 的必須修正是既有問題，已另開 #172，仍被判為不合併，使用者說明剩下的工作已另開 issue 就可以關原 issue、合併 MR）；沒有另開 issue 的「不修」仍不合併
- 有「需人工對照手冊」的項目
- 「沒有審到的部分」裡有要在硬體上確認的驗收條件

這些項目同時寫進 MR 描述的 Merge Danger，並說明為什麼沒合併。

都沒有時，照 `rules/auto-commit-push-mr.md`，pipeline 通過後由 Claude 合併；「建議修正」寫進紀錄與回覆，不擋合併。
