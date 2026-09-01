---
name: feedback-log-refactor-items
description: "User wants anything identified as \"refactoring\" during discussion logged into docs/refactor_plan.md as a future work backlog item"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6c26fa2a-7cad-433c-8a23-1dc417b229da
  modified: 2026-07-23T08:16:19.753Z
---

當對話中討論到的問題被認定為「屬於程式重構」範疇時（不是單純的觀察/發現,而是雙方覺得之後應該要真的動手改），要主動記錄到 `docs/refactor_plan.md`，變成之後的重構待辦清單內容，而不是只回在對話裡就結束。

**Why**：使用者明確要求「以後我們討論如果覺得是屬於程式重構的，都記錄起來，變成我們之後的重構計畫內容」——這是要建立一份可持續累積、之後真的會拿來排時間動手做的計畫清單，跟純粹分析發現的問題觀察（`docs/architecture_issues.md`/`docs/code_issues.md`，見 [[reference-issue-tracking-docs]]）要分開存放。

**How to apply**：
- 判斷標準：需要改動既有設計/介面/呼叫模式才能解決的項目才算「重構」，單純的 bug 修正或死碼刪除不算，應該還是進 `docs/code_issues.md`。
- 記錄格式：比照 `docs/refactor_plan.md` 現有第 1 項（Flash 寫入防抖動）的樣式——總覽表格加一列（項目/狀態/優先度/詳細分析連結）+ 下方小節（狀態/優先度/動機/範圍/建議做法）。
- 如果這個重構項目同時也有對應的問題分析（例如先在 `architecture_issues.md`/`code_issues.md` 記錄了問題本身），`refactor_plan.md` 那則要連結回去，不要整段複製。
- 不要自己動手開始重構，除非使用者明確要求——這份文件只是「排進待辦」，不是「現在就做」。
- **例外（2026-07-23 修正）**：曾經對 `main_architecture_issues_notion.md` 的 5 項發現套用嚴格判斷標準，只想加入不需要「先確認」的項目，使用者用簡短的「加入」回應要求全部（含標記「需確認」的高風險項目）都排進 `refactor_plan.md`——之後遇到使用者明確說「加入」，即使該項目本身標了「需先確認範圍」或風險較高，也應該直接排入待辦（可以在該項目的動機/未決事項裡保留「第一步是確認」的敘述），不要因為自己判斷「這個還沒準備好排入待辦」就自作主張排除,除非該問題本身根本沒有提出任何具體行動（例如結論就是「不需要做任何事」，這種没有動作可排的項目仍然不用加)。
