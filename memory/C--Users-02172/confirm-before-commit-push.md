---
name: confirm-before-commit-push
description: commit 與 push 前都要先列出訊息與檔案清單等使用者確認，不可自行執行
metadata: 
  node_type: memory
  type: feedback
  originSessionId: eab5549a-7fd4-413f-9af5-3a84fd10c52f
  modified: 2026-09-08T06:55:16.759Z
---

**commit 與 push 都要先問過，不可以自己做完。** 即使使用者說了「commit & push」「都推上去」這類話，仍然要先把要提交的內容列出來等他點頭。

列出的內容：
- 每一筆 commit 的完整訊息（標題 + 條列內文），格式見 [[commit-message-style]]
- 每一筆各自包含哪些檔案，新增／修改要標明
- 會推到哪個 remote 的哪條分支

**Why:** 使用者 2026-09-08 在四個 repo 被直接 commit + push 之後指出這件事該先確認。他要看的是「這些訊息與分組對不對」，而那個判斷只有在物件還沒建立前做才便宜 —— 訊息一旦推上去，改它就是 force push 或再一筆 commit。

**How to apply:**
- 寫好檔案後停下來，把上面三項列出來，等使用者回覆再執行
- commit 與 push 分成兩個確認點，不要合併成一次
- 推到受保護分支之前另外提醒（他們的 repo 走 feature branch + MR）
- 「先幫我把改動做完」不等於授權提交；授權要針對那一批具體內容
