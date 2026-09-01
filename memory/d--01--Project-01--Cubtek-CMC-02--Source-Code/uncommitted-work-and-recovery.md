---
name: uncommitted-work-and-recovery
description: "This tree carries days of uncommitted work; never `git checkout --` a file, and mutate-* temp dirs are the recovery path if you do"
metadata: 
  node_type: memory
  type: project
  originSessionId: d2fec99b-7c11-451e-a22f-c97a0a1e5375
  modified: 2026-08-13T04:52:35.301Z
---

The working tree here routinely carries a whole batch of finished-but-uncommitted
work across sessions (e.g. on 2026-08-13 it held the §2-5/§2-6 test batch: a new
test file, harness changes, and three new mutants, none of it committed).

**Why:** `git checkout -- <file>` therefore destroys real work, not "local noise".
It cost the three §2-5 mutants once in this project already.

**How to apply:** never restore a file with `git checkout --` / `git restore`
without checking `git status` first — snapshot to the scratchpad instead. If it
already happened, `mutate.py` leaves full copies of the tree under
`%TEMP%\mutate-*` (one per worker thread, made when the run starts, and not
cleaned up on interruption): `diff` the newest one against HEAD to recover the
uncommitted version. That is how the lost mutants were restored.

Related: [[check-docs-after-changes]]
