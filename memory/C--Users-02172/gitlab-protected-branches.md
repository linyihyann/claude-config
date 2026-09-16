---
name: gitlab-protected-branches
description: how branch protection actually behaves on the self-hosted GitLab; ci-common's main takes no direct pushes at all
metadata: 
  node_type: memory
  type: project
  originSessionId: 7ce4306d-2aee-40f8-baa0-db898b9a91ba
  modified: 2026-09-09T01:34:22.946Z
---

On the self-hosted GitLab at 10.10.2.6, `main` is a protected branch in
`louis/controller-hino-500-heavy` and `louis/Controller_CMC_DH_EJS`. `master` is
not protected in those projects, nor in `louis/Controller_Refactor`.

**Protected does not mean force pushes are blocked.** Later on 2026-08-31 the
protection on `controller-hino-500-heavy`'s `main` read `allow_force_push: true`,
and a `--force-with-lease` push to it succeeded with the protection left exactly
as it was — no unprotect/re-protect needed. Whether that flag was always on or was
turned on earlier that day is not recorded.

**Why it matters:** an earlier rewrite the same day was rejected with "You are not
allowed to force push code to a protected branch", so "protected `main` = must
unprotect first" looked like a rule. It is not; the flag decides.

**How to apply:** before a force push, read the actual setting rather than assuming:

    GET /api/v4/projects/:id/protected_branches/:name   →  allow_force_push

If it is true, just push. If false, unprotecting is the user's call in GitLab
(Settings → Repository → Protected branches), then re-protect afterwards. Either
way use `--force-with-lease` so a moved remote fails safely instead of clobbering,
and fetch first — MRs merged in the GitLab UI create server-side merge commits that
are not in the local clone.

**`louis/ci-common` (project 130) — the "No one" rule ended 2026-09-09.** From
2026-09-04 its `main` had `Allowed to push = No one`, and no direct push landed at
all. Louis widened it to **Maintainers** so `@semantic-release/git` could commit
`VERSION` and `CHANGELOG.md` back to `main` as part of automated releases. That
also means `louis` and `Enni` can now push to `main` directly: MR review there is a
convention, not an enforced gate. Don't cite the old rule as a blocker.

**It could not be scoped to the bot.** This GitLab is 14.6.1-ee but unlicensed, so
per-user push allowlists are a paid feature — `POST /protected_branches` with
`allowed_to_push: [{user_id: N}]` returns `{"message":["Push access levels user
must be blank"]}`. Role levels are the only option, and 14.6 has no PATCH endpoint
for protected branches, so changing one means DELETE then POST (main is unprotected
in between — do it in one sitting and verify).

The force-push flag did behave as this file warned: `allow_force_push` was already
`true` and stayed `true` when push access widened, so **Maintainers can now force
push `main`**. Raised with Louis on 2026-09-09; not changed without his say-so.
