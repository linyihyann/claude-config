---
name: show-commit-before-committing
description: "Always show the proposed commit message and file list for review, and wait for approval, before running git commit"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: ba4d24dd-3487-4aaf-bb5d-b507f3211bc0
  modified: 2026-09-07T02:56:17.177Z
---

在這個專案 commit 之前，**先把要提交的內容攤出來讓使用者看過並同意，才真的執行 `git commit`**：
完整的 commit message、以及這次會納入的檔案清單（哪些納入、哪些刻意留著不納入）。
「可以 commit 了」不等於「直接 commit」——除非使用者明確說「直接提交／不用給我看」。

**Why:** 使用者 2026-09-07 明確要求。這個 repo 的 commit message 承載的是決策理由，
不是變更摘要（例如為什麼手動改 baseline 而不跑 `--update-baseline`），寫錯或漏寫等於
把判斷依據弄丟；而且 GitLab 的 pipeline／MR 視圖會直接顯示訊息內容，見
[[no-claude-coauthor-trailer]]。工作樹裡常有多組不相干的未提交改動
（見 [[uncommitted-work-and-recovery]]），哪些該進同一個 commit 是使用者的決定。

**每次 commit 前還要多問一句：這次需不需要改版號？**（2026-09-07 使用者要求）
版號在 `src/main.c` 的 `FW_VER[5] = {VER_1ST, VER_2ND, VEH_INFO, 0, (BETA << 6) | n}`。
只有最後那個 `n`（低 6 位）是實質可動的——`[0][1]` 綁 PCB（`FS32K_94G008` → 94.8）、
`[2]` 綁車型（`CUBTEK_CMC_EJS` → 0xFE = 254）、bit7:6 是 `VERSION_CLASS`
（`production.h`：0=ALPHA、1=BETA、2=RC、3=RELEASE）。寫法是 **94.8.254.0 b\<n\>**。
**出貨時要把 `b` 改成 `r`**，也就是 `VERSION_CLASS` 從 `BETA` 換成 `RELEASE`，
`FW_VER[4]` 變成 `(RELEASE << 6) | n` = `0xC0 | n`（2026-09-07 使用者說明）。
截至 2026-09-07，**b1 從來沒有出貨過**，所以不要把 b1 講成「出貨版」；
它只是「重試五次、拔除雷達後 22 秒才報 Error」的那一版。
改的時候 `tools/test/fake/fake_firmware.c` 那份 `FW_VER` 要一起改——它宣稱與韌體相同，
因為 `Sys_cfg_init()` 靠比對兩者決定要不要重寫 flash（2026-09-07 發現它已經漂掉過）。

**How to apply:** 先做完所有改動與驗證，然後在回覆裡以可讀格式列出
①完整 commit message ②`git status --short` 風格的納入／不納入清單 ③必要時 `--stat`，
接著停下來等回覆。經同意後才執行。訊息用台灣繁體中文、沿用 repo 既有的
「CI：」「文件：」「韌體：」前綴風格（見 `git log --oneline`），不要加
Co-Authored-By trailer。多行訊息在 Bash tool 裡用 heredoc（`-F -` 搭配 `<<'EOF'`），
**不要**用 PowerShell 的 here-string `@'...'@`——那會讓訊息開頭多一個 `@` 字元。
