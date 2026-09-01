---
name: check-docs-after-changes
description: "Always check whether this repo's docs need updating after a change — several of them hardcode measurements that have gone stale repeatedly"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: cf13753d-83a5-4867-bc00-c9c24089ceb0
  modified: 2026-08-11T06:46:56.229Z
---

After any change here, check whether the documentation needs updating, and say what you
found — do not wait to be asked. Asked for on 2026-08-11 after a doc sweep turned up four
stale spots, one of which was the repo's front door claiming the project had no tests.

**Why:** six markdown files hardcode facts that a code change invalidates — test counts,
assertion counts, mutant counts, coverage percentages, module lists, CI stage lists. They
go stale silently: nothing builds them, no gate checks them, and a wrong number reads
exactly like a right one. The test count alone has gone stale three separate times. The
worst case is not a wrong number but a wrong claim: `README.md` still said
「本專案沒有單元測試框架」long after `tools/test` existed, so the first thing a newcomer
read about the project was false.

**How to apply:** after the code work is done, grep the `*.md` files for numbers and lists
the change touched (`個測試`, `個 mutant`, `個模組`, coverage `%`, `FW_MODULES` module
names, CI stage names), and fix what moved. The six that carry this kind of content:

| file | carries |
|---|---|
| `README.md` | front door: what the project is, whether it has tests, CI stages, directory tree |
| `CLAUDE.md` | module counts, workflow, gates |
| `tools/test/README.md` | which modules are real vs faked, what is covered |
| `S32DS_VS_94G002_1u03/docs/test-coverage.md` | dated coverage snapshot, per-module table |
| `S32DS_VS_94G002_1u03/docs/requirement-traceability.md` | dated requirement↔test table |
| `S32DS_VS_94G002_1u03/docs/ci-pipeline.md` | gates, job matrix, module and test-file lists |

Two rules learned from doing it:

- **Prefer pointing at the real source over writing a fresh hardcoded number** — `make -C
  tools/test list`, `FW_MODULES`, `cppcheck_baseline.json`. A number that regenerates
  itself cannot go stale.
- **`test-coverage.md` and `requirement-traceability.md` are the exception**: they are
  deliberately dated measurement snapshots, so re-measure them (the reproduce section at
  the bottom of each) rather than patching a figure by hand. Both carry their own warning
  saying so.

Related: [[language-preference-zh-tw]] — these docs are all written in 台灣繁體中文.
