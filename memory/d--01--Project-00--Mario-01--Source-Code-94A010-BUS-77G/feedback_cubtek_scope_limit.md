---
name: feedback-cubtek-scope-limit
description: "In the Cubtek_CMC project tree, only read/write inside \"02. Source Code\" — never touch sibling folders/files"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 51fb0430-7b64-4fee-aaf7-12a5a95ca8f8
  modified: 2026-07-31T07:39:12.980Z
---

Under `d:\01. Project\01. Cubtek_CMC\`, only read or write files inside `02. Source Code\` (the `Controller_CMC_DH_EJS` git repo root). Never browse into or modify the sibling items at that level: `01. 94G008_中華車\`, `DH_EJS\`, `94G008_CMC_77G.zip`, `為昇科77G雷達控制器code修改說明.txt`.

**Why:** User explicitly scoped this on 2026-07-31 after I asked for clarification — confirmed the concern is exactly that I shouldn't wander into those sibling items while working on the Cubtek_CMC firmware.

**How to apply:** Treat `02. Source Code\` as the effective project boundary for this customer folder, same way `94A010_BUS_77G\` and `S32DS_VS_94G002_bootloader\` are separate self-contained project roots. Don't Glob/Grep/Read outside it here even for "just checking" — if something outside is genuinely relevant, ask first rather than reading it unprompted.
