---
name: feedback-language
description: "User wants all responses in Traditional Chinese (Taiwan), not English"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 600fe271-20bf-431d-9a42-e5b68c0b1b47
  modified: 2026-07-31T07:28:36.830Z
---

Always reply in 台灣繁體中文 (Taiwan Traditional Chinese), not English — this applies to all conversational responses, not just code comments or docs. This must hold for **every** reply in the session, not just the first one after the instruction is given — I drifted back into English at least three times (2026-07-27, 2026-07-28, and again 2026-07-29, every time after a long stretch of tool-heavy work such as writing large docs or fixing a bug) and the user had to repeat the instruction verbatim each time. This is a recurring failure mode specifically triggered by long tool-call-heavy stretches, not a one-time setup step — treat it as a standing constraint checked on literally every turn, especially the turn immediately after a long silent tool-use sequence.

**Why:** User explicitly instructed this on 2026-07-22: "以後回覆都用台灣繁體中文" (from now on, always reply in Taiwan Traditional Chinese), then repeated it on 2026-07-27 ("回覆都要用台灣繁體中文"), again on 2026-07-28 with the identical phrasing after I answered a Mermaid-parse-error fix entirely in English, and once more on 2026-07-29 ("回覆的內容都要以台灣繁體中文") right after a long session producing telematic.c's notion/flowchart/issues/architecture docs where all my status-update text had been in English.

**How to apply:** Default to Traditional Chinese (Taiwan wording/terminology, not Mainland/Simplified conventions) for all user-facing text in this project — explanations, status updates, summaries, questions. This matches the existing convention already used throughout the project's own docs (CLAUDE.md, docs/*.md are all Traditional Chinese), so it's consistent with how the codebase's own documentation is written. Code identifiers and existing file content should still follow whatever language convention the surrounding code/file already uses.

**Git commit messages must also be written in Traditional Chinese** (explicit correction from the user on 2026-07-31, in the Cubtek_CMC / `Controller_CMC_DH_EJS` repo — "commit也要用台灣繁體中文"). This overrides an earlier assumption in this same memory that commit messages could stay in whatever language the surrounding repo history used; that assumption was wrong. Apply to any repo for this user going forward unless told otherwise. Code identifiers, function/variable names, and file paths referenced inside the commit message stay as-is (don't translate those), but the descriptive prose (subject + body) should be Traditional Chinese.
