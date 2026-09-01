---
name: feedback-proactive-agent-use
description: user wants Agent tool used proactively (without asking first) whenever a task fits agent-appropriate criteria
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 05317f05-ee4b-4f3b-91f7-ea0b189a3a55
  modified: 2026-07-30T07:01:41.125Z
---

User gave standing permission to use the Agent tool proactively — do not ask for confirmation first when a task fits the criteria for agent use; just spawn it directly.

**Why:** After I explained what the Agent tool does and when it's suited, user said to just handle those situations with an agent going forward rather than asking each time. This overrides the default harness guidance of "don't spawn agents unless the user asks" — this conversation's request counts as that ask, standing until revoked.

**How to apply:** When a task in this project matches agent-appropriate shape — large/open-ended codebase investigation, multiple independent sub-tasks that can run in parallel, a task that benefits from running in the background while other work continues, or wanting an isolated/independent second opinion (e.g. code review not colored by my own prior reasoning) — pick the right agent type (Explore for search, Plan for architecture, general-purpose otherwise, etc.) and launch it directly instead of asking "should I use an agent for this?". Still use judgment: single-file edits, targeted lookups, or tasks requiring back-and-forth clarification don't need an agent — spawning one there would just add cold-start overhead for no benefit. If genuinely ambiguous whether the task is agent-shaped, a brief one-line note that an agent is running is fine, but don't block on approval to start it.
