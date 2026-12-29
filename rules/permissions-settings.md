# 權限設定：做錯收不回來的事寫成規則

- 新增、拿掉或修改 `~/.claude/settings.json` 的權限規則、hook、自動模式設定之前，先讀 `D:\claude-config\references\permissions-settings.md`：判斷要不要寫規則、目前每支 hook 的用途與原因、本機與範本的更新順序都在那裡
- 被 hook 或權限規則擋下、看不懂原因時，也讀那份；不換一種寫法繞過

原因：內容只有改設定時用得到，而 `rules/` 會載入每個對話與每個 subagent，每一輪都重送（使用者 2026-12-29 同意移出）。
