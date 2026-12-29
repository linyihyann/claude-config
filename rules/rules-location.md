# 共用的規則放在哪裡

- 所有專案共用的規則：在 `~/.claude/rules/` 新增一個 `.md` 檔，不寫進 `~/.claude/CLAUDE.md`。`~/.claude/rules` 是指向 `D:\claude-config\rules` 的 junction，用 git 在兩台電腦之間同步；`~/.claude/CLAUDE.md` 是單一檔案，不會同步
- 程式寫法的規則寫進個人 skill `coding-rules`（見 `coding-rules-skill.md`）；設計依據的規則寫進 `rules/design-basis.md`
- `rules/` 會載入每個對話與每個 subagent，每一輪都重送：只在某一步、某種操作才用得到的內容（指令、清單、某個角色的細節、長篇理由）放 `references/`，`rules/` 只留什麼時候要讀它；漏讀會出錯的，再用 hook 確認讀過（例如 `hooks/check_dispatch_rules.py`）
- skill 一律放在 `D:\claude-config\skills`，只給自己用；`ci/firmware-workflow` 只放流程與計畫文件，不放 skill 或 plugin（使用者 2026-11-05 要求）
