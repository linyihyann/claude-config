---
name: misra-c-compliance-required
description: "Any C code written for Louis's firmware repos must satisfy MISRA C:2012 before it is offered as done"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 73901679-cd92-4f26-a644-78317d02a1a2
  modified: 2026-09-10T08:44:48.703Z
---

產出的 C 程式碼一律要符合 MISRA C:2012。寫完就要自己跑過 `python tools/ci/checks.py lint --misra`，通過了才算完成，不要推上去讓 CI 告訴你。

**Why:** 這些韌體 repo 的 `cppcheck:misra` 是**阻擋性**閘門（有 baseline 當棘輪，不是 allow_failure）。一筆新違規就會讓整條 pipeline 紅掉，而 `release:version` 排在最後，於是連帶整個發版流程都不會跑。2026-09-10 就這樣連續浪費了兩趟 pipeline：先是 `FW_VERSION_STRING` 少了標頭宣告（8.4），改成未指定大小的 `extern` 之後又變成 8.11。

**How to apply:** 新增有外部連結的物件時，同時在標頭加**明寫大小**的 `extern` 宣告（8.4 要有相容宣告、8.11 要有明確大小，兩條要一起滿足）。推之前在本機跑 `checks.py lint --misra`，確認「New findings that are not in the baseline」是空的。相關：[[confirm-before-commit-push]]、[[this-machine-is-d182]]。
