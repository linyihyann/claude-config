---
name: project-execution-roadmap
description: "Execution roadmap for the refactor_plan.md backlog (120 items as of 2026-07-31) + Bootloader A/B update proposal — tracks, weekly pacing, and where the schedule doc lives"
metadata: 
  node_type: memory
  type: project
  originSessionId: ffc99ca3-9b9d-4595-8706-b934f913ed42
  modified: 2026-08-03T05:48:28.948Z
---

2026-07-31：使用者確認要從「分析」轉成「動手執行」，要求一份確保能做完的執行計畫。產出見 `docs/execution_roadmap.md`（時程表本體）與 `C:\Users\02172\.claude\plans\structured-popping-yao.md`（原始 Plan Mode 產出，內容與初次定案時的正式文件一致，之後的更新只反映在 `docs/execution_roadmap.md`，不會回頭改這份 Plan 檔案）。

**排程假設**：每週約 5 天、每天 6 小時（≈30 小時/週，含 bench 驗證）；App 側待辦（[[reference-issue-tracking-docs]]）與 Bootloader A/B 更新提案（`docs/bootloader_ab_update_proposal_notion.md`）兩條並行推進；bench 驗證採「累積多個 Phase 一起驗證」，因為目前只有 94A010 一台實體 bench；時程每兩週重新校準，不是鎖死的合約。

**Track 結構（2026-07-31 當天稍晚已因新發現的 12 項待辦更新過一次，見下方補充）**：Track 0（Bootloader 補 git，已於 2026-07-31 完成，commit `a4ab625`）→ Track A（Week 1，已知真實缺陷＋編譯期地雷觸礁清除）→ Track A2（Week 2，新增，見下方）→ Track B（Week 2-3，main.c #22／s32k14x_interrupt.c #26／production.c #35／alert.c #98 這四項「collision-warning 延遲無架構保證」風險要一起確認，不分開排）→ Track C（Week 3 起，逐模組 Phase 執行，沿用各模組既有「建議導入順序」，週次分配見 `docs/execution_roadmap.md` 表格）→ Track D（與 Track A-C 並行，Bootloader A/B 提案拆成 Phase A-D，提案文件本身沒有分階段，是這次規劃時新拆的；插入 Track A2 沒有連動調整 Track D 的週次，因為它明講是跟 App 側並行的獨立資源線）。

**Why**：`docs/vehicle_refactor_cppcheck_baseline.md` 這個唯一驗證過的 precedent 顯示「寫程式＋cppcheck」很快（六個 Phase 1.5 小時做完），但「上機 bench 實測」至今從未真正跑完（checklist 仍是空的）——這代表排程的真正瓶頸是 bench 驗證而非寫程式，時程表因此以 bench session 為批次單位設計，不是以程式碼變動量設計。

**2026-07-31 補充：時程排定後同一天陸續評估了 9 份外部技術文件，`refactor_plan.md` 從 108 項增至 120 項（見 [[project-decouple-goal]] 六度補充），連帶重新整理了 `docs/execution_roadmap.md`**。新增的 `#109`-`#120` 依「先處理已知會壞的」原則（跟 Track A 同一套判斷標準）拆成兩種去處，不是整批塞進 Track C 尾端：(1) 修法明確、風險低、屬於「已知會壞」等級的 9 項（`#111`-`#119`，含全案最嚴重的 `#116` CAN fifo RMW 競爭與 `#115` volatile 缺失）另開 **Track A2（Week 2）**緊接 Track A，Track B/C 因此各順延 1 週（B: 1-2→2-3；C 起點：2→3，整張表逐列 +1）；(2) 需要先確認範圍或依賴前置決策的 3 項（`#109` DMA、`#110` macro→inline、`#120` CAN_TX_MSG 阻塞）折入 Track C 既有對應模組週次（adc.c/rcc_gpio.c+system.c/can.c），不佔用額外週次。總時程估算連動更新：樂觀 12→13 週，實際建議 15-16→16-17 週。`#115` 額外要求 Combine 組態（`.most` 優化）上機回歸，不能只驗證 Debug，已寫進 Track A2 段落與「驗證方式」一節。

**How to apply**：往後每次工作階段開始前，先看 `docs/execution_roadmap.md` 對照目前該做哪個 Track/Week 的哪個模組；實際進度以 `docs/refactor_plan.md` 各項目狀態欄位為準，不要在 `execution_roadmap.md` 裡逐項打勾；每兩週（或使用者主動提起排程落後/超前時）重新檢視時程表是否要調整，不要死守原排程硬趕進度；若 Track B 的確認結果是「需要修」，Week 12-13 的排程份量要重新估；之後若 `refactor_plan.md` 又因新一批外部文件評估新增項目，比照這次的判斷標準（修法明確風險低→比照 Track A/A2 提前批次處理；需要先確認範圍→折入 Track C 對應模組週次），不用每次重新設計分類邏輯。

**2026-07-31 再補充（同日第三次更新）：驗證方式有兩個重要細節，往後排其他 Phase 的驗證時要記得套用**：
1. **併發/時序類修正（如 `#116`/`#117`/`#119` 這種 ISR↔主迴圈競爭、跳轉安全）不能只靠功能性 bench checklist 驗證**——競爭視窗極短，正常操作走一次流程很難撞上，checklist 只證明「沒有破壞正常行為」，證明不了「競爭真的被消除」。這類修正要兩層都做：(a) code review 逐條確認保護範圍有沒有涵蓋所有寫入路徑；(b) 長時間（建議 30-60 分鐘起）高負載 soak test 提高撞上競爭視窗的機率，不是走一次流程就算過。已寫進 `docs/execution_roadmap.md` 的 Track A2 段落，往後任何併發類修正的驗證都要套用這個標準，不要只寫「上機驗證」帶過。
2. **使用者要求把 Track A（Week 1）細分到 Day 1-5**，已完成，拆法是：Day 1 做 4 個編譯期地雷（compile-sweep，不用上機）；Day 2/3 分兩批寫 7 個真實缺陷的程式碼修正（Day 2 邏輯較單純的 3 項、Day 3 邊界值/需要仔細 review 的 4 項，含 #81 GPS_module.c）；Day 4 上機 bench 一次驗證完 Day 2/3 全部；Day 5 當緩衝日（處理 bench 發現的問題、cppcheck 重新量測、狀態更新），不預先排滿。**這個「先分批寫程式、最後一天集中上機、留一天緩衝」的拆法本身是可重複的樣板**，之後若使用者要求把其他 Track/Week 也細分到天，可以直接套用同一個結構（寫程式的天數在前、bench 驗證日在倒數第二天、緩衝日在最後一天），不用每次重新設計。

**2026-07-31 確認的實際開工日**：使用者說「我們從下週一開始」——Week 1／Track A 的 Day 1 錨定為 **2026-08-03（週一）**，已寫進 `docs/execution_roadmap.md`「背景與排程假設」節。**在這之前不要主動開始動手改 #88/#89/#91/#85 等 Track A 的程式碼**，即使使用者先前討論過細節，只是排定時程/確認驗證方式不等於授權開工——要等使用者明確說開始，或已經到了 2026-08-03 之後使用者示意開工。

**2026-08-03 開工前複查（重要，會影響 Week 1-2 執行）**：使用者要求「檢查分析過的問題是否還有新增修改，或有更好的建議」。這輪複查用了一個**新的、成效很好的切入點**：**cppcheck 的非 MISRA error/warning 檢查**（`legacyUninitvar`／`arrayIndexOutOfBoundsCond`／`knownConditionTrueFalse`／`multiCondition`／`duplicateBranch`／`unreachableCode` 等），全案只有約 40 筆、從未被 triage 過，卻是真 bug 的高密度來源——這輪 6 個新待辦幾乎全部從這 40 筆挖出來。相對地 12,952 筆 MISRA 風格規則的訊噪比極低。**這個「先看非 MISRA 檢查」的做法應該當成往後複查的預設起手式**，已寫成 `docs/execution_roadmap.md` 的「cppcheck 兩軌制」專節（A 軌 ~40 筆非 MISRA，triage 完設成 CI 阻斷式；B 軌 ~12,900 筆 MISRA，維持非阻斷長期收斂）。

複查結果：`refactor_plan.md` 從 120 增至 **126** 項（新增 `#121`-`#126`），並修正了**三個既有項目範圍不足**的問題。其中最關鍵的一項是——**`#115`（加 `volatile`）的修法根本不足以解決問題**：`sys.flag` 全部是 `bool : 1` 位元欄位，ISR 寫的位元與主迴圈寫的位元必定共用同一個儲存單元，位元欄位寫入必然是讀-改-寫，`volatile` 不會讓它變成不可分割操作。因此 `#115`／`#116` 已改寫成「必須一起做」的兩層修法，Week 2 的工作量估計要往上調。其餘修正：`#115` 結構清單從 2 個擴到 6 個＋1 個旗標、`#116` 從 `can.c` 專屬擴成跨模組批次、`#74` 從兩處忙等改為四處、Day 1 從 4 項編譯期地雷改為 5 項（新增 `#121`）。

**2026-08-03 同日再補：多變體編譯掃描已經實作並驗證，`tools/ci/variant_build_sweep.ps1`**。`switch_type.h` 有 63 個變體巨集（A 區塊 59 個搭 94A010/94G008/94G005、B 區塊 12 個搭 94A020），但一次只編譯一個，其餘從未驗證過。腳本會動態解析變體清單（不寫死）、自動切換巨集、`make clean` + `make -j8 -k all`、還原 `switch_type.h`（try/finally 保證），產出 summary.md／results.csv／逐變體建置記錄。用 `-Only <變體名>` 可單獨重測。**4 個變體試跑的結果證明這件事非做不可**：`JESSLIN`／`MOIS_TEST` 與文件記載完全吻合，但 `CUBTEK_MIH_DEMO` 出現**兩個意外**——(a) `#88` 記載的 `RADAR_77G_CNR_MIH` 未定義**已經被修了**（存在於 `main.h` 工作區改動、HEAD 沒有、尚未提交），(b) 該變體**仍然編譯失敗**，原因是先前完全沒被記錄的 `timer.c` 呼叫只在 `FS32K_94G008` 定義的 `LAMP_EN_L()` 巨集（記為 `#127`）。**意義：人工讀程式碼無法保證找齊同一個變體的所有編譯阻礙，照文件修完 `#88` 打勾會誤以為該變體可用。** 因此 Day 1 的正確做法是「先跑完整掃描拿到真實清單，再依清單修」，已寫進 roadmap。

**教訓（往後套用）**：`volatile` 只解決「編譯器快取」，不解決「讀-改-寫競爭」——這兩件事在這個專案的文件裡曾經被混為一談。往後看到任何 ISR↔主迴圈共用資料的問題，都要分開判斷這兩層，特別是**位元欄位（`bool : 1`）本質上就是 RMW**，只要 ISR 與主迴圈各寫其中一個位元就有競爭，不需要寫同一個欄位。
