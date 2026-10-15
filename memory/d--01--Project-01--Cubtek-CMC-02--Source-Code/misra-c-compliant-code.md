---
name: misra-c-compliant-code
description: "All C code written for this project must be MISRA C compliant from the first draft, not cleaned up afterwards"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: c2d99431-cb91-452d-bd18-455c4ffc5415
  modified: 2026-10-08T08:36:29.123Z
---

使用者於 2026-08-20 要求：**以後在這個專案產生的所有程式碼都要符合 MISRA C 規範**。
不是事後補救，是第一版就寫成合規的樣子。

**Why:** 這是車用韌體（S32K144 盲點警示控制器），MISRA C 是這個領域的基本要求；
而且 `tools/ci/checks.py lint --misra` 是 pre-push 與 CI 的閘門，
`tools/ci/cppcheck_baseline.json` 是**成長棘輪**（只要某個 `(檔案, 規則)` 格子變多就失敗）。
所以不合規的程式碼不只是風格問題——它會擋住 push，或逼別人去放寬基準。

**How to apply:**
- 寫的當下就套用，最常撞到的幾條（CLAUDE.md 已有實例）：
  - **10.4** 運算兩側的 essential type 要一致 → 需要時加明確轉型（例：`veh_src` 是 `uint8_t`
    而 `VEHICLE_SOURCE` 是 enum，要 `(uint8_t)`）。
  - **14.4 / 15.6** `if`/`while` 的控制運算式要是 boolean → 寫 `!= 0u`；所有分支一律加大括號。
  - **12.2** 位移量不得超過型別寬度 → 常數加 `u` 尾綴，而且**遮罩要在位移之前**
    （`150u` 對 MISRA 是 8 位元型別，直接 `>> 8` 會撞 12.2）。
  - 整數常數一律加 `u` 尾綴、用 `<stdint.h>` 的固定寬度型別。
- **已經為了 MISRA 而存在的轉型／大括號不要拿掉**——常有人為了跟隔壁幾行對齊而刪掉，
  那會把棘輪推高。
- 交件前跑 `python tools/ci/checks.py lint --misra`（~137s）確認沒有把任何格子推高；
  基準要放寬時**單獨 commit**，讓「閘門被調鬆」在歷史裡看得見。
- **lint 說「N fewer than the baseline, lock it in」時不要照做、也不要建議使用者照做**：
  少掉的格子多半是 `RADAR_RETRY_EN 0`／`LAMP_PROBE_EN 0` 把程式關掉造成的，鎖進去後開關改回 1
  就會被棘輪擋（f9d2bab／06a3d5d／3cc3c89 的 commit 訊息都寫了）。2026-10-08 我沒查歷史就建議
  調低、使用者也同意了，跑完才發現 18 筆裡 17 筆是舊的，最後還原。要調先等兩個開關定案再重量。
- **5.6–5.9 不列入棘輪**（`UNSTABLE_RULES`，`-j` 之下結果不穩定），但那是閘門的限制，
  不是可以無視的理由。
- 格式另有閘門（`checks.py format`，只看改動行），跟 MISRA 是兩回事，兩個都要過。

相關：[[check-docs-after-changes]]
