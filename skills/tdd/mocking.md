# 假函式（FFF）用在哪裡

只假 **HAL 層**（`.coding-rules.json` 的 `hal_dirs`）對外的函式，以及系統邊界：

- 暫存器、廠商 SDK（STM32 HAL／LL、S32K SDK）
- flash／EEPROM 的寫入與抹除（也用來模擬寫到一半斷電）
- 時間（tick、延遲）、亂數
- 無線電、UART 這類通訊介面

同一層的邏輯模組（協定解析、狀態機、CRC）連結真的 `.c`，不做假函式。

## 假的 HAL 層用來做什麼

- 控制輸入：設定 `xxx_fake.return_val`、`custom_fake`，讓 HAL 層回傳錯誤、逾時、收到特定封包
- 觀察輸出：檢查送到 HAL 層的內容（`xxx_fake.arg1_history`），例如送出的封包 byte，這是對外的行為

```c
/* 讓 flash 寫入失敗，驗證上層回報錯誤 */
HAL_FLASH_Program_fake.return_val = HAL_ERROR;
TEST_ASSERT_EQUAL(BANK_ERR_WRITE, BANK_commit(&image));
```

邏輯層要能接上假的 HAL 層，前提是它不直接碰硬體（`coding-rules-production`「碰硬體的程式只放 HAL 層」）。做不到時回報是哪段程式直接碰了硬體。
