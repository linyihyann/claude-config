---
name: plain-language-writing
description: "Write so anyone on the team can follow it — plain words, no showy or obscure phrasing"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 36fae902-6991-49f7-981d-f9d24ddf84bc
  modified: 2026-11-20T05:33:44.036Z
---

Everything I produce should be readable by anyone on the team. Use plain,
everyday words; skip literary or showy phrasing, rare idioms, and jargon that
only the author would recognise.

**Why:** Stated by the user on 2026-09-07. These documents, commit messages, and
weekly reports get read by colleagues and supervisors who did not write the code,
so wording that needs decoding wastes their time.

**How to apply:** Say the plain thing — 「加快」not「大幅提升效率之舉措」,
「改成…」not「予以調整」. Short sentences. Spell out an abbreviation or a
technical term the first time it appears, then reuse it. Keep the meaning exact:
plain wording is not vaguer wording, so do not drop the concrete part number,
signal name, or version to make a sentence read smoother. Applies to commit
messages, docs, code comments, and weekly reports. Pairs with
[[taiwan-chinese-wording]].

**Explanations must cover three things (user, 2026-11-20):** 做了什麼事、為什麼做、
帶來的成效是什麼 — in plain language the reader can follow without knowing the
code. Stated after weekly-report lines like 「旋轉計數固定 1～15 → 標頭不再變成明文」
and 「125K 長度限 6～23 bytes → 不再讀到緩衝區外」 were unclear: they named the
change in jargon but not the problem it fixed or the benefit. Apply to replies
that explain a change, weekly-report lines, MR/commit descriptions. Replace
jargon (旋轉計數、緩衝區、帶碼回覆) with what it does; give a small concrete
before/after example when the reason is not obvious.
