---
name: firmware-workflow-repo
description: "`ci/firmware-workflow` (project 135) holds the workflow adoption plan and cross-project process docs; local clone at D:\\01. Project\\98. firmware-workflow; it is the top backlog source for weekly planning from 2026-09-11"
metadata: 
  node_type: memory
  type: project
  originSessionId: b2ce288d-5667-4cb3-9b39-5855d821f590
  modified: 2026-09-11T04:24:13.263Z
---

`ci/firmware-workflow`（GitLab project 135，internal）是 2026-09-11 開的**純文件 repo**：
`workflow-adoption-assessment.md`（現況對照＋23 題確認結果）、`workflow-adoption-plan.md`
（2026-09-14～10-08 的一個月導入計畫：HIL 測試台、發版鏈補完、審查規則；第二個月項目；不做的項目）。
本機 clone 在 `D:\01. Project\98. firmware-workflow`，分支 `main`。

**放哪裡的分工**（README 有寫）：流程與計畫放這裡；CI template／`.04` 產生器放 `ci/ci-common`；
D182 測試台接線與環境變數放 `louis/ci-runner`；`tools/hil/` 與診斷指令放各產品 repo。

**Why:** Louis 明確不要計畫放 ci-common（那是給接 CI 的人用的），也不要放產品 repo。
群組 `ci` 的**顯示名稱**改成 `firmware-workflow`，**路徑 `/ci/` 刻意沒改**——23 個檔案與
bootloader 抓取的 API 呼叫寫著 `ci/ci-common`，Louis 決定不做搬遷、也不寫搬遷清單。

**How to apply:**

- `main` 不能直推（No one），Developer 以上可合併，核准規則「任一人核准」1 人。改文件走 MR。
- 週報排下週順序改為：導入計畫 §三 → `ci-standardization.md` §十一 → `refactor_plan.md`
  （已寫進 weekly-report skill，claude-config `185cb79`）。
- CMC 的 `ci-standardization.md` §十一 指向計畫的改動在 MR !43（分支 `docs/workflow-plan-pointer`），
  **Louis 指示不要合併回 master**，留著由他決定。
- 另外三位團隊成員要開 MR 得先加成 Developer；截至 2026-09-11 只有 louis。
- D 槽根目錄的兩份中文檔名原稿（`韌體開發工作流導入評估.md`、`韌體開發工作流導入計畫.md`）
  已被 repo 取代，尚未刪除。

Related: [[gitlab-protected-branches]], [[this-machine-is-d182]], [[claude-config-repo-is-junctioned]].
