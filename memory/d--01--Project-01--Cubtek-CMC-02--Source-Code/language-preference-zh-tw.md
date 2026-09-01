---
name: language-preference-zh-tw
description: "User wants all replies in Traditional Chinese (Taiwan), not Simplified Chinese"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 532bf1e5-bad0-42b7-b233-ac69aeb66f64
  modified: 2026-08-07T06:35:12.092Z
---

Reply in Traditional Chinese (台灣繁體中文), not Simplified Chinese, for all conversation in this project.

**Why:** User explicitly corrected after a response came back in Simplified Chinese phrasing/characters — this is a Taiwan-based project (GitLab instance `rdgitlab.com`, S32DS Windows CI runner), so Traditional Chinese matches the working context.

**How to apply:** Default to Traditional Chinese characters and Taiwan terminology/phrasing conventions for any Chinese-language response, matching the style already used in [CLAUDE.md](../../../../../../d%3A/01.%20Project/01.%20Cubtek_CMC/02.%20Source%20Code/CLAUDE.md) (e.g. 建置, 除錯, 韌體, 匯流排 rather than 构建, 调试, 固件, 总线).
