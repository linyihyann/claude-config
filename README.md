# claude-config

Claude Code 的個人設定（skills、專案 memory、settings），在 N442 和 D182 之間共用。

## 內容

```
settings.json          →  ~/.claude/settings.json          （複製）
skills/                →  ~/.claude/skills/                （junction）
memory/<slug>/         →  ~/.claude/projects/<slug>/memory/（junction）
install.ps1            這支腳本負責上面三件事
```

- **skills** — `host-test-framework`、`release-package`、`weekly-report`、`coding-rules`（所有專案共用的程式寫法規則）
- **memory** — 5 個專案共 41 個 memory，目錄名是專案路徑編碼出來的 slug
- **memory/C--Users-02172/** — 不在任何專案目錄下開 Claude Code 時（cwd 是 home）用的 memory，
  放跨專案的通用規則：commit 訊息風格、commit/push 前要先確認、對外文件用語（不用棘輪等行話）。
  slug 是 home 路徑編出來的，所以**另一台機器的 Windows 帳號也要是 `02172`** 才會對上

專案自己的 `CLAUDE.md`（`D:\01. Project\...\CLAUDE.md`）不在這裡，
它跟著各專案的 repo 走。

使用者層級的 `~/.claude/CLAUDE.md` 也不在這裡。它只寫 `coding-rules` skill 的用法：
寫程式前先載入、程式寫法的規則寫進這個 skill、改 `.c`／`.h` 只用 Edit／Write。
新機器要自己補上這個檔。

`coding-rules` 搭配一個 hook（`skills/coding-rules/hooks/require_coding_rules.py`）：
用 Edit／Write 改 `.c`／`.h` 之前，這次對話沒有載入過 `coding-rules` 就擋下。
hook 的設定只在本機的 `~/.claude/settings.json`，repo 裡的 `settings.json` 沒有，
新機器要自己把下面這段加進 `~/.claude/settings.json`：

```json
"hooks": {
  "PreToolUse": [
    {
      "matcher": "Edit|Write",
      "hooks": [
        {
          "type": "command",
          "command": "python \"C:/Users/02172/.claude/skills/coding-rules/hooks/require_coding_rules.py\"",
          "timeout": 10
        }
      ]
    }
  ]
}
```

## 第一次安裝（新機器）

前提：這台機器已經登入過 Claude Code 一次（`~/.claude` 要存在）。

```powershell
git clone https://10.10.2.6/<namespace>/claude-config.git D:\claude-config
cd D:\claude-config
.\install.ps1 -DryRun   # 先看會做什麼
.\install.ps1
```

裝完重開 Claude Code。`/skills` 應該看得到四個 skill，
進到對應專案目錄後 memory 也會被讀到。

既有的 `skills` 和 `memory` 目錄不會被直接刪掉，
一律先備份成 `<名稱>.bak.<時間戳>`。確認沒問題後可以自己刪。

## 日常怎麼用

skills 和 memory 是 junction，**在 Claude Code 裡改了就等於改到 repo**，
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

pull 完新的 skill 和 memory 立刻生效。唯一的例外是**新專案第一次出現 memory**
時，另一台需要再跑一次 `install.ps1` 幫那個新 slug 建 junction。

`settings.json` 是複製不是連結，改過之後要手動複製回 repo：

```powershell
Copy-Item "$env:USERPROFILE\.claude\settings.json" D:\claude-config\settings.json
```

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
