# 共用的規則放在哪裡

- 所有專案共用的規則：在 `~/.claude/rules/` 新增一個 `.md` 檔，不寫進 `~/.claude/CLAUDE.md`。`~/.claude/rules` 是指向 `D:\claude-config\rules` 的 junction，用 git 在兩台電腦之間同步；`~/.claude/CLAUDE.md` 是單一檔案，不會同步
- 程式寫法的規則寫進個人 skill `coding-rules`（見 `coding-rules-skill.md`）；設計依據的規則寫進 `rules/design-basis.md`
- skill 一律放在 `D:\claude-config\skills`，只給自己用；`ci/firmware-workflow` 只放流程與計畫文件，不放 skill 或 plugin（使用者 2026-11-05 要求）
