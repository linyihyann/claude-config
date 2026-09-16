---
name: claude-config-repo-is-junctioned
description: ~/.claude/skills and most project memory dirs are junctions into D:\claude-config — editing them edits a git repo
metadata: 
  node_type: memory
  type: project
  originSessionId: c9a074fa-b5b5-4f8b-a8e2-63d18ed91908
  modified: 2026-09-16T05:19:25.183Z
---

`D:\claude-config` (GitLab `louis/claude-config`, shared with machine N442 — same path on
both) is mounted into `~/.claude` as **junctions**, set up 2026-09-01:

- `~/.claude/skills` → `claude-config/skills`
- `~/.claude/projects/<slug>/memory` → `claude-config/memory/<slug>` (5 slugs)

`settings.json` is a **copy**, not a link — changing it means copying back to the repo by
hand, and `install.ps1` overwrites the local one from the repo.

**Why:** writing a skill or a memory in one of those directories is a working-tree change
in a git repo that gets pushed to a machine that is not this one.

**How to apply:** before `git add -A` in that repo (the README's own daily workflow says
exactly that), check `git status` for machine-local files. `.gitignore` covers the secrets
(`gitlab-api-token.md`, `keys/`, `*.pem`), but **not** notes that are only true of D182 —
`this-machine-toolchain-layout.md` is untracked there for that reason and should stay
untracked. New project memory only reaches the other machine after `install.ps1` runs
there to junction the new slug.

The `C--Users-02172` home-directory memory (this one included) **is also a junction**
since 2026-09-15 (commit db259ab "feat(memory): 加入 home 目錄的通用規則 memory"). Only
MEMORY.md and the four general-rule files are tracked; the D182-specific notes
(glab, ssh, clang-format, this file…) sit untracked in the working tree — decide per file
whether it should reach N442 before `git add`. Verified with `fsutil reparsepoint query`
on 2026-09-16.

**Not every project slug is linked.** As of 2026-09-07 there are 7 slugs under
`~/.claude/projects` but only 5 junctions. `d--01--Project-00--Mario-01--Source-Code-94A010-BUS-77G`
holds 18 memory files (written Jul–Aug 2026, before the junctions were set up) in a plain
local directory, so none of them reach N442. Linking it means moving the directory into
`claude-config/memory/` and re-running `install.ps1` on both machines — the user's call,
not an automatic fix.

Junctions store an **absolute** target, so moving the repo breaks all of them silently.
Re-run `install.ps1` after any move — it detects the stale links, removes them, and
relinks without making another backup.

Related: [[gitlab-access-over-ssh-on-d182]], [[no-ai-references-in-repos]].
