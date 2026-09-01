---
name: git-sslverify-disabled-globally
description: "This machine has http.sslverify=false in the user .gitconfig, so git success is not evidence that TLS to a server is healthy"
metadata: 
  node_type: memory
  type: project
  originSessionId: f8275079-63f7-4559-8933-4e5bbec89310
  modified: 2026-08-05T00:38:38.104Z
---

`C:/Users/02172/.gitconfig` sets `http.sslverify=false` (global). Every `git` operation on this
machine therefore skips certificate validation entirely.

**Why:** it makes broken TLS invisible to git while other tools still fail hard. Go-based tools
(`gitlab-runner.exe`) and .NET/PowerShell do their own strict validation and will reject what git
happily accepts — this is exactly what masked the expired GitLab cert in
[[gitlab-runner-tls-blocked]].

**How to apply:** never use "git can clone/fetch fine" as evidence that a server's certificate is
valid on this machine. Check the certificate itself. If the underlying cert problem ever gets
fixed, this flag should be removed rather than left as a permanent workaround.
