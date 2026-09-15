---
name: commit-message-style
description: git commit 採 Conventional Commits 格式，內容簡短扼要、條列重點
metadata: 
  node_type: memory
  type: feedback
  originSessionId: eab5549a-7fd4-413f-9af5-3a84fd10c52f
  modified: 2026-09-08T04:03:18.928Z
---

git commit 訊息採 Conventional Commits 結構化格式，內容維持簡短扼要、條列重點。

格式：
```
<type>(<scope>): <簡短描述>

- 重點一
- 重點二
```

常用 type：`feat` 新功能、`fix` 修 bug、`docs` 文件、`refactor` 重構、`test` 測試、`chore` 雜項/建置、`perf` 效能、`style` 格式、`ci` CI 設定、`build` 建置系統。

**Why:** 使用者 2026-09-08 要求 commit 要簡短扼要、重點式撰寫，同日再要求導入 Conventional Commits，讓 git log 可掃讀且可被工具解析（自動 changelog、版本號）。

**How to apply:**
- 標題：`type(scope): 描述`，全小寫、不加句點、祈使語氣，盡量 ≤ 50 字元
- scope：模組或元件名（如 `bsw`、`bootloader`、`tools`），沒有明確範圍可省略
- 內文：空一行後條列（`-`），每點一句、只列實際改動；改動單純時可只留標題
- Breaking change：type 後加 `!`（如 `feat(api)!:`），或內文加 `BREAKING CHANGE: <說明>`
- 不寫動機鋪陳、背景敘述或重複標題的內容
