---
name: feedback-code-over-docs
description: "When the BUS&Truck Interface protocol spec (or any external reference doc) conflicts with radar.c/the codebase, trust the code"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6c26fa2a-7cad-433c-8a23-1dc417b229da
  modified: 2026-07-22T08:18:20.042Z
---

使用者明確表示（2026-07-22）：`docs/BUS&Truck Interface v1.7_20201215.pptx`（77G BUS/Truck 雷達官方 CAN 協定規格書）可能有些地方是錯的，跟程式碼對不上時**以程式碼為準**。

**背景**：比對這份簡報 Slide 12（警示回報格式）跟 `radar.c` 的 `Radar_ID_init()` 時，發現規格書寫 RCW 對應 ID=6，程式碼卻是 ID==11 才給 RCW。使用者裁示不用把這類落差當成程式碼的 bug 去修。

**Why**：規格書是文件，可能沒跟著程式碼演進更新（版本歷程顯示這份文件從 2019 改到 2020，但程式碼可能之後還有調整）；實際跑在車上的行為以程式碼實作為準。

**How to apply**：
- 之後對照 `docs/BUS&Truck Interface v1.7_20201215.pptx`（或其他外部參考文件/規格書）發現跟 `radar.c` 等原始碼不一致時，**不要**自動記進 `docs/code_issues.md` 當 bug，也不要建議「改程式碼去符合文件」。
- 可以在分析文件中客觀記錄「規格書寫 X，程式碼實際是 Y」這個事實（供理解協定演進脈絡用），但結論要明確標註「以程式碼行為為準」，不要暗示程式碼是錯的。
- 這份簡報仍然是有用的背景資料（beacon 分組、beacon 訊息格式等多處已跟程式碼核對一致），只是遇到衝突時的仲裁順序是「code > doc」。
