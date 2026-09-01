---
name: can-net-names-swapped-on-schematic
description: VS-94G008 原理圖把 OBD_CAN / H_CAN 兩個網路名貼反在腳位上；韌體是對的，別照原理圖去「修正」韌體
metadata: 
  node_type: memory
  type: project
  originSessionId: a624a7a4-2a85-4a52-8fc7-36046a97f786
  modified: 2026-08-17T08:31:19.487Z
---

`S32DS_VS_94G002_1u03/docs/vs-94g008_bv1.1-20200204.pdf`（VS-94G008 V1.1）把
`OBD_CAN` 與 `H_CAN` 這兩個網路名，在 MCU 腳位上**貼反了**。韌體是對的。

實際對應（2026-08-17 以 PCAN-View 實測確認）：

| 原理圖網路名 | MCU 腳位 | CAN 實例 | 收發器 | J3 腳位 | 實際用途 |
|---|---|---|---|---|---|
| `OBD_CAN` | PTE4/PTE5（pin 6/5），STB=PTE10 | **CAN0** | U3 | **pin 3/4** | **雷達**（CAN-FD 500k/2M） |
| `H_CAN` | PTA12/PTA13（pin 56/55），STB=PTA11 | **CAN1** | U11 | **pin 7/8** | **車輛 OBD 監聽**（傳統 CAN 500k） |

實測證據：在 J3 pin 3/4 上量到 `160h`/`18Ah`/`2BBh`/`375h`/`555h`，週期 10/20/10/20/200 ms、
DLC 32/32/8/8/8、帶 FD+BRS —— 全部吻合 `radar.c` 的 `CNR_msg2radar()` 送給雷達的那一組
（ID 定義在 `inc/radar.h`）。

**Why:** 韌體必須把雷達放在 CAN0——S32K144 只有 CAN0 支援 CAN-FD
（`FEATURE_CAN0_HAS_FD=1`，CAN1/CAN2 為 0），而雷達鏈路跑的是 FD。所以韌體沒有選擇餘地。
另一份同板同客戶的程式碼 `94G008_CMC_77G_0` 的 `can.c`/`rcc_gpio.c` 與本專案**逐字元相同**，
表示這是這條產品線的既定寫法，不是某次移植手滑。

**How to apply:** 看到 `OBDCAN_cfg()` 操作 CAN1、`HMICAN_cfg()` 操作 CAN0，不要當成 bug 去
「修正」——那會把雷達鏈路搬到不支援 FD 的 CAN1 上。同理 `rcc_gpio.c` 裡
「OBD CAN Standby」註解配 `PTE10`、下一行卻呼叫驅動 `PTA11` 的 `OBD_CAN_MODE()`，那是
註解跟著原理圖、巨集跟著實際接線，不是寫錯。產線/線束文件要明寫**雷達接 J3 pin 3/4**；
雷達電源 `BSW_POWER_OUT±` 在 pin 5/6，與 `H_CAN`(7/8) 相鄰，照原理圖分組很容易接錯，
接錯的症狀是雷達有電但開機約 26 秒後跳 Error 減光恆亮。另外 `H_CAN`(J3 pin 7/8) 那對
韌體**完全不發送**（純監聽），量不到訊號屬正常。

逐項核對結果見 [[vs94g008-pin-audit-artifact]]。
