# claude-config

Claude Code 的個人設定（skills、所有專案共用的規則、專案 memory、settings），在 N442 和 D182 之間共用。

## 內容

```
settings.json          →  ~/.claude/settings.json          （本機沒有時才複製）
skills/                →  ~/.claude/skills/                （junction）
rules/                 →  ~/.claude/rules/                 （junction）
hooks/                 →  ~/.claude/hooks/                 （junction）
memory/<slug>/         →  ~/.claude/projects/<slug>/memory/（junction）
install.ps1            這支腳本負責上面五件事
references/            不常駐的參考檔，規則裡寫明什麼時候讀（不複製、不 junction，直接讀 D:\claude-config\references\）
```

- **references** — `glab.md`（glab 與 git 的環境、所有 glab 指令，`rules/auto-commit-push-mr.md` 指向它）、`stuck-ci-jobs.md`（卡住的 CI job 怎麼判斷與處理）、`subagent-dispatch.md`（交派 `fw-*` subagent 前要讀的規則，沒讀會被 `hooks/check_dispatch_rules.py` 擋下）、`permissions-settings.md`（權限設定與每支 hook 的說明）、`dev-workflow-reasons.md`（開發流程各項規定的依據與原因）、`scenario-checklist.md`（寫測試前逐項問的情境清單）。MR 的 pipeline 失敗後自動修正、合併後清理的流程在 `skills/ci-fix/`。references 放在 `rules/` 外面，才不會每次對話都讀進來

- **skills** — `coding-rules`（共用的程式寫法規則，含 hook、githooks 與 `tools/check_changes.py`）、`coding-rules-production`（正式程式專用）、`coding-rules-test`（測試程式專用）、`fw-review`（開 MR 前審查）、`open-mr`（開 MR 前用腳本檢查審查紀錄的 SHA、前置檢查的輸出等，通過才 push 並開 MR）、`blast-radius`、`measurement-check`（改寫自 [pstack](https://github.com/cursor/plugins/tree/main/pstack)，MIT 授權，聲明在 `skills/LICENSE-pstack`）、`host-test-framework`、`release-package`、`weekly-report`、`grill-me` 與 `grilling`（逐輪追問計畫或設計，取自 [mattpocock/skills](https://github.com/mattpocock/skills) 的 `skills/productivity/`，已翻成中文；`grill-me` 只能用 `/grill-me` 手動呼叫，內容是轉呼叫 `grilling`）；`domain-modeling` 與 `grill-with-docs`（取自 mattpocock/skills 的 `skills/engineering/`，翻成中文並改成這裡的做法：ADR 檔名用中文、追問結束才寫入、跨 repo 的決定寫在定義介面的 repo；`grill-with-docs` 只能用 `/grill-with-docs` 手動呼叫，內容是依序呼叫 `grilling` 與 `domain-modeling`）；`ai-coding-terms`；以及同樣取自 mattpocock/skills、保留英文原文未修改的 `diagnosing-bugs`、`research`、`retro`、`tdd`、`codebase-design`、`improve-codebase-architecture`、`to-questionnaire`、`writing-for-agents`、`pr`（MIT 授權，授權聲明在 `skills/LICENSE-mattpocock`；原文有改的地方是 `improve-codebase-architecture` 呼叫 `domain-modeling` 後，術語與 ADR 不當下寫入，累積到使用者確認後照 `domain-modeling` 的「寫入」一段寫；`retro`、`improve-codebase-architecture`、`to-questionnaire` 只能用 `/` 指令手動呼叫；`pr` 在最後另加一段「韌體專案的補充」，說明 MR 描述的欄位與 Evidence、Merge Danger 怎麼填）；issue tracker 流程用的 `setup-matt-pocock-skills`、`to-spec`、`to-tickets`、`implement`、`wizard`、`git-guardrails-claude-code`，同樣取自 mattpocock/skills、保留英文原文，只改綁錯工具的地方（gh 改 glab、例子改成韌體），韌體的規則另外加在各 skill 最後一段；`git-guardrails-claude-code` 的 hook 腳本改用 Python（這台的 Git Bash 沒有 jq），攔到時跳出確認、不直接擋下；`wizard`、`git-guardrails-claude-code` 以外的四個只能用 `/` 指令手動呼叫；`humanizer-zh-tw`（潤飾中文文字、去除空話與公式化表達，取自 [kevintsai1202/humanizer-zh-tw](https://github.com/kevintsai1202/humanizer-zh-tw) commit `e2cb617`，MIT 授權，聲明在 `skills/LICENSE-humanizer-zh-tw`；同 repo 的 `text-watermark-cleaner-zh-tw` 沒有安裝，所以拿掉潤飾完詢問要不要交給它的段落，其餘保留原文）
- **rules** — 所有專案共用的規則，每次對話開始都會讀：`coding-rules-skill.md`（`coding-rules` skill 的用法）、`design-basis.md`（設計要有依據）、`explain-simply.md`（說明要簡單易懂）、`rules-location.md`（共用的規則要放在這裡）、`auto-commit-push-mr.md`（commit、push、開 MR、合併 MR 由 Claude 直接做）
- **memory** — 5 個專案共 41 個 memory，目錄名是專案路徑編碼出來的 slug
- **memory/C--Users-02172/** — 不在任何專案目錄下開 Claude Code 時（cwd 是 home）用的 memory，
  放跨專案的通用規則：commit 訊息風格、對外文件用語（不用棘輪等行話）。
  slug 是 home 路徑編出來的，所以**另一台機器的 Windows 帳號也要是 `02172`** 才會對上

專案自己的 `CLAUDE.md`（`D:\01. Project\...\CLAUDE.md`）不在這裡，
它跟著各專案的 repo 走。

使用者層級的 `~/.claude/CLAUDE.md` 不再使用。它是單一檔案，不能用 junction 同步，
原本的內容已經搬到 `rules/`（`~/.claude/rules/` 裡的檔案作用跟它相同）。
所有專案共用的新規則，在 `rules/` 新增一個 `.md` 檔；程式寫法的規則寫進 `skills/coding-rules`，設計依據的規則寫進 `rules/design-basis.md`。

## 程式寫法規則、設計依據、fw-review

`coding-rules`、`fw-review` 兩個 skill 和 `rules/design-basis.md` 在 2026-11-04 曾搬到 `ci/firmware-workflow`
做成 plugin `firmware`；2026-11-05 使用者決定 workflow 不放 skill、skill 只給自己用，全部搬回這裡，不再使用 plugin。

`design-basis.md` 放在 `rules/`，每次對話開始自動載入。`coding-rules` 的兩個 hook 寫在 `settings.json`：
寫檔前確認已載入規定的 skill（PreToolUse，`skills/coding-rules/hooks/require_coding_rules.py`：`.c`／`.h` 要 `coding-rules`、`tdd`，再加 `coding-rules-production` 或 `coding-rules-test`（依 `.coding-rules.json` 的 `test_dirs` 判斷），給人看的 `.md` 要 `humanizer-zh-tw`，範圍見 `rules/docs-humanizer.md`；測試在同一個資料夾的 `test_require_coding_rules.py`）、
改完檢查禁用函式與排版（PostToolUse，`skills/coding-rules/hooks/check_after_edit.py`）。手動加的話，下面這段放進 `"hooks"`：

```json
"PreToolUse": [
  {
    "matcher": "Edit|Write",
    "hooks": [
      {
        "type": "command",
        "command": "f=\"$HOME/.claude/skills/coding-rules/hooks/require_coding_rules.py\"; [ -f \"$f\" ] && python \"$f\"",
        "timeout": 30
      }
    ]
  }
],
"PostToolUse": [
  {
    "matcher": "Edit|Write",
    "hooks": [
      {
        "type": "command",
        "command": "f=\"$HOME/.claude/skills/coding-rules/hooks/check_after_edit.py\"; [ -f \"$f\" ] && python \"$f\"",
        "timeout": 90
      }
    ]
  }
]
```

開出 MR 之後，提醒載入 `ci-fix` 的 hook（PostToolUse，`hooks/remind_ci_fix.py`，比對 Bash 與 PowerShell 的指令）也要加進 `"hooks"`，放在 `"PostToolUse"` 清單裡：

```json
{
  "matcher": "Bash|PowerShell",
  "hooks": [
    {
      "type": "command",
      "command": "f=\"$HOME/.claude/hooks/remind_ci_fix.py\"; [ -f \"$f\" ] && python \"$f\"",
      "timeout": 30
    }
  ]
}
```

測試在 `hooks/test_remind_ci_fix.py`，用 `python -m unittest test_remind_ci_fix` 執行。這個 hook 也會比對 `open_mr.py create`；Windows 上測試要先設 `PYTHONUTF8=1`，否則子行程的輸出編碼和測試讀取的編碼不同，會出現 `UnicodeDecodeError`。

各韌體 repo 的 commit／push 前檢查要另外啟用一次：

```
git config core.hooksPath ~/.claude/skills/coding-rules/githooks
```

`hooks/check_reply_language.py` 是 Stop hook：每一輪回覆結束時，去掉程式碼、網址、路徑後，
有英文字母卻沒有任何中文字，就擋下並要求用台灣繁體中文重寫（`rules/reply-in-chinese.md`
一再被忘記，2026-11-02 加入；只擋整則英文是使用者決定的門檻）。被擋下後重寫的那一次不再檢查。
只檢查每一輪最後一則回覆，分不出簡體與繁體。另外 `settings.json` 設了 `"language": "台灣繁體中文"`，
從系統指示這一層要求中文，補上 hook 檢查不到的進度說明。手動加的話，下面這段放進 `"hooks"`：

```json
"Stop": [
  {
    "hooks": [
      {
        "type": "command",
        "command": "f=\"$HOME/.claude/hooks/check_reply_language.py\"; [ -f \"$f\" ] && python \"$f\"",
        "timeout": 30
      }
    ]
  }
]
```

`hooks/check_mutation_schedules.py` 是 SessionStart hook：開工時查 basestation（排程 5）、bootloader（6）、controller（7、10）的 mutation 排程（controller 有兩個，10 是 `LoRa_Security`），列出狀態，並在排程停用沒標記、標記過期、超過 2 天沒跑、最近一次被取消或失敗、GitLab 查不到時標出「需要處理」（firmware-workflow #17、ADR-0001；排程停了沒人發現已出現兩次）。刻意暫停的排程，在排程描述開頭寫 `[暫停 至 YYYY-MM-DD] 原因`，日期當天有效。測試在 `hooks/test_check_mutation_schedules.py`，用 `python -m unittest hooks/test_check_mutation_schedules.py` 執行。手動加的話，下面這段放進 `"hooks"`：

```json
"SessionStart": [
  {
    "hooks": [
      {
        "type": "command",
        "command": "f=\"$HOME/.claude/hooks/check_mutation_schedules.py\"; [ -f \"$f\" ] && python \"$f\"",
        "timeout": 30
      }
    ]
  }
]
```

`tools/host_test.py` 是韌體專案主機測試的入口（`python tools/host_test.py --repo <路徑> <測試檔名>`、`--red`、`--all`），`fw-test-writer`、`fw-code-writer` 用它建置與跑測試。測試在 `tools/test_host_test.py`。

`tools/open_mutation_issues.py` 依 `test:mutation` 的報告（job 的 artifact `mutation-report.json`）替不符合的 mutant 開 issue（firmware-workflow #18、ADR-0001）：`python tools/open_mutation_issues.py <basestation|bootloader|controller> [--job <id>] [--dry-run]`。`SURVIVED`、`COLLATERAL`、`TIMEOUT` 各開一張，標題帶 `[<mutant id>]`；同 id 已有開著的 issue 不重開，只有已關閉的就開新的並引用舊的。報告讀不到或缺欄位時結束碼是 2，有 issue 開失敗時是 1。需要手動執行，開工時的排程檢查看到 `test:mutation` 失敗，就執行這支。測試在 `tools/test_open_mutation_issues.py`。

`tools/issue_status.py` 列出 repo 每一張開著的 issue 能不能開工、缺什麼（分支 label、`ready`、前置），只讀 GitLab：在 repo 裡執行 `python tools/issue_status.py [--branch <目標分支>] [--priority P1～P4]`。`/issue-implement`、`/issue-triage` 開始時先執行它。GitLab 讀不到時結束碼是 2，不印表。`--check-triaged` 是 `/issue-triage` 收尾的檢查：有 issue 沒分到下一步就列出來，結束碼 1。測試在 `tools/test_issue_status.py`。

## 第一次安裝（新機器）

前提：這台機器已經登入過 Claude Code 一次（`~/.claude` 要存在）。

```powershell
git clone https://10.10.2.6/<namespace>/claude-config.git D:\claude-config
cd D:\claude-config
.\install.ps1 -DryRun   # 先看會做什麼
.\install.ps1
```

裝完重開 Claude Code。`/skills` 應該看得到這個 repo 的二十五個 skill，`/context` 的 Memory files 看得到 `rules/` 裡的檔，
進到對應專案目錄後 memory 也會被讀到。

既有的 `skills` 和 `memory` 目錄不會被直接刪掉，
一律先備份成 `<名稱>.bak.<時間戳>`。確認沒問題後可以自己刪。

## 日常怎麼用

skills、rules 和 memory 是 junction，**在 Claude Code 裡改了就等於改到 repo**，
不用再跑 install.ps1：

```powershell
cd D:\claude-config
git add -A
git commit -m "..."
git push
```

`origin` 有 GitLab 與 GitHub 兩個 push 網址，`git push` 會一次推兩邊。MR 在 GitLab 合併後，執行 `pwsh tools\sync-github.ps1` 讓 GitHub 的 `main` 跟上，並刪掉 GitHub 上已合併的分支。換電腦或重新 clone 後，跑一次 `install.ps1` 補上 push 網址的設定。細節見 `rules/claude-config-github-mirror.md`。

另一台：

```powershell
cd D:\claude-config
git pull
```

pull 完新的 skill、rule 和 memory 立刻生效。唯一的例外是**新專案第一次出現 memory**
時，另一台需要再跑一次 `install.ps1` 幫那個新 slug 建 junction。

`settings.json` 是複製不是連結，每台電腦各自一份。repo 的 `settings.json` 是新電腦的範本，
`install.ps1` 這一步照下圖處理，不會蓋掉本機已有的設定：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart TD
    A{本機有 settings.json？} -->|沒有| B[複製 repo 版]
    A -->|有| C{和 repo 版相同？}
    C -->|相同| D[略過]
    C -->|不同| E{加了 -OverwriteSettings？}
    E -->|沒有| F[保留本機版，列出不一樣的項目]
    E -->|有| G[備份本機版後覆蓋]
```

例如 repo 版多了一支 hook 時，重跑 `install.ps1` 只會列出 `hooks：內容不同`，要自己比對後加進本機的檔。
反過來，改了權限或 hook 也要手動改進 repo 版（規則見 `references/permissions-settings.md`）。不要把整個本機檔複製回 repo：
裡面有只適用那一台的描述。

## 已經裝過的機器：補上 rules

`rules/` 是後來才加的。已經裝過的機器 `git pull` 之後，在 PowerShell 執行一次：

```powershell
# 舊的 CLAUDE.md 內容已經搬到 rules/，先改名備份，免得同一份規則讀兩次（沒有這個檔就略過這行）
Rename-Item "$env:USERPROFILE\.claude\CLAUDE.md" "CLAUDE.md.bak"
New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\rules" -Target D:\claude-config\rules
```

重跑整支 `install.ps1` 也可以：它不會覆蓋本機已有的 `settings.json`。

## 兩個不在 repo 裡的檔案

機敏內容，刻意排除（見 `.gitignore`），新機器要手動補：

| 檔案 | 說明 |
| --- | --- |
| `skills/release-package/keys/AES_function.h` | 韌體 AES 金鑰。`release-package` skill 會先在專案底下找 `AES_function.h`，找不到才用這個 fallback，所以專案裡本來就有的話可以不補。 |
| `memory/<Cubtek-CMC slug>/gitlab-api-token.md` | GitLab PAT。 |

兩個都從 N442 的 `C:\Users\02172\.claude\` 對應位置複製，放到 repo 工作目錄的
對應路徑（`.gitignore` 擋著，不會被 commit 出去）。

如果這台機器本來就有這兩個檔（例如 N442 自己），`install.ps1` 會在建 junction 時
從備份目錄自動把它們補回工作目錄，不用手動處理——只有全新機器才需要手動複製。

## memory 的 slug 規則

Claude Code 把專案的**絕對路徑**做編碼當目錄名：非英數字元（`:`、`\`、
空格、`.`、`_`）各換成一個 `-`，並轉小寫。例如

```
D:\01. Project\02. Hino_500_Heavy
    →  d--01--Project-02--Hino-500-Heavy
```

所以 **D182 上的專案路徑必須跟 N442 一樣**，memory 才會被認到。
路徑不同的話 slug 對不上，memory 等於沒生效——這時候要嘛把專案放到相同路徑，
要嘛手動把 `memory/` 底下的目錄改名成新機器算出來的 slug。

驗證方法：在該專案目錄下開 Claude Code，看 `~/.claude/projects/` 底下
新出現的目錄名是什麼。
