# 程式寫法的規則

程式寫法的規則放在個人 skill `coding-rules`（`D:\claude-config\skills\coding-rules\SKILL.md`）：

- 寫程式或改程式之前（包括只改一行、在回覆裡提出程式碼修改），先載入 `coding-rules`，照裡面的規則寫
- 新增或修改程式寫法的規則時，寫進這個 skill，不寫在這個檔案
- 寫程式或改程式之前，也載入 `tdd`，照 TDD 的順序做（先寫會失敗的測試，再寫程式讓它通過）；測試做不到的修改，照 `coding-rules` 的「修 bug 先寫能重現的測試」在回覆裡寫出重現步驟和預期結果
- 改 `.c`／`.h` 一律用 Edit／Write，不用 Bash（sed、腳本）改：`settings.json` 的 PreToolUse hook（`skills/coding-rules/hooks/require_coding_rules.py`）只在 Edit／Write 之前檢查 `coding-rules` 與 `tdd` 有沒有載入
- 設計依據的規則在 `rules/design-basis.md`，和這個檔案一樣在每次對話開始時自動載入

原因：使用者 2026-11-05 要求「以後 workflow 不放 skill，skill 都是個人使用」。原本放在 `ci/firmware-workflow` 的 `firmware` plugin（coding-rules、fw-review、design-basis、hooks）全部搬進 claude-config。使用者 2026-11-06 要求「讓 tdd skill 在每次 coding 前都執行」，hook 改成同時檢查 `tdd`。
