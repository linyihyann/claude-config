# 程式寫法的規則

程式寫法的規則放在 `firmware` plugin 的 `firmware:coding-rules` skill（團隊共用的 `ci/firmware-workflow` repo，`plugins/firmware/skills/coding-rules/SKILL.md`；本機用 `/plugin` 安裝，marketplace 名稱 `firmware-workflow`）：

- 寫程式或改程式之前（包括只改一行、在回覆裡提出程式碼修改），先載入 `firmware:coding-rules`，照裡面的規則寫
- 新增或修改程式寫法的規則時，寫進這個 skill，不寫在這個檔案。skill 在團隊共用的 repo，改法和其他程式一樣：開分支、MR、核准後合併
- 改 `.c`／`.h` 一律用 Edit／Write，不用 Bash（sed、腳本）改：plugin 的 hook 只在 Edit／Write 之前檢查這個 skill 有沒有載入
- 設計依據的規則（`rules/design-basis.md`）也在這個 plugin，每次對話開始時由 plugin 的 SessionStart hook 放進對話
