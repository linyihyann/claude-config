---
name: gitlab-runner-setup
description: "How the GitLab Runner on machine N442 reaches the internal GitLab — via a pinned loopback proxy, because rdgitlab.com has no DNS and the cert is self-signed"
metadata: 
  node_type: memory
  type: project
  originSessionId: f8275079-63f7-4559-8933-4e5bbec89310
  modified: 2026-08-06T02:11:53.293Z
---

Working as of 2026-08-05 on machine N442 (cubelec\02172). Runner `s32ds-dev-machine`, id 1,
registered against `10.10.2.6` (`rdgitlab.com`), `verify` reports **is alive**.

**It only works through a proxy.** `C:\GitLab-Runner\gitlab-tls-proxy.py` listens on
`127.0.0.1:8088` and forwards to `https://10.10.2.6` with SNI `rdgitlab.com`, verifying against
`C:\GitLab-Runner\gitlab-origin.pem`. Start it before the runner:

    python C:\GitLab-Runner\gitlab-tls-proxy.py C:\GitLab-Runner\gitlab-origin.pem 8088

Two reasons the proxy is needed, neither fixable locally without admin:
- `rdgitlab.com` does not resolve in internal DNS and the account cannot edit hosts (it is not in
  Administrators at all). The proxy supplies SNI without needing a name.
- The server cert (reissued by IT 2026-08-04, self-signed, valid to 2031) has SAN
  `DNS:rdgitlab.com` only — no IP SAN — so connecting by bare IP fails hostname checking.

`clone_url = "http://127.0.0.1:8088/"` in config.toml is load-bearing: GitLab hands out
`https://rdgitlab.com/...` as the clone URL, which would fail on this machine.

**Why:** most of a session was lost concluding from PowerShell/.NET alone that the *server's* cert
had expired. It had not. Kaspersky KES and FineArt FORT intercept TLS **per-process** and serve
stale forgeries carrying an old expired window — but `openssl.exe`, `python.exe` and
`gitlab-runner.exe` are not hooked and see the genuine cert.

**How to apply:** never characterise this server's TLS from one client. Use
`openssl s_client -connect 10.10.2.6:443 -servername rdgitlab.com` — unhooked, and `-servername`
gives SNI without DNS. Related: [[git-sslverify-disabled-globally]].

**A runner that polls 204 forever is registered, alive, and still useless.** `s32ds-dev-machine`
did exactly that for a whole session: `verify` said *is alive*, hundreds of clean
`204 POST /api/v4/jobs/request`, zero jobs. It had been registered with some other token, so it
was not a runner of `Controller_CMC_DH_EJS` at all. The tell is on the GitLab side, not the
runner side — the project's pipeline shows the job as **stuck**, and Settings > CI/CD > Runners
lists nothing under *Specific runners*. This instance has no shared runners and no group
runners, so project-scoped registration is the only option. Fixed 2026-08-06 by registering
`s32ds-cmc-ejs` with the project's own registration token plus
`--tag-list s32ds-windows --run-untagged=true --clone-url http://127.0.0.1:8088/`; the tag has to
match `default: tags:` in [.gitlab-ci.yml](.gitlab-ci.yml) or jobs go stuck again. Tags live
server-side and never appear in config.toml, so config.toml cannot be used to diagnose this.

Once IT publishes DNS for rdgitlab.com, drop the proxy entirely and set
`url = "https://rdgitlab.com/"` with `tls-ca-file = 'C:\GitLab-Runner\gitlab-origin.pem'` —
that path was verified to work. Still outstanding: the runner service is not installed
(`gitlab-runner install` needs admin), so it must be run in a foreground session.
Previous config backed up at `C:\GitLab-Runner\config.toml.bak-20260805`.
