---
name: feedback-design-doc-split-files
description: "when asked to produce \"程式細部設計\" (detailed design), always output two separate Notion-format files - design content and flowcharts; content file gets AT MOST ONE diagram total, full stop"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 9c4498a1-82e7-4b7c-b99d-52189185aad8
  modified: 2026-07-28T07:27:35.697Z
---

When the user says "產生程式細部設計"（generate detailed design）for a module, always produce **two independent files**, both in Notion markdown format:

1. `docs/<module>_notion.md` — the detailed design content: **prose/text explanation + tables only**. **At most ONE mermaid diagram in the entire file**, placed near the top, showing the module's top-level call fan-out / how it fits the scheduler — never per-branch/per-if detail, and never more than one even if each additional diagram is individually "macro-level" for its own subsystem. Ends with a "觀察重點" (observations) section, see [[feedback_no_line_numbers_in_docs]].
2. `docs/<module>_flowchart_notion.md` — the flowcharts only: exhaustive per-function mermaid flowcharts covering every branch/condition/static-variable transition, plus an appendix-style "函式呼叫關係總表" diagram at the end. Should open with a one-line pointer back to the `_notion.md` file (see `main_flowchart_notion.md`/`alert_flowchart_notion.md` for the established header style: "本檔案是 [xxx_notion.md] 的細部流程圖版本").

**Why:** user corrected this three times. 2026-07-24, first: I produced a single combined `diagnostic_notion.md` with content and diagrams mixed — existing precedent already had this split for `main.c`/`alert.c`/`s32k14x_interrupt.c` but I didn't follow it. 2026-07-24, second: after splitting into two files, the content file (`diagnostic_notion.md`) still carried one detailed mermaid diagram per function (near-duplicate of the flowchart file, just slightly less granular) — user clarified the content file should be text-explanation-first, and any diagram in it must be macro/large-architecture level only, not a shrunk copy of the per-branch flowchart. 2026-07-28, third: for `radar_notion.md` I put FIVE diagrams in the content file — one per major subsystem section (dispatch flow, beacon sync state machine, JPB fusion pipeline, FW-update sequence, IMU-calib state machine). Each one individually looked "macro" (no per-branch detail), so I judged it as compliant — wrong. User said "流程圖都不要，只留大架構的流程圖" (remove all the flowcharts, keep only the big-architecture one). Fixed by deleting 4 of the 5 diagrams (state machines/pipeline/sequence became prose tables instead) and keeping only the top-level dispatch flowchart.

**Note on diagram-count precedent:** `main_notion.md` (4 diagrams), `alert_notion.md` (3), `s32k14x_interrupt_notion.md` (4) predate the 1-diagram rule and were never retroactively fixed — they are legacy exceptions, not counter-evidence. `adc_notion.md`/`can_notion.md`/`customer_out_notion.md`/`diagnostic_notion.md`/`obd_vehicle_notion.md`/`production_notion.md` (all 1 diagram) plus `radar_notion.md` (fixed 2026-07-28) are the current, consistent majority — follow those, not the three legacy ones, if a diagram-count question comes up. The structural template above (headings, intro, no TOC/table) is separate from diagram count and main_notion.md/can_notion.md agree on that part even though they disagree on diagram count.

**How to apply:** anytime a "程式細部設計" request comes in for a `.c` module, plan for two files from the start. In the `_notion.md` file, describe each function's/subsystem's logic in prose (sequence, conditions, side effects) and tables — do not draw a mermaid flowchart per function, and do not draw one per subsystem/section either. Before finishing the file, literally count the ` ```mermaid ` fences in it — if it's more than 1, delete the extras and convert them to a prose paragraph or a small table (state/step → trigger → action works well for state machines; numbered-stage prose works for pipelines/sequences). The one diagram that survives should be the highest-level one (typically the main entry-point's dispatch/call-fanout flowchart), placed near the top. All per-branch/per-condition flowcharts, and all subsystem-level flowcharts/state-diagrams/sequence-diagrams, belong exclusively in `_flowchart_notion.md`. Cross-reference between the two files using relative markdown links (e.g. `[main_notion.md §4](main_notion.md#4-...)`).

Related: [[feedback_no_line_numbers_in_docs]] — note that some pre-existing flowchart files (e.g. `alert_flowchart_notion.md`) do cite line ranges in headers, but that predates the no-line-numbers feedback; new files should NOT include line numbers even in the flowchart file.

**Exact structural template (verified against can_notion.md/can_flowchart_notion.md/diagnostic_notion.md/diagnostic_flowchart_notion.md/main_flowchart_notion.md — the current, consistent format across every module doc set):**

`<module>_notion.md`:
- Title: `# <module>.c 程式細部設計`.
- **Single blockquote paragraph** right after the title (role/file path/line count/pointer to the flowchart file) — NOT a metadata table with 項目/內容 rows, NOT a "Date" field, NOT a "上層文件" table row.
- **No TOC line** (no `> 目錄：[...] · [...]` anchor list).
- Sections are plain `## 1. Title`, `## 2. Title`, … — never a custom ID scheme like `RAD-01`/`SHT-03`. Cross-references (same file or other files) use `§N` (e.g. "見 §8", "見 `diagnostic_notion.md` §4"), not the custom IDs.
- §1 is always titled `整體結構總覽（大架構）` and contains the one allowed diagram + explanatory prose/table.
- Ends with `## N. 觀察重點（僅供理解，非待辦事項）`.

`<module>_flowchart_notion.md`:
- Title: `# <module>.c 細部流程圖` (not "程式細部流程圖").
- Same single-blockquote intro (no metadata table, no TOC), pointing back to `<module>_notion.md`.
- Sections are plain `## 1. \`FunctionName()\``, one per function or tightly-related function group (matches the module's own grouping choices — not required to be 1:1 with every function), optionally `：short Chinese description` after the backtick name. Sub-parts of one function's flowchart use `### N.M`.
- Last section is `## N. 附錄：函式呼叫關係總表` with one summary mermaid graph.

If a doc set (radar.c, 2026-07-28) drifted from this — invented its own `RAD-XX`/`FLW-XX` section IDs, added a metadata table, added a TOC — the user will explicitly ask to match `can_notion.md`/`main_notion.md`; when regenerating, diff against an actual existing file from this template list, don't rely on memory of the format.

**Scope boundary — does NOT apply to `docs/architecture_notion.md`:** the whole-project top-level file (title "94A010_BUS_77G 韌體架構圖集") is a different document type — a deliberate multi-section diagram atlas (SHT-01..SHT-09), one diagram per distinct macro-level architectural topic (layering, scheduler, runtime dataflow, interrupts/timers, CAN driver layer, plus one section per module deep-dive that just points into that module's own `_notion.md`/`_flowchart_notion.md` pair). As of 2026-07-28 it has 6 diagrams across 9 sections and this has never been corrected — the "at most one diagram" rule is specifically about a single module's `<module>_notion.md` (where extra diagrams tend to duplicate the paired `_flowchart_notion.md` at lower granularity), not about this project-wide atlas whose entire purpose is to be a diagram collection. Don't prune `architecture_notion.md` down to one diagram, and don't use it as precedent to loosen the module-level rule either — they're different documents with different jobs.
