# claude-config

Claude Code 的個人設定（skills、所有專案共用的規則、專案 memory、settings），在 N442 和 D182 之間共用。

## 內容

```
settings.json          →  ~/.claude/settings.json          （複製）
skills/                →  ~/.claude/skills/                （junction）
rules/                 →  ~/.claude/rules/                 （junction）
hooks/                 →  ~/.claude/hooks/                 （junction）
memory/<slug>/         →  ~/.claude/projects/<slug>/memory/（junction）
install.ps1            這支腳本負責上面五件事
references/            不常駐的參考檔，規則裡寫明什麼時候讀（不複製、不 junction，直接讀 D:\claude-config\references\）
```

- **references** — `glab.md`（glab 的環境與指令注意事項，`rules/auto-commit-push-mr.md` 指向它）。放在 `rules/` 外面，才不會每次對話都讀進來

- **skills** — `host-test-framework`、`release-package`、`weekly-report`、`grill-me` 與 `grilling`（逐輪追問計畫或設計，取自 [mattpocock/skills](https://github.com/mattpocock/skills) 的 `skills/productivity/`，已翻成中文；`grill-me` 只能用 `/grill-me` 手動呼叫，內容是轉呼叫 `grilling`）；`ai-coding-terms`；以及同樣取自 mattpocock/skills、保留英文原文未修改的 `diagnosing-bugs`、`research`、`retro`、`tdd`、`codebase-design`、`improve-codebase-architecture`、`to-questionnaire`、`writing-for-agents`、`pr`（MIT 授權，授權聲明在 `skills/LICENSE-mattpocock`；唯一改過的地方是 `improve-codebase-architecture` 拿掉呼叫 `domain-modeling`、寫 `GLOSSARY.md` 與 ADR 的步驟，因為沒有安裝 `domain-modeling`，也避免在團隊 repo 建立這兩種檔案；`retro`、`improve-codebase-architecture`、`to-questionnaire` 只能用 `/` 指令手動呼叫）
- **rules** — 所有專案共用的規則，每次對話開始都會讀：`coding-rules-skill.md`（`firmware:coding-rules` skill 的用法）、`explain-simply.md`（說明要簡單易懂）、`rules-location.md`（共用的規則要放在這裡）、`auto-commit-push-mr.md`（commit、push、開 MR、合併 MR 由 Claude 直接做）
- **memory** — 5 個專案共 41 個 memory，目錄名是專案路徑編碼出來的 slug
- **memory/C--Users-02172/** — 不在任何專案目錄下開 Claude Code 時（cwd 是 home）用的 memory，
  放跨專案的通用規則：commit 訊息風格、對外文件用語（不用棘輪等行話）。
  slug 是 home 路徑編出來的，所以**另一台機器的 Windows 帳號也要是 `02172`** 才會對上

專案自己的 `CLAUDE.md`（`D:\01. Project\...\CLAUDE.md`）不在這裡，
它跟著各專案的 repo 走。

使用者層級的 `~/.claude/CLAUDE.md` 不再使用。它是單一檔案，不能用 junction 同步，
原本的內容已經搬到 `rules/`（`~/.claude/rules/` 裡的檔案作用跟它相同）。
所有專案共用的新規則，在 `rules/` 新增一個 `.md` 檔；程式寫法的規則、設計依據的規則則寫進 `firmware` plugin。

## firmware plugin（程式寫法規則、設計依據、fw-review）

`coding-rules` skill、它的 hook 和 `design-basis.md` 在 2026-11-04 搬到團隊共用的
`ci/firmware-workflow`，做成 Claude Code plugin `firmware`，同事也用同一份。這裡不再保留副本。

repo 的 `settings.json` 已經登記 marketplace 並啟用 plugin（`extraKnownMarketplaces`、`enabledPlugins`，
`autoUpdate` 打開），`install.ps1` 複製過去後，下次開 Claude Code 會自動 clone 並安裝。
新機器的 `~/.claude/settings.json` 如果已經有自己的設定、不想被覆蓋，改在 Claude Code 裡執行：

```
/plugin marketplace add git@10.10.2.6:ci/firmware-workflow.git
/plugin install firmware@firmware-workflow
```

前提：這台機器的 SSH 金鑰不用輸入密碼就能連 `10.10.2.6`（`ssh -T git@10.10.2.6` 會回 `Welcome to GitLab`）。
plugin 的 hook（改 `.c`／`.h` 前確認已載入 skill、改完檢查）由 plugin 自己提供，`settings.json` 不用再寫。
各韌體 repo 的 commit／push 前檢查要另外啟用一次：

```
git config core.hooksPath ~/.claude/plugins/marketplaces/firmware-workflow/plugins/firmware/skills/coding-rules/githooks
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
        "timeout": 10
      }
    ]
  }
]
```

## 第一次安裝（新機器）

前提：這台機器已經登入過 Claude Code 一次（`~/.claude` 要存在）。

```powershell
git clone https://10.10.2.6/<namespace>/claude-config.git D:\claude-config
cd D:\claude-config
.\install.ps1 -DryRun   # 先看會做什麼
.\install.ps1
```

裝完重開 Claude Code。`/skills` 應該看得到這個 repo 的十五個 skill，加上 `firmware` plugin 的兩個（`firmware:coding-rules`、`firmware:fw-review`），`/context` 的 Memory files 看得到 `rules/` 裡的檔，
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

另一台：

```powershell
cd D:\claude-config
git pull
```

pull 完新的 skill、rule 和 memory 立刻生效。唯一的例外是**新專案第一次出現 memory**
時，另一台需要再跑一次 `install.ps1` 幫那個新 slug 建 junction。

`settings.json` 是複製不是連結，改過之後要手動複製回 repo：

```powershell
Copy-Item "$env:USERPROFILE\.claude\settings.json" D:\claude-config\settings.json
```

## 已經裝過的機器：補上 rules

`rules/` 是後來才加的。已經裝過的機器 `git pull` 之後，在 PowerShell 執行一次：

```powershell
# 舊的 CLAUDE.md 內容已經搬到 rules/，先改名備份，免得同一份規則讀兩次（沒有這個檔就略過這行）
Rename-Item "$env:USERPROFILE\.claude\CLAUDE.md" "CLAUDE.md.bak"
New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\rules" -Target D:\claude-config\rules
```

不要為了這件事重跑整支 `install.ps1`：它會用 repo 的 `settings.json` 覆蓋本機的檔案，
本機才有的設定（例如 hook）會不見，只留在 `.bak` 備份裡。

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
