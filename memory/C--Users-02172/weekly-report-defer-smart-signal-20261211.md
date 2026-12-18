---
name: weekly-report-defer-smart-signal-20261211
description: "20261211 週報的「智慧號誌」（#4）內容延到下週寫入，草稿存在這裡，下週週報要補進去"
metadata:
  node_type: memory
  type: project
  originSessionId: c92220fa-727b-4dad-88b0-9573a369abc5
  modified: 2026-12-11T08:18:38.448Z
---

使用者 2026-12-11 指示：`週報_軟體開發部_林義晏_20261211.xlsx` 的 #4 智慧號誌不寫入（維持空白的「本週：／下週：」），內容改到下週（20261218）的週報寫入。

**Why:** 使用者決定延後；下週週報的週期從 20261211 那份的完成時間起算，12/04 15:38～12/11 的智慧號誌工作不補進去就會漏掉。

**How to apply:** 下週做週報時，#4 的「本週」要包含下面這份草稿（先重新核對各項狀態：MR 是否已合併、是否已實機驗證，再與下週新做的事合併，並照 skill 流程先給使用者確認）。草稿的資料基準是 2026-12-11 的狀態。

2026-12-11 草稿（已潤飾，xlsx 內容不寫 issue 編號）：

```
本週：
   1. LoRa 通訊安全第 2 階段後續修正（尚未合併、尚未實機驗證）
     1.1 125K 封包只處理一次；等回覆時丟掉新的本桿請求 → 不重複處理，原請求不被蓋掉
     1.2 補別桿請求、長度不足、換鑰空資料的檢查 → 不讀沒收到的資料，不合規封包被拒收
     1.3 清理沒用的欄位與舊程式，補測試與變異測試 → 測試強度待排程恢復後驗證
   2. A/B 切換複製金鑰頁與計數器頁（bootloader 端尚未合併）→ 切換後新版本讀得到金鑰與計數器
   3. 換版本與換設備金鑰的指令（尚未合併）→ 金鑰可用指令更換
   4. ESM 的指令位置改由呼叫端指定（已合併）→ bootloader 認得出更新資料
   5. bootloader 的 LoRa 封包改用 ESM 與硬體 AES，拿掉交握碼，一次只收一個工具的指令（尚未合併、尚未實機驗證）→ 與 controller 同一套封包格式
   6. 設定模式的閃燈不再算警示進行中（已合併、尚未實機驗證）→ 警示指令不被拒絕

下週目標：
   1. 合併通訊安全後續修正與換鑰指令的 MR（先處理合併衝突）
   2. 實機驗證：燒錄後跑完整自動測試、UART 迴路、設定模式的警示指令
   3. 補完 lora_cmd.c 剩下的 A/B 修改
   4. bootloader 的 ESM 與 A/B 複製 10 頁：開 MR、合併
```

2026-12-11 對照的來源（下週核對用，Enni/smart-road-active-warning-system_*）：
- controller MR !128（`fix/security-followups` → `LoRa_Security`）當時還開著，`merge_status` 是 `cannot_be_merged`，Closes #102、#105～#109、#112、#113、#115、#117、#120、#122、#124～#129、#131
- controller `feat/101-rekey-cmds`（worktree `ctrl-lora-rekey`）領先 9 個 commit，未推送、沒有 MR（#94）
- bootloader `feat/101-bl-security`（worktree `bl-lora-security`）領先 15 個 commit，未推送、沒有 MR（#19、#20）
- controller MR !130（#138）已合併；MR !91（#66，設定模式閃燈）已合併到 `LoRa_Collision`
- 下週目標的排序依據：P1 是 controller #1、#2、#24、#65、#102；bootloader #8 被 controller #24 擋住
