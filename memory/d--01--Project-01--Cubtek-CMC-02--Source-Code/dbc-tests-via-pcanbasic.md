---
name: dbc-tests-via-pcanbasic
description: DBC 相關的 CAN 測試腳本一律用 PCAN-Basic (Python) 寫，另一支轉接器留給 PCAN-View 觀察送出的資料
metadata: 
  node_type: memory
  type: feedback
  originSessionId: a624a7a4-2a85-4a52-8fc7-36046a97f786
  modified: 2026-10-14T00:24:09.201Z
---

往後所有依 DBC 做的 CAN 測試，**用 PCAN-Basic API 寫 Python 腳本**，不要再產靜態的
PCAN-View 傳送清單（`.xmt`）。觀察端固定用 **PCAN-View 接在另一支轉接器上**看送出去的資料。

**Why:** `.xmt` 送的是固定資料——PCAN-View 的 Edit Message 只有 ID / DLC / Data /
Cycle Time / Paused，**沒有遞增、沒有序列、沒有腳本**（已查過 v4.3 的隨附說明文件）。
所以掃描（車速 0→150→0 反覆）、階段式情境、時序相關的測試它都做不到，而那些正是驗
門檻與狀態機需要的。用腳本則什麼都能做，還能即時印出目前值方便對照。

**How to apply:**

參考實作是 [`tools/pcan/ejs_sim.py`](d:/01. Project/01. Cubtek_CMC/02. Source Code/tools/pcan/ejs_sim.py)，
新腳本照它的樣子寫：

- **只依賴 `PCANBasic.dll`**，用 `ctypes` 直接呼叫，不要引入 PEAK 的 `PCANBasic.py` 包裝模組。
  DLL 用腳本自身路徑（`os.path.dirname(os.path.abspath(__file__))`）找，這樣從任何工作目錄
  執行都可以。
- **DLL 不進版控**（第三方二進位，位元數還要對上各機器的 Python）。`.gitignore` 用窄規則
  `tools/pcan/*.dll`；repo 裡那兩行全域 `*.exe` / `*.dll` 是刻意留著註解讓團隊決定政策的，不要動。
- 腳本放 `tools/pcan/`。這個目錄**不在 pre-commit 重檢查的觸發清單**內（那份只認
  `.c/.h/.ld/.mk`、`.cproject`、`tools/{test,ci}/`），因為它是上機工具、不參與建置與閘門。
- 標配這幾個選項：`--list`（列通道與 device_id）、`--dry-run`（只算不送，驗邏輯）、
  `--duration`（限時自動停，煙霧測試用）、`--channel`。

**雙轉接器配置**（這台機器上有兩支 PCAN-USB FD）：

| handle | device_id | 用途 |
|---|---|---|
| `0x51` | 238 (`0xEE`) | **腳本送車身 CAN**，接 J3 pin 7/8 |
| `0x52` | 0 | **PCAN-View 觀察**，通常掛在雷達匯流排 |

辨識哪支是哪支：拔掉一支再跑 `--list`，剩下的那個 handle 就是還插著的。
handle 依插上的順序給，不跟著轉接器走：2026-10-14 只插 device_id 0 那支時，它就是 `0x51`。

雷達那條（FD 500k/2M）的腳本參考 `tools/pcan/prod_test.py`：`CAN_InitializeFD`＋echo frame 心跳量控制器 ACK，
收送放背景執行緒；計時用 `time.perf_counter()`，Windows 的 `time.monotonic()` 解析度只有約 15.6 ms。

**兩個會浪費時間的坑：**

- `TPCANChannelInformation` 必須**自然對齊（52 bytes）**。加 `_pack_ = 1` 會變 49，
  `CAN_GetValue` 直接回 `0x8000` 拒絕，而且不會說原因。
- 匯流排上只有轉接器一個節點時（控制器沒接或沒上電），送出去拿不到 ACK，`CAN_Write`
  會塞住並回錯誤。那是預期行為，不是腳本壞了。

車身 CAN 的接線與訊號位置見 [[can-net-names-swapped-on-schematic]]，程序文件是
`S32DS_VS_94G002_1u03/docs/bdcan-simulation-test.md`。
