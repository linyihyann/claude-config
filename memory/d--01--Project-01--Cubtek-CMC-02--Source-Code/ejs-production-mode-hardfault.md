---
name: ejs-production-mode-hardfault
description: EJS 變體一進工程模式（產測 88 01 04）就 HardFault、0.512 s 後看門狗重開，原因是 uart_deinit(LPUART0) 碰了沒開時脈的 LPUART0；2026-10-13 上機量到現象
metadata:
  node_type: memory
  type: project
  originSessionId: ba94671f-357d-484f-b32c-d4613c2039e4
  modified: 2026-10-14T01:26:14.553Z
---

2026-10-13 在 b4 板上照《半成品檢測說明 C001-022NA1-S0 V1.0》測產測：`0x61 88 01 04` 有回 `88 01 04 01`，
之後任何指令都不回；控制器 CAN 硬體照樣回 ACK 到 **0.503 s**，接著下線 1.51 s，2.01 s 重開、3.01 s 週期訊息從頭來。
看門狗是 LPO 128 kHz、TOVAL 0xFFFF = 0.512 s（`system.c` `Enable_WDOG()`），對得上。

**原因（由程式推得，沒有用除錯器確認——板子是加密的）**：`Prodct_mode()` 進入時呼叫 `uart_deinit(LPUART0)`
（production.c:205），但 LPUART0 只在 `BT_MODEL` 或 AAJ/MYS/KUWAIT/CARMAX 才 `uart_init`（main.c:226-234），
EJS 的時脈從沒開過，bootloader 映像裡也沒有 LPUART0~2 的位址。碰沒開時脈的周邊 → bus fault → `HardFault_Handler`
原地 `while(1)` 不餵狗。主機端測試抓不到：假周邊不模擬 PCC 時脈閘控。兩段程式都是初始匯入 `ef8f583` 就有，
所以這個 repo 出的每一版 EJS 都進不了產測；OBD 入口（vehicle.c:469）一樣會走到 `Prodct_mode()`。

2026-10-14 使用者仍要求上機，用 `tools/pcan/prod_test.py --auto --manifest <b4 manifest>` 重測（板子一般模式讀版本是 b4／BL r10）：
88 01 04 回 01（PASS），2 ms 後的 D3 讀序號沒回覆，進入後 0.471 s 最後一次 ACK、離線 1.541 s，和 10/13 相同。
使用者問過「是不是 FD 沒切換」：不是。雷達 CAN 入口（radar.c:837-847）用 FD 回覆後直接進 `Prodct_mode()`，
不設 `canFD_prod`、不重設 CAN（那個旗標只有車身 CAN vehicle.c:476 與 1 kHz 車速 vehicle.c:1377 兩個入口設；
重設時 `HMICAN_cfg` 最後也是 FD 500k/2M，can.c:289-295）；D3 指令本身有被 ACK；產測迴圈每圈 `FEED_DOG`
（production.c:220），重開代表 CPU 沒走到迴圈，格式問題不會讓它重開。

**Why:** 產測是出貨流程的一部分，發行資料夾還附了那份檢測說明，但照它做會直接重開機。
**How to apply:** 修正前上機重測不會有新資訊，使用者要測時先說明這點；修好後用 `prod_test.py` 驗證
（`--auto` 只跑純 CAN 的步驟；不加就是完整流程，接線、量測會停下來問；91 休眠之後那段還沒上機跑過）。
**2026-10-14 已修正並 commit（a70285a 重排、32d8ef6 修正、58ee576 基準、ce1d0a6 升 b6），開 MR !47（CI #721 通過）；同日燒 b6 上機驗證通過——進入後指令都有回覆、超過 1 s 沒有離線**：switch_type.h 新增 `LPUART0_USED`／`LPUART0_BAUD`（main.c 改用它），
停用／重啟 LPUART0 搬進 `UART_prod_pin_init()` 包 `#if LPUART0_USED`（那支函式先整支重排，Prodct_mode() 只刪一行免重排）；
測試端 `fake_hw` 的 `pcc_access()` 記錄「時脈沒開就碰周邊」，`prod_close()` 每輪檢查。124/124、mutant 通過；
cppcheck 基準要手動加 uart.c 8.7（6→8）與 switch_type.h 2.5（1→2），分三個 commit（重排／修正／基準）。量測手法：PCAN `CAN_InitializeFD` 後開 `PCAN_ALLOW_ECHO_FRAMES`(0x2C)，每 50 ms 送一包不在
雷達接收過濾裡的心跳（0x6F0），有回送（MSGTYPE 0x20）就代表控制器 CAN 有回 ACK——不用除錯器就能量出卡死到重開的時間點。
相關：[[pemicro-attach-peek]]、[[dbc-tests-via-pcanbasic]]。
