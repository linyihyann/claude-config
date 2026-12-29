---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec or tickets.

If the user passes a ticket reference, fetch it from the issue tracker and state its title before starting. If the reference is ambiguous, ask.

Follow `D:\claude-config\rules\dev-workflow.md` steps 5–8: work you can finish in a handful of tool calls you do yourself, red before green; larger work goes to `fw-test-writer` (tests) and `fw-code-writer` (production code), at pre-agreed seams.

Build the firmware regularly, run the affected host tests regularly, and run the tests `coding-rules` lists for a finished change once at the end.

Commit on a feature branch (create one first when on the default or a protected branch), then dispatch `fw-reviewer` on it and fix its must-fix items by the same split: small ones yourself, larger ones through a new `fw-test-writer` (missing test, red first) or a new `fw-code-writer`. Push and open the MR when `D:\claude-config\rules\auto-commit-push-mr.md` "PR 的時機" holds.

When opening the MR, write `Closes #<number>` in its description for each ticket the branch completes.

## Firmware repos

- A `needs-hardware` ticket needs a person at the hardware. Finish and commit everything Claude can verify, then walk the user through the hardware steps with `wizard`, and record the observed results in the ticket with `glab issue note`.
- A measured result (timing, throughput, a rate) goes through `measurement-check` before it counts as an acceptance criterion met.
