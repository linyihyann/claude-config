---
name: feedback-no-manual-paragraph-wrap
description: never manually hard-wrap a paragraph/sentence across multiple physical lines in generated markdown — write each paragraph as one continuous line
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 2397f989-e2dc-47f9-9aae-01e3d624eabe
  modified: 2026-07-23T08:34:21.781Z
---

When writing markdown content (prose paragraphs, list items, blockquote lines), never manually break
a single sentence/paragraph across multiple physical source lines (e.g. wrapping every ~40-50
characters for readability in the raw file). Write each logical paragraph as **one continuous line**,
however long, and let the destination renderer word-wrap it for display.

**Why**: all the `docs/*_notion.md` files ([[reference-issue-tracking-docs]]) were originally written
with manual mid-sentence line breaks. VSCode/GitHub's markdown renderer collapses those soft line
breaks back into one paragraph, so it looked fine there — but Notion (and other tools that don't merge
soft breaks) rendered every wrapped line as its own paragraph, chopping sentences at arbitrary points.
Had to write a script to rejoin ~180+ wrapped lines across 8 files after the fact. This was flagged
explicitly as a recurring problem not to repeat.

**How to apply**:
- Applies to all generated `.md` files, not just the notion-format ones — the failure mode (breaks
  looking fine in one renderer, broken in another) isn't specific to Notion.
- Mermaid code blocks, fenced code blocks, and table rows are unaffected — those already require
  one-line-per-row/line and should stay as-is.
- If rejoining an existing file that already has this problem, preserve structure carefully: don't
  touch code fences/mermaid blocks/tables/headers, and use appropriate spacing at CJK/Latin boundaries
  (space between Chinese text and adjacent Latin/code/digits — "pangu spacing" — but no space next to
  Chinese punctuation or between two Han characters).
