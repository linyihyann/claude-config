---
name: project-misra-pass-goal
description: "User's goal — project must pass Cppcheck MISRA task; tasks.json -I inc/ fix applied 2026-07-22, new baseline 12,952 (was 16,760)"
metadata: 
  node_type: memory
  type: project
  originSessionId: 6c26fa2a-7cad-433c-8a23-1dc417b229da
  modified: 2026-07-22T08:01:02.695Z
---

使用者的目標（2026-07-22）：「專案至少要通過 cppcheck 的 MISRA 測試」——`.vscode/tasks.json` 的 `Run Cppcheck (MISRA C)` task 用 `--error-exitcode=1`，任何發現都算失敗。目前全專案基準是 **16,760** 筆發現（見 `docs/vehicle_refactor_cppcheck_baseline.md`），離通過還很遠。

**Why**：這是跟 [[project-decouple-goal]] 平行的第二個成功標準，記錄在 `docs/refactor_plan.md`「總目標」章節。兩者會用同一套方法論追蹤（模組專屬架構審查文件 → 分 Phase 執行 → 每步用 cppcheck 掃描數字 + 上機基準比對驗證無回歸），不是分開處理。

**已套用的修正（2026-07-22）**：cppcheck 指令原本只傳 `-I .../include/`（NXP CMSIS 標頭），沒傳 `-I .../inc/`（專案自己的標頭檔），導致大量發現落在 `[misra-config]`（型別無法解析的假訊號）。已加上 `-I .../inc/` 並重新量測：全專案基準從 16,760 降到 **12,952**；`vehicle.c`（Phase 6 完成後）從 366 降到 **183**；`radar.c` 首次量測 **522**。詳見 `docs/vehicle_refactor_cppcheck_baseline.md`「Include Path 修正後的基準線重測」一節。**`vehicle.c` 原本 Phase 0-6 的舊表格是用修正前設定量的，跟新基準不可直接比較，往後任何模組的 Phase 追蹤一律以新基準（含 `inc/`）為準。**

**How to apply**：
- 修正已套用，往後任何模組的 cppcheck/MISRA 數字都是用新設定（含 `inc/`）量的，可以直接互相比較；只有要對照 `vehicle.c` Phase 0-6 那份舊表格時才需要提醒對方新舊基準不能直接比較。
- 不要在使用者沒有明確同意前，再去改 `.vscode/tasks.json` 的其他設定（`.vscode/` 有列在 `.gitignore`，是每個開發者的本機設定，改動前務必先問）。
- 「通過 MISRA」是長期目標，不是要求每個小改動都要零發現——目前的 Phase 追蹤方式是「touched 檔案的 finding 數量不能增加」，不是「一次就要 exit code 0」。
