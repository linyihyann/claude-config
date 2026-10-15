---
name: firmware-gnu89-no-for-decl
description: 韌體由 S32DS 的 arm-none-eabi-gcc 4.9.3 以預設 gnu89 編譯，for 迴圈裡不能宣告變數；主機端測試是 -std=c99 抓不到，改完韌體要用目標編譯器編過
metadata:
  node_type: memory
  type: project
  originSessionId: 10e90ef4-3447-478d-bbe0-cdfc3e274e69
  modified: 2026-10-14T02:21:06.064Z
---

`.cproject` 沒有指定 `-std`，arm-none-eabi-gcc 4.9.3 預設 gnu89：`for (uint32_t i = 0u; …)` 會報
「'for' loop initial declarations are only allowed in C99 or C11 mode」。區塊開頭宣告、`//` 註解、`bool`
（stdbool.h）、敘述之後的宣告都可以（GNU 擴充）。主機端測試的 Makefile 用 `-std=c99`，所以 `checks.py test`
永遠抓不到這一類錯誤。

**Why:** 2026-10-14 新增 `CAN_tx_flush()` 照 coding-rules 寫成 for 裡宣告，主機端測試、格式、MISRA 全過，
使用者在 S32DS 建置才報錯。coding-rules skill 要求「迴圈變數寫在 for 裡」，在這個專案的韌體裡做不到。

**How to apply:**
- 韌體（`S32DS_VS_94G002_1u03/src`、`inc`）的迴圈變數宣告在最靠近的區塊開頭；測試與假周邊（`tools/test`）照
  coding-rules 寫在 for 裡沒問題。
- 改完韌體先用目標編譯器檢查，不必開 S32DS：在 `S32DS_VS_94G002_1u03/Combine` 底下執行
  `C:/NXP/S32DS_ARM_v2018.R1/Cross_Tools/gcc-arm-none-eabi-4_9/bin/arm-none-eabi-gcc.exe "@src/<檔>.args" -fsyntax-only ../src/<檔>.c`
  （參數檔是 S32DS 建置時產生的，和 IDE 同一組）。完整建置用 `checks.py build --config Combine`。
- **S32DS GUI 開著時不要跑 `checks.py build`**：2026-10-14 兩個 Eclipse 同時碰同一個專案，無頭建置卡了
  24 分鐘沒有進展，還把 Combine 的 srec 清掉了。
