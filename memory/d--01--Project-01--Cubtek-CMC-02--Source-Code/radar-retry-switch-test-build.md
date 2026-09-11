---
name: radar-retry-switch-test-build
description: PM 於 2026-09-07 決定先做「拔雷達不重試、2 秒就報警示」的測試版，開關是 RADAR_RETRY_EN，出貨前要先解掉 §2-5 誤發報
metadata: 
  node_type: memory
  type: project
  originSessionId: ba4d24dd-3487-4aaf-bb5d-b507f3211bc0
  modified: 2026-09-07T03:04:31.615Z
---

取代原本的「等 PM 給秒數」（2026-08-21～2026-09-07）。**PM 已決定**：先做一版
**不重試**的測試版做平台實測，出貨版怎麼定另議。做法是 `inc/diagnostic.h` 的
**`RADAR_RETRY_EN`**（測試版 `0`、出貨行為 `1`），retry 整段是被 `#if` **關掉、不是刪掉**
——這是使用者明確要求的形式。

實測時間（harness 量的，不是估算）：運行中拔除 **2.0s 判定／2.5s 第一聲**，
拔著上電 **6.0s／6.549s**；`RETRY_EN=1` 則是 22.5s／26.549s。那 0.5s 是
`Alert_user_warn0_tempo()` 本來就有的前置延遲。警示內容（閃五回＋蜂鳴→該側減光恆亮）
一個位元都沒改。

**Why:** 重試額度同時也是「雷達短暫失聯又回來」的緩衝。確認表 §2-5 允許電壓下探到
10 秒，現場照「大約十秒」操作實際做出 10.1 秒，超過 `Check_Vbat_volt()` 給的 10 秒寬限；
沒有重試可吃就會**當場報一次完整 Error**（實測蜂鳴 2000ms、兩側燈各 2891ms）。那是
誤發報，而 §2-5 歸在「惡意操作及誤發報確認」底下。會自行復原，但駕駛看得到也聽得到。
**這一版正式出貨前要先解掉這件事。**

**How to apply:** 開關改回 `1` 時，同一個 commit 要把 `tools/test/mutants.json` 裡
`mutants_parked_while_RADAR_RETRY_EN_0` 的四個 mutant 搬回 `mutants`（它們只在重試被選中時
才咬得到）。測試會自己跟著開關選期望值，所以**沒有 mutant 釘「開關是哪個值」，也不該有**
——第一版寫過一個 `radar-retry-switched-back-on`，實測就是這樣存活的，已移除；那 2 秒改由
`radar-disconn-timeout-longer` 壓著。cppcheck baseline 有一條 `misra-c2012-2.5`
（`RADAR_RST_CNT` 變成未使用巨集）是為這一版加的，開關改回去後會自動消失。
相關：[[check-docs-after-changes]]、[[misra-c-compliant-code]]
