# Memory Index

- [Reply in Traditional Chinese](feedback_language.md) — user wants all responses in 台灣繁體中文, not English
- [Issue tracking docs](reference_issue_tracking_docs.md) — known issues go in docs/*_issues*.md per-module files; most modules are Notion-format-only now (radar.c merged 2026-07-28), only vehicle.c keeps the line-numbered non-Notion pair
- [Log refactor items](feedback_log_refactor_items.md) — anything deemed "refactoring" gets logged to docs/refactor_plan.md as a backlog item
- [Decouple whole project goal](project_decouple_goal.md) — long-term goal: decouple/modularize entire codebase, incremental phased only; also holds the 4-step criterion for evaluating external best-practice PDFs against this project
- [Analyze before prioritize](feedback_analyze_before_prioritize.md) — App's 22 .c files all analyzed as of 2026-07-30, prioritization talk no longer needs deflecting; Bootloader status still separate
- [Execution roadmap](project_execution_roadmap.md) — 2026-07-31 adopted schedule for 108-item backlog + Bootloader A/B proposal, lives in docs/execution_roadmap.md, ~30hrs/week pace, tracks A-D
- [CI/CD setup](project_cicd_setup.md) — 2026-07-31 GitLab CI pushed (3fe155d) but Runner blocked by expired Kaspersky TLS-inspection cert for 10.10.2.6; waiting on IT, no auto-start on logon yet
- [MISRA pass goal](project_misra_pass_goal.md) — project must pass Cppcheck MISRA task; tasks.json -I inc/ fix applied 2026-07-22, new baseline 12,952
- [Code over docs](feedback_code_over_docs.md) — when BUS&Truck protocol pptx conflicts with radar.c, trust the code, don't file as a bug
- [No line numbers in docs](feedback_no_line_numbers_in_docs.md) — don't cite source line numbers in generated docs/flowcharts, refer by function/section name
- [No manual paragraph wrap](feedback_no_manual_paragraph_wrap.md) — write each markdown paragraph as one continuous line, never hard-wrap mid-sentence (broke Notion rendering)
- [Design doc split files](feedback_design_doc_split_files.md) — "程式細部設計" → two files: `<module>_notion.md` (content, AT MOST 1 diagram total) + `<module>_flowchart_notion.md` (flowcharts)
- [Proactive agent use](feedback_proactive_agent_use.md) — user gave standing OK to spawn Agent tool proactively when task fits, no need to ask first
- [No AI attribution in commits](feedback_no_ai_attribution_in_commits.md) — never add Co-Authored-By Claude or any AI wording to git commit messages, any repo
- [Cubtek_CMC scope limit](feedback_cubtek_scope_limit.md) — under 01. Cubtek_CMC, only touch 02. Source Code; never browse sibling folders/files there
- [Strict advice, no flattery](feedback_strict_advice.md) — when user says 給我建議, answer strictly and fairly; say "this will fail" outright with reasons, never sugar-coat or hedge to please
- [Evidence-based refactor, never guess](feedback_evidence_based_refactor.md) — every change needs a verifiable basis (in-project code, measurement, call-chain trace) AND a concrete test method; if it can be measured, measure it instead of asking or inferring
- [Stop and discuss on problems](feedback_stop_and_discuss.md) — when docs conflict with code, a suggested fix would introduce a defect, intent is undeterminable, scope grows, or I erred: report and WAIT, don't start the next item
