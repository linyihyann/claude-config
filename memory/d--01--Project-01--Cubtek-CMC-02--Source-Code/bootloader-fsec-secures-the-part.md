---
name: bootloader-fsec-secures-the-part
description: "P&E wipes the board right after a successful flash because the image secures it — S32DS asks first, the VSCode console server does not"
metadata: 
  node_type: memory
  type: project
  originSessionId: 7e2cfd3a-cb46-44ea-a689-bb769d6c7a3e
  modified: 2026-08-19T07:42:03.760Z
---

The bootloader `.bin` carries `FSEC = 0xFF` at `0x40C` (SEC=0b11, secured); the `0xFE` in
`startup_S32K144.S:301` never reaches the chip because both linker scripts park `m_flash_config` at
`0x10400` while the S32K144 only ever reads `0x400`. So every Combine image secures the part.

**Why:** pegdbserver programs correctly — `EM` → `PM` → `VC` all pass ("Checksum Verification
Successful") — and then its own post-program `RE` reports `Device is Secure.` followed by
`Device is secured. Erasing ...`. **It wipes the firmware it just verified.** The blank chip then
throws UsageFault → BusFault → HardFault and the DAP drops to `0xFFFFFFFF`; that is the
`0xfffffffe` lockup seen in every cortex-debug log. S32DS runs the identical sequence through the
identical server, but its Eclipse plugin raises a **dialog** asking whether to erase — declining it
is the only reason flashing from S32DS has ever worked. Confirmed 2026-08-19 from the gdb-server
TERMINAL tab; flashing was never the failure, the post-flash auto-erase was.

**How to apply:** to flash from VSCode, patch the local `.bin` at `0x40C` to `0xFE` — with the part
unsecured the auto-erase never triggers and the firmware survives (verified: reaches `main`). Backup
kept as `*.orig.bin`; stock SHA-256 `d4a448b2…904630`. The `.bin` is not a makefile prerequisite
(`Combine/makefile:64` lists only `$(OBJS)`, the `.ld`, `$(USER_OBJS)`), so `touch`
`S32K1xx_flash_Combine.ld` after changing it or the relink silently will not happen. Both files are
gitignored — invisible to git, and CI keeps its own `BOOTLOADER_BIN` at `0xFF`. Do not read a
post-`Transfer rate:` lockup as a flashing failure. No P&E command-line programmer is installed
(only `pegdbserver_console.exe`), so there is no flash-without-a-debug-session route on this machine.
Open question for PM: is shipping secured deliberate? A backdoor key (`KEYEN=0b10`) would give both.
