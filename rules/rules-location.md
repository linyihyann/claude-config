# 共用的規則放在哪裡

- 所有專案共用的規則：在 `~/.claude/rules/` 新增一個 `.md` 檔，不寫進 `~/.claude/CLAUDE.md`。`~/.claude/rules` 是指向 `D:\claude-config\rules` 的 junction，用 git 在兩台電腦之間同步；`~/.claude/CLAUDE.md` 是單一檔案，不會同步
- 程式寫法的規則：寫進 `coding-rules` skill
