# 程式寫法的規則

程式寫法的規則放在 `coding-rules` skill（`~/.claude/skills/coding-rules/SKILL.md`，在 `D:\claude-config` 版控）：

- 寫程式或改程式之前（包括只改一行、在回覆裡提出程式碼修改），先載入這個 skill，照裡面的規則寫
- 新增或修改程式寫法的規則時，寫進這個 skill，不寫在這個檔案
- 改 `.c`／`.h` 一律用 Edit／Write，不用 Bash（sed、腳本）改：hook 只在 Edit／Write 之前檢查這個 skill 有沒有載入
