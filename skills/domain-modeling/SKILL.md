---
name: domain-modeling
description: 建立並磨清楚專案的領域模型：術語寫進 GLOSSARY.md、決定寫成 ADR（docs/adr/）。Use when discussing project terminology, writing or editing GLOSSARY.md, or recording or editing an ADR. 只讀 GLOSSARY.md 查用詞不算，要改模型才用這個 skill。
---

領域模型有兩份文件，都放在 repo 裡、寫給團隊看：

- `GLOSSARY.md`（repo 根目錄）：每個概念只用一個名稱。格式見 [GLOSSARY-FORMAT.md](GLOSSARY-FORMAT.md)
- `docs/adr/NNNN-中文標題.md`：難以反悔的決定與原因。格式見 [ADR-FORMAT.md](ADR-FORMAT.md)

兩份都是第一次需要時才建立：第一個術語確定時才建 `GLOSSARY.md`，第一篇 ADR 才建 `docs/adr/`。

## 討論中

- **對照術語表**：使用者用的詞和 `GLOSSARY.md` 的定義衝突時，當下指出
- **磨清楚含糊的詞**：一個詞指好幾件事、或一件事有好幾個名稱時，提出一個正式名稱
- **用具體情境測試**：自己想出邊界情境（斷電、舊版設備、三桿模式），檢查概念之間的關係說不說得通
- **對照程式碼**：使用者描述的行為和程式碼不一致時，指出來

## 什麼時候寫 ADR

三項都成立才寫，少一項就不寫：

1. **難以反悔**：之後改主意的代價大
2. **沒有背景會意外**：之後讀程式的人會問「為什麼這樣做」
3. **真的有取捨**：有其他做法可選，為了具體的理由選了這個

符合的例子：架構的形狀、設備之間的介面與封包格式、刻意不做的範圍（明確的「不做」也算）、刻意偏離直覺做法的地方、程式碼裡看不出來的限制、不明顯的被否決方案。少提，不是每個決定都是 ADR。

## 寫入

- 在 `grill-with-docs` 裡：術語與 ADR 草稿累積到追問結束，在 `grilling` 最後的「決定了、但文件還沒寫的事項」一起列出，使用者確認後才寫入。原因：寫進 repo 要走 MR，討論中途推翻的話要回頭改
- 使用者直接要求寫 ADR 或改術語表時，直接寫
- 寫在自己開的 worktree，不在主工作樹寫；commit、MR 照 `auto-commit-push-mr.md`
- 寫入前先載入 `humanizer-zh-tw` 潤飾；ADR 的內容在說明流程、判斷或設備之間的往來時，照 `docs-flowcharts.md` 配圖，否則不用加圖
- ADR 寫出決定的依據（`design-basis.md`）；找不到依據的寫明是推測

## 跨 repo

一個 repo 對應一種設備，只放一份根目錄的 `GLOSSARY.md`。

跨設備的決定與共用術語（BASE、桿、slot、封包格式），寫在定義那個介面的 repo（例如 LoRa 協定在 controller）。其他 repo 的 ADR 或術語表只寫一句加連結，不重寫內容。
