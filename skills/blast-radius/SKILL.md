---
name: blast-radius
description: 韌體改動的影響範圍（blast radius）：在 diff 之外找出這次改動會弄壞的地方（flash 配置、A/B bank metadata、bootloader 與 app 的介面、和 PC 工具／basestation 共用的封包格式、已出貨的舊版），並把「這次改動安全的關鍵事實」用實際執行的程式證明。Use when the user asks 影響範圍、這個改動會弄壞什麼、blast radius、改了會不會影響 bootloader／app／舊版設備，or wants a small diff they don't trust checked beyond the diff itself.
---

# 改動影響範圍（blast radius）

找出這次改動在**別的地方**弄壞什麼。列出呼叫端不是重點，grep 一秒就找得到；要找的是 grep 找不到的破壞。

和 `firmware:fw-review` 的分工：fw-review 審查 diff 本身寫得對不對；這個 skill 看 diff 以外、讀同一份資料或依賴同一個約定的地方。

## 可信程度

寫得很有說服力的分析，對錯都一樣有說服力，所以結論要靠證明。每個安全上依賴的事實，在成本許可下往下推，並寫出停在第幾級：

1. 只是說了。單獨存在時沒有價值
2. 指出程式碼位置：真實的 `file:line`、手冊章節、協定規格的欄位定義
3. 推演出壞的情況不會發生：一步一步走過失敗的路徑，走不到
4. 實際執行過：主機端測試（`tools/test`）、讀 `.map`／`.elf` 的小程式（`arm-none-eabi-nm`、`readelf`）、解析 `.srec`／`.bin` 的腳本；錯了會明確失敗
5. 實機測試重現

依據照 `firmware` plugin 的 `rules/design-basis.md`：「安全」要建立在規格、手冊、已寫進文件的約定上，不建立在「目前的檔案剛好長這樣」。

## 步驟

1. **讀改動**：diff、新增／修改／刪除的符號、行為上的差異，包括 diff 沒寫出來的部分（例如結構多一個欄位，大小和後面欄位的位移都變了）
2. **找出安全的關鍵事實**：多數看起來危險的改動，安全與否取決於一個事實，例如「這個欄位只有 app 讀，bootloader 不讀」「metadata 的版本欄位沒變，舊 bootloader 照舊格式讀得懂」。先找這個事實；它成立，大部分風險一次排除
3. **看 grep 找不到的地方**，逐項確認：
   - **記憶體配置**：linker script 的區段位址與大小、bootloader／app 的 flash 分區、A/B bank metadata 的位置、bootloader 和 app 共用的 RAM（no-init 區、backup register）裡傳遞的旗標
   - **二進位格式**：結構的排列（對齊、packing、endianness）、版本欄位、CRC 涵蓋的範圍。另一方讀同一組 bytes 時一起看：PC 工具、basestation、controller、發行產物（`.srec` 合併位址、`.04` 加密）
   - **已出貨的版本**：設備上的 bootloader 不會跟著更新；新 app 要能被舊 bootloader 驗證、開機、更新，舊 app 也要能被新 bootloader 處理
   - **通訊約定**：命令碼、長度欄位、逾時與重試（對方的規格，例如 PC 工具的逾時）
   - **時序**：中斷優先順序、ISR 執行時間、看門狗餵狗的間隔、DMA 和 CPU 同時存取的緩衝區
   - **建置設定**：CMake 選項、`#define` 開關、最佳化等級、啟動檔；同一個檔案被哪幾個專案或 target 編進去
4. **誠實評估每個風險**：寫出實際發生的機會和發生後的代價。確認的風險和已經排除的分開列。引用真實的 `file:line`；搜尋找不到東西也是答案，寫出搜尋了什麼；不編造呼叫端或 API
5. **證明關鍵事實**：寫一個執行真實程式或真實產物的腳本或測試，執行，貼上結果。腳本放在 scratchpad，不放進 repo，除非要留下來當回歸測試

## 回報

- **做了什麼**：改動內容，包括不明顯的部分
- **安全的關鍵事實**：寫出事實、停在第幾級、證明；證明不了時寫「未證明」
- **風險**：每項寫出怎麼壞、`file:line`、機會多大、代價多大、怎麼確認，重要的附上證明
- **已排除**：檢查過哪些、為什麼沒問題
- **合併前**：最便宜、能抓到真正問題的測試或重現步驟，附上寫好的腳本

---

改寫自 pstack 的 `blast-radius` skill（Lauren Tan，MIT 授權，見 `../LICENSE-pstack`）。
