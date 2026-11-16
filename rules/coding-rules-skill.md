# 程式寫法的規則

程式寫法的規則放在個人 skill `coding-rules`（`D:\claude-config\skills\coding-rules\SKILL.md`）：

- 寫程式或改程式之前（包括只改一行、在回覆裡提出程式碼修改），先載入 `coding-rules`，照裡面的規則寫
- 新增或修改程式寫法的規則時，寫進這個 skill，不寫在這個檔案
- 寫程式或改程式之前，也載入 `tdd`，照 TDD 的順序做（先寫會失敗的測試，再寫程式讓它通過）；測試做不到的修改，照 `coding-rules` 的「修 bug 先寫能重現的測試」在回覆裡寫出重現步驟和預期結果
- TDD 與 `fw-review` 都交給獨立的 subagent 執行，主對話不自己做：
  - TDD：主對話整理好要做的行為、測試怎麼驗證、相關檔案，交給新的 subagent；subagent 自己載入 `coding-rules`、`tdd`，照紅→綠→重構寫測試和程式，回報測試的實際輸出與改過的檔案
  - `fw-review`：整個審查（不只第 1～6 步）交給另一個新的 subagent，不用寫程式的那個 subagent，也不在主對話做；subagent 只回報結果，要修的項目由主對話再交給 TDD 的 subagent 修
  - 主對話只負責拆工作、對照 subagent 回報的實際輸出、commit、push、開 MR
- 改 `.c`／`.h` 一律用 Edit／Write，不用 Bash（sed、腳本）改：`settings.json` 的 PreToolUse hook（`skills/coding-rules/hooks/require_coding_rules.py`）只在 Edit／Write 之前檢查 `coding-rules` 與 `tdd` 有沒有載入
- 設計依據的規則在 `rules/design-basis.md`，和這個檔案一樣在每次對話開始時自動載入

原因：使用者 2026-11-05 要求「以後 workflow 不放 skill，skill 都是個人使用」。原本放在 `ci/firmware-workflow` 的 `firmware` plugin（coding-rules、fw-review、design-basis、hooks）全部搬進 claude-config。使用者 2026-11-06 要求「讓 tdd skill 在每次 coding 前都執行」，hook 改成同時檢查 `tdd`。2026-11-16 使用者要求「寫程式時 tdd 與 fw-review 都由獨立的 subagent 執行」：寫程式的對話會認定自己的做法是對的，審查換一個沒看過對話的 subagent 比較容易看出問題；寫程式交給 subagent，主對話也不會被測試輸出和 diff 撐大。
