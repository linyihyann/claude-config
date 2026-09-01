---
name: radar-error-delay-pending-pm
description: 拔除雷達到報 Error 要 24 秒，是否縮短已於 2026-08-21 送 PM 決定，在回覆前不要改 RADAR_RST_CNT
metadata: 
  node_type: memory
  type: project
  originSessionId: ab6686dc-6560-494e-9fb6-a7dfe428338f
  modified: 2026-08-21T06:06:17.281Z
---

2026-08-21 板凳測試提出「拔除雷達應該要立即反應錯誤」。分析後確認**不是 bug**：確認表
§1-4～§1-7 只寫「閃爍五回及發出警示音後，該側減光恆亮」，沒有規定時間。使用者決定
**先不改，去問 PM「拔掉接頭到警示可以接受幾秒」**，在得到答覆前不要動
`RADAR_RST_CNT`。

**Why:** 24 秒裡有 22 秒是 `Diagn_radar()` 重開雷達電源試 5 次（每輪約 4.4 秒），只有
2 秒是判定斷線。重試是為了吸收 crank／低電壓瞬斷（確認表 §2-4/§2-5 要求 11V→6V→11V
連續 20 回不得誤動作），拿掉它會讓好雷達每次下探都嗶五聲。但 Error 自 2026-08-13
起會自己復原，誤報代價已大幅下降，所以權衡確實該重算——這是規格決定，不是修 bug。
對照組：車輛 CAN 斷訊的 Error 沒有重試，5 秒就報。

**How to apply:** PM 給出秒數後，改 `RADAR_RST_CNT` 即可（每次重試約 4.4 秒）；若要求
「立即」，則需拆成「偵測到斷線立刻報 Error + 背景繼續重試」。**改動不能只動那個
define**，同時要更新 `tools/test/mutants.json` 的 `radar-retry-count`（find 是逐字比對）、
`test_diag_radar.c` 的 `check_radar_retries()`／`ERR_WINDOW_MS`、CLAUDE.md 與
`requirement-traceability.md`／`test-coverage.md` 裡寫死的「約 26 秒」，並確認
`vbat_brownout_*` 三個測試（重試次數是它們的前提）。相關：[[check-docs-after-changes]]
