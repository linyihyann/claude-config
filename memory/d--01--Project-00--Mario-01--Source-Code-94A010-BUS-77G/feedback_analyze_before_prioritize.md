---
name: feedback-analyze-before-prioritize
description: User wants every .c file analyzed first before deciding refactor priority order across modules; also finish one sub-project's analysis pass before starting the next sub-project
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6c26fa2a-7cad-433c-8a23-1dc417b229da
  modified: 2026-07-31T00:52:53.602Z
---

使用者明確表示（2026-07-22）：「我們分析完每個.c檔後再來討論」——先把 `S32DS_VS_94G002_1u03/src` 底下每個 `.c` 檔都分析過一輪，之後才回頭討論全專案解耦/模組化的重構優先順序（見 [[project-decouple-goal]]）。

**Why**：在還沒逐檔深入了解之前就排優先順序（例如單靠行數/耦合密度等量化指標），排出來的順序可能不準——`radar.c`/`vehicle.c` 目前有的深度分析都是逐函式問答挖出來的，量化指標只能當粗略參考，不能取代實際讀過程式碼的判斷。

**How to apply**：
- 在還沒把所有 `.c` 檔都分析過一輪之前，不要主動再提「要不要排優先順序」「要不要決定下一個模組」這類問題，除非使用者自己問。
- 每份文件（`docs/<module>_architecture_notion.md`、`docs/<module>_flowchart_notion.md`、`docs/code_issues.md`/`docs/architecture_issues.md` 補充項目等）累積到什麼程度，就是分析進度的實質證明，不需要另外維護一份「分析進度追蹤表」——除非使用者要求。
- 使用者主動要看哪個檔案，就分析哪個檔案，不需要照上次給的量化排序建議（`obd_vehicle.c`→`radar.c`→`alert.c`/`customer_out.c`）去引導方向；那份排序僅供之後真正要排優先順序時參考，不是分析順序的指示。

**2026-07-24 補充**：同樣的「先分析完再往下一個」原則也適用在專案層級，不只是模組層級。專案裡實際上有兩個獨立的 S32DS 專案——App（`S32DS_VS_94G002_1u03`）與 Bootloader（`S32DS_VS_94G002_bootloader`，2026-07-24 才加進工作目錄）。使用者明確表示：要把 App 專案剩餘的 `.c` 檔逐檔分析完，才排 Bootloader 專案（原本排程一度把 Bootloader 插在 App 分析中間，被使用者要求改到最後）。實際排週計畫時使用者採用的順序是：Production → Customer Out → Peripheral（剩餘小檔案一次掃完）→ Bootloader → Project Analysis Summary——也就是 Bootloader 排在「App 逐檔分析」全部結束之後，但可以排在「專案總結」之前；不要預設總結一定要在 Bootloader 前面。

**2026-07-30 更新：App 逐檔分析的閘門已經跨過**。App 專案（`S32DS_VS_94G002_1u03/src`）全部 22 個 `.c` 檔案已經逐一完成深度分析（四件套文件齊備，見 [[reference-issue-tracking-docs]]），使用者當天要求「用我們分析過的結果重新給一份程式架構分析」，已據此更新 `docs/architecture_notion.md`，新增 SHT-10「全案共通架構問題總覽」章節，彙整跨 22 個模組反覆出現的結構性模式（樣板複製、全域狀態擁有權不清、重複實作、flash 讀寫樣板、`#if` 缺乏防呆、隱性跨檔案契約、唯讀端反向寫入）。這代表本檔案開頭「先分析完再排優先順序」的前提**在 App 專案範圍已經滿足**——之後若使用者問起「要不要排優先順序」「要不要決定下一個要重構的模組」，不用再迴避，可以正常討論；但 Bootloader 專案（`S32DS_VS_94G002_bootloader`）目前狀態未知，若使用者話題涉及跨兩個專案的優先順序，先確認 Bootloader 的分析進度再回答。

**2026-07-31 更新：Bootloader 分析也已完成，全案分析階段結束**。使用者明確表示「APP 與 Bootloader 程式內容、程式架構、重構內容都已經分析完成」。`docs/` 底下已有 `bootloader_notion.md`/`bootloader_flowchart_notion.md`/`bootloader_issues_notion.md`/`bootloader_architecture_issues_notion.md`（Bootloader 專屬四件套）、`app_bootloader_notion.md` 系列（App↔Bootloader 交界面分析）、以及 `bootloader_ab_update_proposal_notion.md`+`bootloader_ab_update_proposal_flowchart_notion.md`（已定案但尚未實作的 A/B bank 更新機制設計提案，直接解決 `bootloader_architecture_issues_notion.md` 問題 1/2 與 `app_bootloader_issues_notion.md` 問題 5）。`docs/refactor_plan.md` 目前總計 **108 項**（2026-07-30 全專案問題稽核後的數字），全部狀態為「待處理」。**跨 App/Bootloader 兩專案的優先順序討論、要不要開始動手排 Phase，現在都可以正常進行，不用再迴避或先確認分析進度。**
