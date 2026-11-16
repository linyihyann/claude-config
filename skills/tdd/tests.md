# 好的測試與壞的測試（C／Unity）

## 好的：透過公開介面驗證行為

```c
void test_parser_rejects_frame_with_bad_crc(void)
{
    REQUIREMENT("§4.2: CRC 不符的訊框丟棄");
    /* 依據：協定文件 §4.2 範例訊框，最後一個 byte 改壞 */
    const uint8_t frame[] = {0x7E, 0x71, 0x02, 0x10, 0x20, 0xAB, 0x00};

    TEST_ASSERT_EQUAL(PARSE_BAD_CRC, PROTO_parse(frame, sizeof(frame)));
}
```

- 只呼叫 `.h` 宣告的函式
- 一個測試只驗證一個行為，名稱寫出情境和預期結果
- 內部重寫後仍然成立

## 壞的：綁實作

```c
/* 壞：檢查模組內部的 static 變數（靠 #include "proto.c" 或測試用的 getter 才看得到） */
TEST_ASSERT_EQUAL(STATE_WAIT_LEN, s_parser_state);

/* 壞：用 FFF 檢查同一層的邏輯函式被呼叫幾次 */
TEST_ASSERT_EQUAL(1, crc16_calc_fake.call_count);
```

改成從公開介面觀察結果：送下一個 byte 後回傳什麼、回應封包的內容。

## 壞的：套套邏輯

```c
/* 壞：預期值用和程式相同的函式算，CRC 算法寫錯也會通過 */
uint16_t expected = CRC16_calc(payload, sizeof(payload));
TEST_ASSERT_EQUAL_HEX16(expected, PROTO_frame_crc(frame));

/* 好：預期值是規格給的數值 */
TEST_ASSERT_EQUAL_HEX16(0x29B1, CRC16_calc(check_input, sizeof(check_input))); /* CRC-16/CCITT-FALSE 對 "123456789" 的檢查值 */
```
