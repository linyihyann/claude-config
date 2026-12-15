---
name: pr
description: "Use when writing a PR body."
metadata:
  credits:
    skill: show-me
    author: Dex Horthy
    organisation: Humanlayer
    url: "https://github.com/humanlayer/skills/blob/main/plugins/show-me/skills/show-me/SKILL.md"
---

Use this template for writing the PR body:

```markdown
## Summary

<diagram, diff-sketch, or tree>

## Evidence

- **Before:** <screenshot/output/failing test run>
  **After:** <screenshot/output/passing test run>

## Merge Danger

**Door:** <one-way or two-way>

<optional: description>

**Blast Radius:** <one-word description>

<optional: potential ramifications of merge>
```

## Sections

Skip all preambles and keep prose brief. Use the user's domain language from `GLOSSARY.md`.

### Summary

Pick the smallest view that makes the key point clear.

- Show logic or an algorithm as pseudocode:

```text
on(save)
  if content is unchanged
    return cached result
  write new content
  return fresh result
```

- Show runtime control flow as a call tree:

```text
submitForm
  createSession
    persistPrompt
    launchAgent
  navigateToSession
```

- Show UI structure as a component tree, including state and module boundaries that matter:

```text
<SessionPage> (apps/example/src/routes/session.tsx)
  useSessionEvents()
  <SessionToolbar>
    <RunSkillButton> (packages/ui)
```

- Show file responsibility or a broad refactor as a shallow file tree:

```text
src/
├── commands/       # parses user actions
├── sessions/       # owns session state
└── transport/      # sends API requests
```

- Show component interaction, control flow, or data flow with Mermaid:

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant Daemon
    User->>UI: choose command
    UI->>Daemon: send expanded prompt
    Daemon-->>UI: stream result
```

- Use `diff` when the point is what changes and the surrounding shape already exists. Match the diff shape to the topic.

For a component change:

```diff
 <SessionPage>
   useSessionEvents()
   <SessionToolbar>
+    <RunSkillButton />
   <SessionTimeline>
+    <SkillResultCard />
```

For a file-layout change:

```diff
 src/
 ├── commands/
+│   └── show-me.ts       # expands the slash command
 ├── sessions/
-└── transport.ts
+└── transport/
+    ├── client.ts
+    └── stream.ts
```

For a call-tree or call-stack change:

```diff
 submitForm
   createSession
     persistPrompt
+    expandSkillMention
     launchAgent
-  navigateToSession
+  navigateToSession
+    subscribeToEvents
```

For a state or control-flow change:

```diff
 on(save)
-  write content
+  if content is unchanged
+    return cached result
+  write new content
+  invalidate cache
```

- Show the whole block when most of it is new, when omitted context would hide ownership or order, or when the user needs a copyable target shape:

```ts
function expandSkill(command: string): string {
  const skillName = command.slice(1);
  return `use the ${skillName} skill`;
}
```

#### Guidance

Place each visual next to the short text it supports. Keep only the calls, files, props, states, and boundaries needed to answer the user's current question or the options to resolve the current discussion point.

You may use one of these, you may use several, it is unlikely you will use all of them. Use your judgement and don't overwhelm the user.

### Evidence

Concrete evidence that the change works. Show a before and after.

Screenshots are S-tier - when the environment is set up for it and the change is visual.

Execution-based evidence is A-tier. Test results, console output. Show the exact test that now fails and passes, using pseudocode.

### Merge Danger

Describe whether it's a one-way or two-way door. You can walk back through two-way doors, but not one-way doors. A PR that is cheap to roll back is lower risk. Changes that involve destructive actions or hard-to-reverse decisions are one-way doors.

The blast radius is the potential impact or scope of the changes introduced by this PR. Consider all possibilities. Examples are layout shift, breakages for consumers, mobile responsiveness, etc.

## 韌體專案的補充（本地加的，不是原文）

韌體專案的 merge request 描述照下面做。上面的 UI 範例（元件樹、React、截圖）用不到，Summary 用 pseudocode、call tree、file tree 或 Mermaid 其中最小的一種。

- 結構：`## 改動說明`（對應上面的 Summary）、`## Evidence`、`## Merge Danger`；改到 `.c`／`.h` 的分支，後面接 `<!-- fw-review:start -->` 到 `<!-- fw-review:end -->` 的審查紀錄。完整範本是 `skills/fw-review/mr-template.md`，repo 有自己的 `.gitlab/merge_request_templates/fw-review.md` 時以 repo 的為準
- 改動說明：寫改了什麼、為什麼；每個要完成的 issue 一行 `Closes #N`（MR 合併時由 GitLab 關掉 issue，不直接關）；不寫 Claude、AI 這類字眼
- Evidence：貼實際輸出，不寫「已通過」。修 bug 寫會失敗的測試名稱，和修正後通過的輸出；repo 的前置檢查（`pr-checklist.md`，位置見 `auto-commit-push-mr.md`）每項的輸出摘要行（指令原文放在輸出前面）也放這裡，跑不了的項目寫「未跑」與原因；另寫一行 `前置檢查執行於：`<短 SHA>``，SHA 是跑檢查時的 HEAD，之後只能再改 `.md`（`open-mr` skill 的腳本會檢查）
- Merge Danger：Door 寫單向或雙向，Blast Radius 用一個詞。韌體要看的範圍是 flash 配置、A/B bank metadata、bootloader 與 app 的介面、和 PC 工具或 basestation 共用的封包格式、已出貨的舊版（可用 `blast-radius` skill 查）。審查留下需人工對照手冊、要在硬體上確認的項目寫在這裡，並說明這個 MR 為什麼通過後沒合併
