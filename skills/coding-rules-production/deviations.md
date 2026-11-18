# 偏離規則要登記

需要違反這份規則或採用的 MISRA 規則時，寫出偏離的範圍和理由：

- 只有一處：上一行加 `// cppcheck-suppress <規則 ID>`，同一行寫理由（例如 `// cppcheck-suppress misra-c2012-11.4 ; 存取 FLASH 控制暫存器，位址依參考手冊 §<章節>`）
- 用在整個專案或目錄（例如 HAL 層存取暫存器要用 MISRA 11.4）：登記在 `.coding-rules.json` 的 `deviations`，每筆寫 `id`（`DEV-01`、`DEV-02`……依序編號，不重複使用）、`rule`（規則 ID 或本 skill 的章節）、`scope`（glob 或「全專案」）、`reason`；就地抑制時只寫編號（`// cppcheck-suppress misra-c2012-11.4 ; DEV-02`）
- 不再適用的偏離加 `"retired": "<YYYY-MM-DD> 原因"`，不刪除，編號才不會被重複使用
- 理由要有依據（手冊章節、規格、已決定的事項）；「比較方便」不算理由

原因：只有抑制、沒有理由時，分不出是刻意的還是偷懶；整個目錄用的偏離每處重寫理由，改的時候會漏改。
