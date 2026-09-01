---
name: bsw-test-harness-hino-port
description: "HINO 500 重型包裡的 tools/test 主機端測試框架 — 來源、移植狀態,以及兩個容易踩的板級陷阱"
metadata: 
  node_type: memory
  type: project
  originSessionId: e436af5b-0f32-4d70-b4a6-84da233b29cd
  modified: 2026-08-26T04:51:52.938Z
---

`94A010_BUS_77G_20260504_HINO_500重型故障無buzz&左右lamp\tools\` 這份測試框架**原本是 Cubtek CMC 專案的**(來源 `D:\01. Project\01. Cubtek_CMC\02. Source Code\tools\test`,Makefile SHA256 相同),對照的需求文件是 `DH BSW_基本機能確認表`,測的是 `CUBTEK_CMC_EJS / FS32K_94G008`。它被整份複製過來,對不上這裡的原始碼(缺 `tool/MovingAve.c`、`CAN_FD_BUF_STRUCT`)。

2026-08-26 已完成 HINO 移植,新增 `Makefile.hino` 一套獨立建置(`make -f Makefile.hino`),6 個測試對照 release 測試表與 2026-05-05 需求信,在專案實際位置 6 passed / 0 failed。細節見 `tools/test/PORTING-HINO.md`。原本的 `make`(94G008 套件)在這一包**仍然建不起來**,那是預期的。

移植時踩到、也最容易再踩的兩個陷阱:

1. **蜂鳴器頻率讀回**:`FTM_cfg()` 的預除頻是**隨頻率分段**的(<125→32、250-499→8、500-999→4…),不是每個 FTM 固定。94G008 板級檔用固定 `10000000/MOD`,拿到 94A020 上讀 523Hz 會變成 261Hz(低一個八度)。正解是從 `FTM->SC` 讀回 `PS` 重建時脈。

2. **雷達存活模型**:這個專案判定斷線是比較 `radar_var.frame_num`(匯流排收到的 beacon 編號)與 `warn_rpt[i].frame_num`(雷達回抄的編號)的**差值**,不是看單一計數器有沒有在動。沿用 94G008 的「遞增 warn_rpt」模型會讓兩者都停在 0,差值恆為 0,**任何斷線測試的前置條件都會靜靜失敗**。

另外兩個從程式裡讀到、文件沒寫的事實:`key.c` 的子車預設(push_cnt==3)與系統診斷(push_cnt==4)**共用 `sys.flag.diagn_mode` 這一個旗標**,只能靠事件或音階方向區分;`PW_KEY_DEBOUNCE` 是 30000(3 秒),對應規格的「第 N 次長按 3 秒以上」。

**Why:** 這兩個陷阱都不會讓建置失敗,只會讓測試靜靜地測不到東西 —— 頻率那個會讓斷言比對到錯的值,存活模型那個會讓前置條件永遠不成立。查起來很花時間。
**How to apply:** 之後若要把這套框架移植到第三塊板子,先確認這兩件事,再寫測試內容。
