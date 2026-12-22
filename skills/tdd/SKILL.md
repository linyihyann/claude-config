---
name: tdd
description: Test-driven development（先寫測試、紅綠循環）：寫出值得留下的主機端測試。Use when writing tests test-first, fixing a bug with a reproducing test, or the user mentions TDD、red-green、先寫測試.
---

# Test-Driven Development

TDD 是 red → green 循環。這份是寫測試時的參考：好的測試長什麼樣、寫在哪裡、要避開哪些寫法。每個循環都適用。

## 好的測試

測試透過公開介面（`.h` 宣告的函式）驗證行為，不碰內部實作。內部整個改寫，測試仍然成立。測試名稱讀起來像規格：`test_reply_drops_frame_shorter_than_header` 說出情境和預期結果。

範例見 [tests.md](tests.md)；假函式（FFF）用在哪裡見 [mocking.md](mocking.md)。

## Seam：測試寫在哪裡

**seam** 是測試觀察行為的公開邊界。測試只寫在 seam 上。

- 主對話交派時會寫出要測的介面；就在那個介面寫測試
- 介面沒寫清楚、或要測的行為從公開函式觀察不到時，停下來回報缺什麼，不自己挑內部函式來測
- 介面本身的形狀有疑問（模組多深、seam 放哪裡）時，用 Skill 載入 `codebase-design` 取得用語

## 預期值的依據

預期值來自獨立的依據：規格、協定定義、手冊的數值、手算的例子（依 `rules/design-basis.md`）。測試第一行用 `REQUIREMENT("§<章節>: <說明>")` 寫出依據。依據不清楚時回報缺什麼，不從實作推出預期值。

## 要避開的寫法

- **綁實作**：讀模組的 `static` 變數、測 `static` 函式、用 FFF 檢查同一層邏輯模組的內部呼叫次數與順序。判斷方式：行為沒變、只是重構，測試就壞了
- **套套邏輯**：預期值用和程式相同的算法算出來（同一支 CRC 函式算預期的 CRC），測試永遠和程式一致，抓不到錯
- **水平切片**：先寫完全部測試再寫程式。改成**垂直切片**：一個測試 → 一段實作 → 下一個，每個測試是一顆 **tracer bullet**，依上一輪學到的調整。由 `fw-test-writer` 寫時，一片是一個 issue 的一組測試：整組看到紅就交給綠，下一個 issue 的測試等這一片綠了再寫

## 循環的規則

- **先紅再綠**：先看到測試因為功能還沒做而失敗，才寫程式
- **一次一片**：一個 seam、一個測試、一段最小的實作（`fw-test-writer` 的一片見上面「水平切片」）
- **重構不在循環裡**：留給審查（`fw-review`）
