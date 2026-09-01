---
name: no-claude-coauthor-trailer
description: Never put the Co-Authored-By Claude trailer in commit messages in this repo
metadata: 
  node_type: memory
  type: feedback
  originSessionId: dccf2515-8a00-4979-8359-52ee77ba80de
  modified: 2026-08-07T06:00:52.985Z
---

Do not end commit messages with `Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>`
in this repository, even though the default instructions ask for it. Write the message
and stop at the last content line.

**Why:** GitLab surfaces the commit message in the pipeline/MR views, and the user does
not want the trailer showing up there. Stated 2026-08-07 after 23 commits had already
accumulated it.

**How to apply:** Omit the trailer from every `git commit` in this repo. If the user later
asks to purge the existing ones, note that 20 of the 23 are already on `master` and pushed,
so removing those means rewriting shared history and force-pushing the default branch —
present that as a separate decision from the going-forward change. See
[[gitlab-runner-tls-blocked]] for how this repo reaches its GitLab.
