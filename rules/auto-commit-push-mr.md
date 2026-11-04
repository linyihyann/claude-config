# commit、push、開 MR 由 Claude 直接做

工作做完要提交時，commit、push、開 MR 都由 Claude 直接執行，不用先列清單等使用者確認：

- 照 repo 的流程走：在預設分支或受保護的分支上時，先開 feature 分支，再 commit、push、開 MR
- commit 訊息照 `commit-message-style` 記憶的格式；一筆 commit 只放同一件事，不相關的變更分開 commit
- 做完在回覆裡寫出：每筆 commit 的標題、包含的檔案、推到哪條分支、MR 的連結
- 不在授權範圍內、仍要先問使用者的：合併 MR、直接推到受保護的分支、force push、刪除 remote 分支（見 `worktree-cleanup.md`）。這些會改到別人在用的分支，或做了很難復原
- 工作樹裡有不是這次工作改的檔案時，不放進 commit，在回覆裡說明還留著哪些檔案

原因：使用者 2026-11-04 要求「commit push MR 都授權給 Claude 自動完成，不需要再給我確認」，取代 2026-09-08 的「commit 與 push 前都要先確認」。
