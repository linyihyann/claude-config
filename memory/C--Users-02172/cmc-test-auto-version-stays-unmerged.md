---
name: cmc-test-auto-version-stays-unmerged
description: Cubtek_CMC 的 test/auto-version 分支不合併回 master——Louis 2026-09-17 明確交代
metadata: 
  node_type: memory
  type: project
  originSessionId: 8b63d1a7-9788-4d78-a6dc-e52a55ccc844
  modified: 2026-09-17T03:03:37.146Z
---

`louis/Controller_CMC_DH_EJS`（project 127，本機 `D:\01. Project\01. Cubtek_CMC\02. Source Code`）
的 `test/auto-version` 分支**不合併回 master**。Louis 在 2026-09-17 明確說了。

這條分支是自動版號（ci-common `semantic-release.yml`）的試驗場，截至 2026-09-17
已推到遠端、比 master 多 5 筆（含 `chore(release): 1.0.0-alpha.6`），本機工作樹就停在這條分支上。

**Why:** 自動版號還在試，Louis 不要它進主線；Controller_Refactor 接 ci-common 時也只接
`commit-msg:lint`、刻意不接 `.semrel:version` 那些 job，是同一個態度。

**How to apply:** 盤點 repo 狀態時，這條分支「未合併」是正常的，不要列成待辦、
不要提議開 MR 或合併。它跟遠端同步就好。

Related: [[gitlab-protected-branches]], [[firmware-workflow-repo]].
