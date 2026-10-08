---
name: pemicro-attach-peek
description: 用 pegdbserver_console + arm-none-eabi-gdb 讀板子上的變數與暫存器時的限制：不加 -attachonly 會 reset、attachonly 又停不了核心，RAM 快照能撐過 reset
metadata: 
  node_type: memory
  type: reference
  originSessionId: 2e852a81-a844-4ef2-8618-815d0d7ca423
  modified: 2026-09-21T08:27:42.785Z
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
相關：[[bootloader-fsec-secures-the-part]]。
