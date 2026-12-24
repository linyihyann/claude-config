# 開 MR 前的前置檢查

這個 repo 沒有 CI，開 MR 前的測試只靠這份清單。指令在 repo 根目錄（worktree 的根目錄）執行，`open_mr.py check` 依改到的路徑要求對應的項目；只改 `.md` 時都不用跑。每項在 MR 描述的 Evidence 寫指令原文與摘要行（`Ran N tests`、`OK`）。

| 檢查 | 指令 | 什麼時候跑 |
|---|---|---|
| hook | `python -m unittest discover -s hooks -p "test_*.py"` | 改路徑 `hooks/` |
| 工具腳本 | `python -m unittest discover -s tools -p "test_*.py"` | 改路徑 `tools/`、`hooks/check_mutation_schedules.py`、`install.ps1` |
| ci-fix | `python -m unittest discover -s skills/ci-fix -p "test_*.py"` | 改路徑 `skills/ci-fix/` |
| coding-rules 的 hook | `python -m unittest discover -s skills/coding-rules/hooks -p "test_*.py"` | 改路徑 `skills/coding-rules/hooks/`、`skills/coding-rules/tools/check_mutant_find.py` |
| coding-rules 的工具 | `python -m unittest discover -s skills/coding-rules/tools -p "test_*.py"` | 改路徑 `skills/coding-rules/tools/`、`skills/coding-rules/hooks/check_after_edit.py` |
| git 防護 | `python -m unittest discover -s skills/git-guardrails-claude-code/scripts -p "test_*.py"` | 改路徑 `skills/git-guardrails-claude-code/scripts/` |
| open-mr | `python -m unittest discover -s skills/open-mr -p "test_*.py"` | 改路徑 `skills/open-mr/` |

- `skills/coding-rules/tools` 一次要 20 分鐘以上（2026-12-24，機器上另有其他工作，各一次樣本），放背景執行
- 路徑條件包含跨資料夾的依賴（例如 `tools/open_mutation_issues.py` 匯入 `hooks/check_mutation_schedules.py`）。新增跨資料夾的匯入時，把被匯入的檔案加到匯入端那一項
- 新增有 `test_*.py` 的資料夾時加一項；`skills/open-mr/test_open_mr.py` 的 `RepoChecklistTest` 會找出漏掉的
