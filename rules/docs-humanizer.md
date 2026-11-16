# 文件寫入前先用 humanizer-zh-tw 潤飾

寫或改給人看的文件（分析、設計、規格、說明、README、發行說明這類 `.md`）時：

- 寫入前先載入個人 skill `humanizer-zh-tw`，照它的規則潤飾要寫進文件的文字，再用 Edit／Write 寫入
- 只改一小段時，也照它檢查改到的段落；沒有問題的段落不強改
- 潤飾時保留事實、數值、程式碼、檔名、Mermaid 圖與流程圖的內容；`humanizer-zh-tw` 的保護規則和 `docs-flowcharts.md`、`design-basis.md` 衝突時，以保留資訊為優先
- 不算文件、不用載入的：寫給 Claude 讀的檔案，也就是 `D:\handoff\` 的交接文件、memory、skills、rules、references、`CLAUDE.md`、`AGENTS.md`、`SKILL.md`
- PreToolUse hook（`skills/coding-rules/hooks/require_coding_rules.py`）在 Edit／Write 給人看的 `.md` 之前，檢查這次對話有沒有載入 `humanizer-zh-tw`，沒有就擋下；hook 只看得到有沒有載入，有沒有照著潤飾靠這條規則

原因：使用者 2026-11-16 要求「以後製作文件都要跑 humanizer-zh-tw，加到 hook」，範圍選「給人看的 .md」：交接文件和規則是寫給 Claude 的，潤飾成給人讀的語氣可能拿掉 Claude 接手需要的細節。
