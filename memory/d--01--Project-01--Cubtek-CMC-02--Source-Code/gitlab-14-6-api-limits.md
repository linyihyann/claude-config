---
name: gitlab-14-6-api-limits
description: "This GitLab is 14.6.1-ee, project id 127 — what its API can and cannot do"
metadata: 
  node_type: memory
  type: reference
  originSessionId: dccf2515-8a00-4979-8359-52ee77ba80de
  modified: 2026-09-07T04:05:10.492Z
---

The GitLab behind `https://10.10.2.6` (also `rdgitlab.com`) is **14.6.1-ee**, revision
`29ff725b072`. The project `louis/Controller_CMC_DH_EJS` is **id 127**. API calls need
`curl -k` — the certificate is company self-signed.

Things established by testing against it on 2026-08-07, all of which cost time to discover:

- **`DELETE /personal_access_tokens/self` does not exist** (404). That endpoint arrived in
  GitLab 15.0. Use `GET /personal_access_tokens` to list and `DELETE /personal_access_tokens/:id`
  instead.
- **`refs/merge-requests/*` cannot be removed by any client.** `git push origin :refs/...`
  is refused server-side with `deny deleting a hidden ref`, and there is no REST endpoint for
  deleting a ref. Deleting the merge request itself removes the MR record (it 404s afterwards)
  but leaves the refs behind, still pinning their commits. Only `gitlab-rails console` on the
  server can clear them: `Project.find(127).repository.delete_refs(*%w[...])`, then Housekeeping.
  14.6's built-in merge-ref cleanup only covers closed/merged MRs, so refs orphaned by a
  *deleted* MR stay forever.
- Housekeeping does run and does prune `refs/pipelines/*`, so a missing pipeline ref is
  evidence it executed — useful for telling "GC did not run" apart from "something still
  references this".
- `master` **is protected as of 2026-08-21** (push/merge = Maintainer, `allow_force_push = true`),
  and `only_allow_merge_if_pipeline_succeeds` is now `true`. Before that date neither was set —
  the protected branch was `main`, a stale branch that is not the default. Force-push to master
  still works because it was deliberately left allowed. Settings are recorded in
  `docs/ci-pipeline.md` §16 (it was §15 until a section was inserted on 2026-08-25);
  read them from the API rather than trusting this line.
- `PUT /projects/:id` needs an explicit `Content-Type: application/json` header, otherwise it
  answers `415 "The provided content-type '' is not supported"`. `POST /protected_branches`
  takes query-string parameters fine without one.

- **這個 repo 只有使用者一個人在用**（2026-09-07 本人確認）。所以重寫歷史／force push
  不會弄壞別人的本機——技術風險低。**但這不等於「可以隨便重寫」**：同一天掃出 5 個
  master 上的 commit 訊息有用詞問題，使用者評估「換到的只有 7 個詞」之後決定**不改**。
  判斷順序是先問「改了換到什麼」，不是先問「技術上做不做得到」。

See [[gitlab-runner-tls-blocked]] for how the runner reaches this server, and
[[no-claude-coauthor-trailer]] for the history rewrite that turned all of the above up.
