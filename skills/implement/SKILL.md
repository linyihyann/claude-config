---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec or tickets.

If the user passes a ticket reference, fetch it from the issue tracker and state its title before starting. If the reference is ambiguous, ask.

Follow `D:\claude-config\rules\dev-workflow.md` steps 5–8: tests go to `fw-test-writer`, production code to `fw-code-writer`, at pre-agreed seams.

Build the firmware regularly, run the affected host tests regularly, and run the tests `coding-rules` lists for a finished change once at the end.

Before opening the MR, dispatch `fw-reviewer` on the branch and send its must-fix items back to the original writer subagent. Commit and open the MR when `D:\claude-config\rules\auto-commit-push-mr.md` "PR 的時機" holds, on a feature branch (create one first when on the default or a protected branch).

When opening the MR, write `Closes #<number>` in its description for each ticket the branch completes.

## Firmware repos

- A `needs-hardware` ticket needs a person at the hardware. Finish and commit everything Claude can verify, then walk the user through the hardware steps with `wizard`, and record the observed results in the ticket with `glab issue note`.
- A measured result (timing, throughput, a rate) goes through `measurement-check` before it counts as an acceptance criterion met.
