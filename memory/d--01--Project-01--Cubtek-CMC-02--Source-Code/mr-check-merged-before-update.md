---
name: mr-check-merged-before-update
description: 推新 commit 或改 MR 說明之前，先用 API 查那個 MR 是不是已經合併；使用者常在 CI 綠了之後馬上合併，已合併的 MR 要另開新的
metadata:
  node_type: memory
  type: feedback
  originSessionId: 10e90ef4-3447-478d-bbe0-cdfc3e274e69
  modified: 2026-10-14T03:43:24.662Z
---

推新的 commit 到有 MR 的分支、或要更新 MR 說明之前，**先查 MR 的 `state`**（`GET /projects/127/merge_requests/:iid`）。
已經 `merged` 的話，新的 commit 不會進那個 MR：另開一個新的 MR，舊 MR 的說明保持合併當時的內容，不要改。

**Why:** 2026-10-14 !47 在 CI #721 通過後就被使用者合併（034771f，head 是 ce1d0a6）。我沒查狀態就推了
9f7e4e3／6e72b6c，還把它們寫進 !47 的說明，等於讓已合併的 MR 宣稱含有沒合併的 commit；之後還原 !47 說明、
另開 !48 才更正。這個分支（feat/bsw-switch-and-lamp）是一輪一輪合併的（!45、!46、!47），合併後分支會留著繼續用。

**How to apply:** 跟使用者說「可以合併了」之後，下一次推送前一定先查；開新 MR 時說明只寫還沒合併的 commit
（`git log origin/master..HEAD`），並註明跟前一個 MR 的關係（例如版號沿用、哪一版不含這個修正）。
