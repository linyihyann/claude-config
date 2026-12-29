---
name: coding-rules
description: "寫程式、改程式的共用寫法規則（新舊程式碼範圍、命名、註解、格式、hook），所有專案共用（以 C 韌體為主）。Use before writing or modifying code, or proposing a code change in a reply — even for a one-line change. Load together with coding-rules-production (production code) or coding-rules-test (test code)."
---

# 程式寫法規則（共用）

這份是正式程式與測試程式都要照做的規則。另外依檔案種類再載入一份：

- 正式程式：`coding-rules-production`
- 測試程式：`coding-rules-test`

哪些檔案是測試程式，由 repo 的 `.coding-rules.json` 的 `test_dirs` 宣告（glob，相對於 repo 根目錄，格式同 `hal_dirs`），不從檔名或目錄名稱推測。`test_dirs` 缺少時先問使用者，同意後寫進去；沒有測試目錄就寫 `[]`。

**新舊程式碼的範圍**（以下各節通用，節內另有寫明的以節內為準）：

- 新寫的程式碼：全部照做
- 修改既有程式碼：新增或改到的地方照做，其餘不整批改（既有的宣告位置、名稱、註解與被註解掉的程式碼、大函式、狀態機、callback 裡的處理、模組的切法）
- 只改空白（縮排、行內空格）的舊行不算改到的地方：改排版不必順手修這些行的舊違規（使用者 2026-12-24 決定）
- 發現既有程式違反規則：先列出來說明
- 要全面整理，或要改被多個檔案（尤其別人維護的）使用的部分（例如 `sys.*` 的欄位、別的 `.c` 也在比對的狀態碼）：先問使用者，分階段收斂

hook：Edit／Write `.c`／`.h` 之後會檢查禁用函式並排版；有 `.coding-rules.json` 的 repo，commit／push 前會跑 cppcheck 與 MISRA 檢查。被 hook 擋下、或新 repo 要啟用時，讀 [commit-hooks.md](commit-hooks.md)。

## 變數在使用時才宣告

區域變數在第一次使用的地方才宣告，不集中在函式最上面：

- 迴圈變數寫在 `for` 裡（`for (uint32_t block_idx = 0U; ...)`）
- 只在某個分支用到的變數，宣告在那個分支裡

## 函式宣告與格式

- 不為了「將來可能需要」新增介面、抽象層或設定參數：小型 MCU 上每一層都占 flash 和執行時間，用不到的層也要有人維護
- 只在本檔案使用的函式宣告為 `static`（MISRA C:2012 Rule 8.7）
- 不修改內容的指標參數加 `const`（Rule 8.13）
- 沒有參數的函式寫 `(void)`（Rule 8.2）
- `if`、`else`、`for`、`while`、`do` 一律加大括號（Rule 15.6）
- `if`／`else`、`for`、`while`、`switch` 的區塊結束後，空一行再寫下一段；接續的程式碼使用區塊剛算出的結果時不空行。下一行是外層的 `}`、或同一個敘述的 `else`／`while (...)` 時也不空行

  ```c
  for (index = 0U; index < POLE_COUNT; index++) {
      if (pole_id[index] == target_id) {
          break;
      }
  }
  if (index == POLE_COUNT) {  /* 檢查上面迴圈的結果：有關聯，不空行 */
      return false;
  }

  retry_count = 0U;           /* 和上面的查詢無關的處理：空一行 */
  ```
- 一行只宣告一個變數：`uint8_t* a, b;` 只有 `a` 是指標
- 標頭檔用 include guard（`#ifndef MQTT_H` … `#endif`，Dir 4.10）

## 變數名稱要看得懂

名稱讓第一次讀的人看得懂它存的是什麼：

- 不用單一字母或沒有內容的名稱：`i`、`j`、`k`、`n`、`x`、`tmp`、`temp`、`val`、`data`、`flag`、`ret`、`test`。迴圈變數也一樣（`for (uint32_t block_idx = 0U; block_idx < block_count; block_idx++)`）
- 不用編號區分（`ptr1`／`ptr2`）：名稱說出兩者的差別（`rx_raw`／`rx_frame`）
- 不用自創縮寫。通用縮寫（`len`、`idx`、`cnt`、`buf`、`msg`、`cfg`、`rx`／`tx`）和對象組合成完整的意思（`payload_len`、`block_idx`、`rx_buf`）
- 有單位的值，名稱帶單位（`timeout_ms`、`delay_us`、`clock_hz`、`battery_mv`、`charge_ma`、`board_deg_c`、`image_bytes`）
- 布林值用「是／否」的名稱（`is_entry`、`has_ack`、`can_publish`）
- 函式名稱用「模組前綴＋小寫底線」，前綴可以大寫（`MQTT_publish`、`IOT_can_publish`），同模組同前綴；巨集與列舉常數用大寫底線（`MQTT_T_5S`）；`typedef` 的型別以 `_t` 結尾
- 不用表示型別的前綴（`u8Count`、`pu32Reg`）
- 結構裡保留位元或對齊用的欄位叫 `reserved`
- 不用底線開頭的名稱（MISRA C:2012 Rule 21.2）；CubeMX 產生的不在此限

## 註解只寫「為什麼」

註解只說明程式碼表達不出來的「為什麼」，盡量不寫。需要一長串註解才說得清楚的邏輯，先重構（抽函式、有名字的 `bool`、`#define` 常數、有意義的名稱），重構後還需要說明的才寫：

- 要寫的：為什麼這樣做、為什麼不用看起來更簡單的做法；硬體或協定的規格與限制（附手冊章節，例如「AT 指令手冊 3.24.4」）；外部元件的已知問題與因應方式；時序要求（例如 PC 端 16 秒逾時）；MISRA 偏離的理由
- 不寫的：重述程式碼的註解（`// retry again`、`// set state to INIT_STATE`）；被註解掉的程式碼（直接刪，git 有紀錄）；日期、作者、修改紀錄
- 函式說明：對外函式在 `.h` 寫呼叫者要知道的約定（參數的單位與範圍、長度上限、回傳值的意義、能在 ISR／主迴圈呼叫、會不會等待）；`static` 函式不寫檔頭註解，有「為什麼」要說明時才寫
  - 固定四項，合計不超過 6 行：做什麼（一句）、`true`／成功時呼叫端得到什麼、`false`／失敗時哪些情況與哪些東西保證不變、限制（前置條件、可不可重入、會不會等待、能不能在 ISR 呼叫）
  - 不寫在 `.h`：內部步驟與檢查順序、封包格式與欄位組法、用到哪些模組、模組的整體說明（放 `.c`）。同一份資訊只寫一處，其他處寫「見 X」
  - 限制是每個函式各自的約定，呼叫的人只看一個函式的說明就要能知道，所以每個函式各寫一次
- 修改程式時，同一段的註解一起更新或刪除

原因：註解不會被編譯也不會被測試，程式改了常常沒跟著改；和程式不一致的註解比沒有註解更容易誤導。

`.h` 的註解上限 6 行（使用者 2026-12-17 決定）：ctrl-lora-security 的 `Core/Inc` 近兩個月新寫的 `.h`，註解占全檔 30%～60%（`bank.h` 168 行中 94 行、`lora_txq.h` 141 行中 86 行），多半是模組說明與內部步驟；寫的人讀完規格，分不出哪些是呼叫端用不到的。規則只說「寫什麼」時擋不住，所以加固定格式與行數，並由 `check_headers.py` 機械檢查（`errors-once.md`，腳本層）。

## 修 bug 先寫能重現的測試

- 專案有主機端測試時（例如 `tools/test`），照 `tdd`：先寫能重現問題、目前會失敗的測試，確認它失敗後再修，修完確認它通過；每個測試只驗證一個行為
- 測試做不到的（硬體時序、實際通訊），在回覆裡寫出重現的步驟和預期結果，再修

## 改完程式後跑哪些測試

專案有主機端測試時，全部主機測試加上 CI 的報告檢查由主對話在審查之後、最後一次程式修改之後跑一次，視情況再跑 `crap.py`；`fw-test-writer`、`fw-code-writer` 只跑定義檔指定的測試檔，不跑整組。新增行為或改判斷邏輯時，綠之後交 `fw-mutant-writer` 寫 mutant，只跑 `--coverage`；mutant 一律不在本機跑，只由排程跑。跑之前讀 [testing.md](testing.md)：要跑什麼、指令、哪些交給排程。
