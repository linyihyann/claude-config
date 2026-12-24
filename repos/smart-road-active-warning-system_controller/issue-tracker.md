# Issue tracker: GitLab

Issues and specs for this repo live as GitLab issues. Use the [`glab`](https://gitlab.com/gitlab-org/cli) CLI for all operations.

## Conventions

- **Create an issue**: `glab issue create --title "..." --description-file - --label "..."`, piping the description on stdin.
- **Read an issue**: `glab issue view <number> --comments`. Use `-F json` for machine-readable output.
- **List issues**: `glab issue list -O json` with appropriate `--label` filters.
- **Comment on an issue**: `glab issue note <number> --message "..."`. GitLab calls comments "notes".
- **Apply / remove labels**: `glab issue update <number> --label "..."` / `--unlabel "..."`. Multiple labels can be comma-separated or by repeating the flag.
- **Close**: an issue closes through the merge request that resolves it: write `Closes #<number>` in the MR description, and GitLab closes the issue when the MR merges. For an issue in another project, write `Closes <group>/<project>#<number>`.
- **Merge requests**: GitLab calls PRs "merge requests". Use `glab mr create`, `glab mr view`, `glab mr note`, etc., the same shape as `gh pr ...` with `mr` in place of `pr` and `note`/`--message` in place of `comment`/`--body`.

Infer the repo from `git remote -v`; `glab` does this automatically when run inside a clone.

## LoRa collision-avoidance progress

The progress table for the LoRa collision-avoidance work (steps 0-17, across controller and basestation) is `docs/實作計畫.md` §1 on this repo's `LoRa_Collision` branch (worktree `D:. Project\smart-road-active-warning-system_controller_LoRa_Collision`). Whether a step is done is recorded only there. Merge requests for that work target `LoRa_Collision`.

## Where an issue lives

Open the issue in the project whose code the work changes. Work that spans projects (the workflow, `ci/ci-common`, the host test framework) lives in `ci/firmware-workflow`. Reference an issue in another project as `<group>/<project>#<number>`, e.g. `Enni/smart-road-active-warning-system_bootloader#12`.

## Labels

- `no-hardware`: build, host tests, and static checks are enough to verify the whole ticket; no hardware needed.
- `needs-hardware`: verifying the ticket needs a person at the hardware: flashing a board, a HIL run, a bench measurement.
- `P1` / `P2` / `P3`: priority, `P1` first. `weekly-report` plans next week from these.
- `integrated`: the ticket's branch is merged into the integration branch of its spec or batch, which is not merged yet. Added when the ticket merges in; removed when the integration MR merges and the ticket closes. Not a review result.
- `ready`: triaged; the approach and acceptance criteria are complete, so code work can start. With `needs-hardware`, the MR merges only after the hardware check passes.
- `bench`: only the hardware check is left.
- `external`: waiting for data or an action from outside.

Issue titles, descriptions, comments, and labels describe the work and how it is verified, never the tool or person that does it: GitLab issues are read by the whole team.

## Blocking

Write blocking edges as a `## Blocked by` section in the description, one `- #<number>` per blocker (`- <group>/<project>#<number>` across projects). A ticket is unblocked when every blocker is closed or labelled `integrated`.

## Merge requests as a triage surface

**MRs as a request surface: no.** _(Set to `yes` if this repo treats external merge requests as feature requests; `/triage` reads this flag.)_

When set to `yes`, MRs run through the same labels and states as issues, using the `glab mr` equivalents:

- **Read an MR**: `glab mr view <number> --comments` and `glab mr diff <number>` for the diff.
- **List external MRs for triage**: `glab mr list -O json`, then keep only MRs whose author is not a project member/owner (a contributor's MR, not a maintainer's in-flight work).
- **Comment / label / close**: `glab mr note`, `glab mr update --label`/`--unlabel`, `glab mr close`.

Unlike GitHub, GitLab numbers issues and MRs separately, so `#42` is unambiguous once you know which surface the maintainer means.

## When a skill says "publish to the issue tracker"

Create a GitLab issue.

## When a skill says "fetch the relevant ticket"

Run `glab issue view <number> --comments`.
