---
name: feedback-no-ai-attribution-in-commits
description: Never add Co-Authored-By Claude or any AI-related wording to git commit messages
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 51fb0430-7b64-4fee-aaf7-12a5a95ca8f8
  modified: 2026-07-31T06:25:45.027Z
---

Git commit messages must never contain `Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>` or any other AI/Claude-related attribution or wording — not in the subject, body, or trailer.

**Why:** User explicitly told me (2026-07-31) this must not appear in commits, no exception given. Applies even though the default Claude Code commit workflow normally appends this trailer.

**How to apply:** When composing any `git commit -m` message in this user's repos (confirmed so far: `94A010_BUS_77G` and the new `Controller_CMC_DH_EJS` / Cubtek_CMC repo, but treat as a general rule for all this user's repos unless told otherwise), omit the Co-Authored-By trailer and any other AI mention entirely — just the plain commit message. If a commit was already made with this trailer before the rule was known, flag it to the user and ask whether they want it amended/rewritten (amending an already-pushed commit needs a force-push, which is a destructive shared-history operation — confirm before doing it, don't do it silently).
