---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec or tickets.

If the user passes a ticket reference, fetch it from the issue tracker and state its title before starting. If the reference is ambiguous, ask.

Call the Skill tool with "tdd" where possible, at pre-agreed seams.

Build the firmware regularly, run the affected host tests regularly, and run the tests `coding-rules` lists for a finished change once at the end.

Commit your work to a feature branch: when the current branch is the default or a protected branch, create one first.

Once committed, stop and ask the user to run `/fw-review` on the branch. `fw-review` is user-invoked, so Claude cannot start it; wait for its findings and fix the ones the user picks.

When opening the MR, write `Closes #<number>` in its description for each ticket the branch completes.

## Firmware repos

- A `ready-for-human` ticket needs a person at the hardware. Finish and commit everything Claude can verify, then walk the user through the hardware steps with `wizard`, and record the observed results in the ticket with `glab issue note`.
- A measured result (timing, throughput, a rate) goes through `measurement-check` before it counts as an acceptance criterion met.
