---
name: s32ds-build-stale-paths
description: "94A010_BUS_77G S32DS 專案的建置方式,以及 .args/makefile 內含跨機器失效絕對路徑的陷阱"
metadata: 
  node_type: memory
  type: project
  originSessionId: e436af5b-0f32-4d70-b4a6-84da233b29cd
  modified: 2026-08-26T01:52:04.898Z
---

這個 S32DS (Eclipse CDT) 專案用 make 直接建置,不需開 S32DS GUI。工具鏈在本機位於 `C:\NXP\S32DS_ARM_v2018.R1`。建置指令為在 `S32DS_VS_94G002_1u03/<組態>/` 下跑 msys32 的 `make.exe -j8 all`,PATH 需含 msys32 與 `Cross_Tools/gcc-arm-none-eabi-4_9/bin`(`.vscode/tasks.json` 已備妥對應 task)。

陷阱:`<組態>/**/*.args` 與 `<組態>/makefile` 是 S32DS 產生的檔案,裡面寫死絕對路徑,且來自多台歷史開發機(`D:/program/S32DS/...`、`C:/Users/01638/...`、`C:/Users/B0183/...` 等數個不同專案根)。換機器後會以 `ewl_c9x_noio.specs: No such file or directory` 之類的錯誤失敗。`.cproject` 本身是乾淨的(無絕對路徑),所以讓 S32DS 重新產生應能得到正確路徑。

2026-08-26 已修好 Debug 與 Combine 兩個組態:專案內路徑一律改成相對的 `../`(避開現在路徑含空白與中文字),S32DS 安裝路徑改指向 `C:/NXP/S32DS_ARM_v2018.R1/`。**Release 與 Debug_RAM 尚未處理,仍是壞的。**

其他已知狀況:Combine 組態的 makefile 沒有 post-build,不會產生 `.bin`,產出只有 `.elf` 與 `.srec`;目錄裡那個 `_Combine.bin` 是 2019 年的殘留物。`tasks.json` 有多個 task 指向工作區根目錄的 `tools/`,但該目錄不存在,那些 task 會失敗。

**Why:** 這些失效路徑不是程式碼問題,查起來要繞很久才會定位到產生檔;知道 `.cproject` 乾淨這點可省下重查。
**How to apply:** 建置失敗且錯誤訊息像是找不到 specs 或標頭檔時,先檢查該組態的 `.args` 有沒有別台機器的絕對路徑,而不是去動原始碼。
