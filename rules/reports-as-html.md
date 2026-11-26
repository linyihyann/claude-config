# 報告用 HTML 產出

給使用者看的一次性報告（架構檢視、分析結果、調查結論、方案比較、審查摘要）一律做成 HTML 檔：

- 寫成單一、自帶樣式的 `.html`（可以用 Tailwind、Mermaid 的 CDN），放在 scratchpad 目錄；沒有 scratchpad 時放 `%TEMP%`。檔名帶日期與主題，例如 `architecture-review-20261126-lora.html`，每次產出新的一份
- 寫完用 `Start-Process <路徑>` 開啟，回覆裡寫出完整的絕對路徑
- 回覆只寫重點摘要與要使用者決定的事，細節放在報告裡，不在回覆重貼一次
- 報告的圖：Mermaid 照 `mermaid-colors.md` 指定顏色；判斷、流程、設備之間的往來要配圖，照 `docs-flowcharts.md`
- 數值與結論寫出依據（`design-basis.md`），建議寫出原因（`explain-recommendations.md`），用台灣繁體中文（`reply-in-chinese.md`），不用第一人稱（`no-first-person.md`）
- 報告不放進 repo、不 commit。要留在 repo 的文件（`docs/` 底下的分析、設計、規格、說明）仍用 `.md`，照 `docs-flowcharts.md`、`docs-humanizer.md` 寫
- 不適用：交接文件、memory、skills、rules、references（寫給 Claude 讀，照原本的格式）；幾句話就能回答的問題，直接在回覆裡答

原因：使用者 2026-11-26 看完 LoRa 防碰撞的架構檢視 HTML 報告後要求「以後產出報告都用 html 方式」。範圍限定在一次性的報告：repo 的 `docs/*.md` 有 GitLab 預覽與版本紀錄，改成 HTML 會失去這兩項；寫給 Claude 讀的檔案用 HTML 只會多出標記，讀起來更費 token。
