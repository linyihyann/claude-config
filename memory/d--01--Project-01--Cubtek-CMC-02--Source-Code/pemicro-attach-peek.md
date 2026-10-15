---
name: pemicro-attach-peek
description: 用 pegdbserver_console + arm-none-eabi-gdb 讀板子上的變數與暫存器時的限制：不加 -attachonly 會 reset、attachonly 又停不了核心，RAM 快照能撐過 reset
metadata: 
  node_type: memory
  type: reference
  originSessionId: 2e852a81-a844-4ef2-8618-815d0d7ca423
  modified: 2026-10-13T08:48:48.796Z
---

2026-09-21 用 P&E Multilink 幫使用者看板子（launch.json 🐛 那組的路徑）：
- server：`C:/NXP/S32DS.3.6.8/eclipse/plugins/com.pemicro.debug.gdbjtag.pne_6.1.8.202603121731/win32/pegdbserver_console.exe -startserver -singlesession -device=NXP_S32K1xx_S32K144F512M15 -serverport=7224 -interface=USBMULTILINK -port=USB1`，
  gdb：`C:/NXP/S32DS.3.6.8/S32DS/tools/gdb-arm/arm32-eabi/bin/arm-none-eabi-gdb.exe -batch -ex ... Debug/*.elf`。
- **不加 `-attachonly` 連上去就 reset**（PC 停在 0x410 bootloader，周邊時脈未開、暫存器讀到 0x80008000 垃圾），
  但 **RAM 撐得過 reset**——`p sys.flag` / `p diagn_var` 讀到的是 reset 前那一刻的狀態，等於免費的快照。
- 加 `-attachonly` 板子照跑，但 P&E 拒絕在 running 時讀記憶體（PE-ERROR: Can't read memory while part is running），
  `monitor halt` 不存在、`interrupt` 會變成 reset，**沒有「不 reset 就停核心」的辦法**；要看運轉中的周邊
  暫存器得用 hbreak 當陷阱（連線 reset → 下斷點 → continue → 使用者操作 → 命中時讀）。
- 先確認板子是 VSCode 燒的未加密映像（`tools/flash/bootloader_fsec.ps1 -Mode show` 是 0xFE、Debug srec 時間戳）；
  量產版 Combine（0xFF）連上去 P&E 會整片抹除。
- VSCode 的燒錄工作階段（port 50000）沒停掉會佔住探棒，先按 Shift+F5。
- 2026-10-13 讀開關計數成功：server 背景啟動 + `gdb -batch -x <script>`，一次就讀完；函式內的 static 用 `p 'key.c'::Key_detect::on_dbce_cnt`。
  **放開就會歸零的狀態（按鍵計數）要請使用者按住輸入再連線**，reset 前一刻的 RAM 就是按住中的值。先離線 `gdb -batch -ex "p &sym" x.elf` 確認符號都解得到再連。
- **2026-10-13 差點抹板**：只查了本機 Combine 映像的 FSEC 是 0xFE 就連線，板子上卻是加密的映像，pegdbserver 每次都 `Device is secured. Erasing ...`。
  這次沒抹成（`Soft reset failed` → 進不了除錯模式；事後 CAN 讀到 b4 還在跑），**但不能指望下次也失敗**。本機檔案的 FSEC 不代表板子；
  板子不確定是誰用哪個檔案燒的就不連探棒。另外 gdb `could not connect` 時 `x/` 仍會印出值——那是從 ELF 讀的，不是板子。
  `Unable to load libusb0.dll` 那行無害；探棒被別的 server 占住時是 `Error - Port not found`。
- **只是要讀版本就走 CAN，不碰探棒**：雷達線（J3 pin 3/4，FD 500k/2M）送 `0x61` `DA 04 00..`，回 `0x60` FD 訊框 `DA 04 <FW_VER 5 byte> 01`。
  診斷指令 `0x568` `2A` 在 b4 板上沒回應。**板子沒接 IGN 會睡眠，CAN 全關、連 ACK 都沒有**（PCAN 狀態 `0x40008`），先讓使用者接 IGN／重新上電。
  腳本照 `tools/pcan/ejs_sim.py` 的 ctypes 寫法，改用 `CAN_InitializeFD`（`f_clock_mhz=80, nom_brp=2, nom_tseg1=63, nom_tseg2=16, nom_sjw=16, data_brp=2, data_tseg1=15, data_tseg2=4, data_sjw=4`）。
相關：[[bootloader-fsec-secures-the-part]]。
