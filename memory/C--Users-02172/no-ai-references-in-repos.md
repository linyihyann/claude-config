---
name: no-ai-references-in-repos
description: "Never write AI/assistant references into commits, code, or docs in Louis's repos"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 7ce4306d-2aee-40f8-baa0-db898b9a91ba
  modified: 2026-08-31T07:50:22.544Z
---

Nothing that identifies an AI assistant may appear in these repos — not in commit
messages, code comments, documentation, filenames, or PR descriptions. No
"Claude", "Anthropic", "Co-Authored-By" trailers, "Generated with" lines, or 🤖.

**Why:** These are work repos on the company GitLab (10.10.2.6) under the user's
own name. On 2026-08-31 they had all such references scrubbed from the full
history of three repos and force-pushed, which is a costly operation to repeat.

**How to apply:** `~/.claude/settings.json` sets `attribution.commit`/`pr` to ""
and `sessionUrl: false`, which handles the automatic trailers only. Prose I write
is not covered — when naming a tool in a doc, describe it neutrally ("使用者層級
發行工具") or use a placeholder path rather than the product name. The per-project
dev guide is `DEVELOPMENT.md` (renamed from the tool-branded default); refer to
it by that name. See [[gitlab-protected-branches]].

⚠️ **The trap is hand-writing it.** Later on 2026-08-31 — the same day as the
scrub above — a run of commits went out with `Co-Authored-By: Claude ...` typed
into the `git commit -m`/`-F` body. The settings could not stop that, because the
setting suppresses the trailer Claude Code appends, not text inside the message.
Before every commit, check the message body itself. Same for MR descriptions
written through the API.
