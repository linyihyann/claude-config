---
name: production-test-spec-vs-firmware
description: 這個專案（為昇科）的產測依據是《VS-94G008 半成品檢測說明 Ver2.0》，V1.0（C001-022NA1-S0）是為升電裝專案的；產測工具是傳統 CAN 500K，整個流程都接雷達 CAN；H-CAN 就是雷達 CAN，喚醒回覆 b8 改從 CAN0 送；8C/8E 等 PCB 版本
metadata:
  node_type: memory
  type: project
  originSessionId: 10e90ef4-3447-478d-bbe0-cdfc3e274e69
  modified: 2026-10-15T01:38:53.364Z
---

**依據是《VS-94G008 半成品檢測說明 Ver2.0》**（`D:\03. Documents\02. Controller Release\`，第 6 節）。使用者
2026-10-15 說明：這個專案是為昇科的，打包、產測都用 V2.0；《C001-022NA1-S0 V1.0》是**為升電裝專案**用的（24V、
7 顆燈、兩組雷達電源、T CAN，不是這塊板子）。打包 skill 的附檔改成沒有預設，每個專案在 `release.json` 寫自己的
檢測說明，沒寫就停下（同日使用者選定），測試報告 docx 不再附。
之前記的「0x8E 照說明送不會回」是拿 V1.0 對這塊板子的結果；V2.0 的 0x8E 是 I/O output，和韌體一致。
韌體產測指令本來就照 V2.0 寫（燈 25/100%、`89 08` 燈號確認、8C 回 W X Y Z），只有 `FW_SERIAL_NUM`
（8C 的 Z）原本 04、V2.0 要 05，2026-10-15 照文件改成 05（0xDB 的回覆也跟著變）。

**整個流程都接雷達 CAN（J3 pin 3/4）**，V2.0 寫 H-CAN、OBD-CAN 的地方都不換線（使用者 2026-10-15 決定）。
**H-CAN 就是雷達 CAN**（使用者 2026-10-15 確認；V2.0 第 3 節「HMI-CAN：與雷達溝通介面」）。V2.0 腳位表把
HMI_CAN 寫在 J3 pin 7/8 是照貼反的原理圖網路名，原本韌體照腳位把喚醒的 `00 11 … 77` 從 CAN1 送；b8 改成
`Prodct_rst_test_reply()` 從 CAN0 送，借 `wakeup_flag` 送成傳統 CAN（主機測試 `prod_wake_reply`）。
舊程式在 CAN1 只送得出 19 筆：第 20 筆寫進郵箱後 `OBD_scan_init()` 立刻重設 CAN1。8D 只在 CAN0 回，沒改。

上機才知道、可能 FAIL（照文件判，沒改程式）：VBAT AD V2.0 要 12V 時 `02 5B~6B`，b6 讀過 `03 8D`（當時電壓沒記）。
**8C／8E 等 PCB 版本確認再改**（使用者 2026-10-15：絲印看不到，8C 先維持現狀）：X bit 7 讀 PTB0（產測開內部
上拉），b7 沒接訊號線讀到 `8C 04 C0 80 00 04 01 00`，V2.0 兩組 X 都要 bit 7/6 = 0；BV1.1 原理圖
（`docs/vs-94g008_bv1.1-20200204.pdf`）PTB0、PTB1 沒接，J3 pin 24 的 IO_OUTPUT 由 PTB3 控制，但 8E 拉的是
PTB1（PTB3 的巨集被註解掉，程式從第一次 commit 就這樣）。送 8E ON 量 J3 pin 24 可以判斷板子是不是 BV1.1。

**產測工具是傳統 CAN 500K**。傳統節點不會 ACK FD 訊框，一般模式送給雷達的 FD 訊框會佔住郵箱、擋掉後面每一筆。
`tools/pcan/prod_test.py` 預設用 FD 開，PCAN 會 ACK 那些 FD 訊框，**驗不出產測工具的情形，要加 `--classic`**。
從雷達 CAN 進入時先 `HMICAN_cfg()` 重設 CAN0（`Prodct_mode_from_radar_bus()`，722df87）。V2.0 的接線有
「SPEED 輸入 1KHz」，開機 6 秒內就從車速入口進產測（vehicle.c，本來就會重設 CAN0），這才是產線的入口。
沒接 1 kHz、傳統 CAN 從一般模式送 `88 01 04`：2026-10-14 b7 測 14 輪成功 8、失敗 6（失敗時 1.5 秒內沒被 ACK，
轉接器停在 REC=136），原因沒查清楚；FD 開就一定正常。進了工程模式之後，傳統 CAN 和 FD 結果一樣。
`prod_test.py` 跑到休眠為止；`--auto` 不送休眠。要測從一般模式進入，先送 `88 00 04`。

其他：
- **EJS 不用 UART 通訊**：LPUART0 只給 BT_MODEL 與 AAJ／MYS／KUWAIT／CARMAX，LPUART1 只給 GPS。產測只把
  PTB0/PTB1 借來當 GPIO（8C 讀 PTB0、8E 拉 PTB1 → J3 pin 24）。
- 離開指令 `88 00 04` 的回覆已修（9f7e4e3，`CAN_tx_flush()`）；V2.0 沒有用這個指令。
- b6 上機（2026-10-14）：讀序號回 `FF FF …`（還沒寫過序號）。
- 其他車種的既有問題（沒修）：`uart_deinit()` 會清掉 RIE，AAJ 等車種離開產測後 UART 接收中斷就沒了，要重新上電。

相關：[[ejs-production-mode-hardfault]]、[[can-net-names-swapped-on-schematic]]。
