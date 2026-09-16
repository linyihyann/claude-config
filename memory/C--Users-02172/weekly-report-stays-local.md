---
name: weekly-report-stays-local
description: "Weekly report files (md, spec.json, xlsx) stay on the D: drive and are never committed or pushed to GitLab"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b2ce288d-5667-4cb3-9b39-5855d821f590
  modified: 2026-09-11T04:38:09.566Z
---

週報的產物（詳細版 md、spec.json、對外 xlsx）只放在 `D:\03. Documents\`，**不進任何 git repo、不推 GitLab**。

**Why:** Louis 2026-09-11 明講「週報不用上傳 gitlab」。週報是給主管看的內部文件，
跟工作流計畫那種「團隊要照著走」的文件不同，後者才進 `ci/firmware-workflow`。

**How to apply:** 做週報時只從 repo 讀 git log，產出寫到 D 槽就結束；不要順手把週報
放進 firmware-workflow 或任何 repo。skill 裡的改動（`weekly-report/SKILL.md`）另當別論，
那是 claude-config 的一部分。相關：[[firmware-workflow-repo]]、[[claude-config-repo-is-junctioned]]。
