---
name: research
description: Investigate a question against high-trust primary sources and capture the cited findings in a file, as an HTML report for a one-off question or Markdown for notes the repo keeps. Use when the user wants a topic researched, docs or API facts gathered, or reading legwork delegated to a background agent.
---

When the question takes reading many sources, give it to a **background agent** with a fresh context window, so you keep working while it reads. When one or two sources can answer it, read them directly.

The job, either way:

1. Investigate the question against **primary sources** (official docs, source code, specs, first-party APIs), not a secondary write-up of them. Follow every claim back to the source that owns it.
2. Write the findings to a single file, citing each claim's source. The format follows how the file will be used:
   - A one-off answer for the user to read: an HTML report, per `D:\claude-config\rules\reports-as-html.md`.
   - Notes the repo maintains over time, or that later agents will read: Markdown.
3. Save an HTML report where that rule says. Save Markdown where the repo already keeps such notes; if there is no convention, put it somewhere sensible and say where.
