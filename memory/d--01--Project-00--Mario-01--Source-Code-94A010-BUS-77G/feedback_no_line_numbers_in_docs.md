---
name: feedback-no-line-numbers-in-docs
description: "don't include source line numbers when generating docs/notion-style content for the user"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 2397f989-e2dc-47f9-9aae-01e3d624eabe
  modified: 2026-07-23T07:44:34.886Z
---

Do not embed specific code line numbers (e.g. "第 101 行", "131~195 行") in generated documentation,
flowcharts, or other written content — describe locations by function/section name instead.

**Why:** user explicitly asked to stop after seeing line numbers throughout
[[main_flowchart_notion.md]]/[[main_notion.md]]-style docs. Line numbers drift out of sync as the
file is edited, so they rot faster than named references.

**How to apply:** applies to all `docs/*_notion.md` / `*_flowchart_notion.md` style deliverables
([[reference_issue_tracking_docs]]) and any other generated write-up — refer to functions, structs,
or `#if` blocks by name, not by line range. If precise location is genuinely needed, prefer relative
phrasing ("later in the same function", "right after X") over a hardcoded line number.
