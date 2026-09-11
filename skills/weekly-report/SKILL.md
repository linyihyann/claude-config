---
name: weekly-report
description: 產出每週週報（對外 xlsx + 自用 Notion 格式詳細版 md），並同步更新 D:\00. To-do List 的待辦清單。內容從各 repo 的 git log、發行產物與本週新增文件蒐集而來。Use whenever the user asks to 做週報 / 寫週報 / 產出週報 / 整理這週做的事 / weekly report, or asks what was done this week, what is left to do, or to update the to-do list.
---

# 週報產出

每週五產兩份，內容同源、深度不同。**先蒐集再寫，不要憑印象填。**

| 產物 | 位置 | 命名 |
|---|---|---|
| 對外週報 | `D:\03. Documents\01. Weekly Report\` | `週報_軟體開發部_林義晏_<YYYYMMDD>.xlsx` |
| 自用詳細版 | `D:\03. Documents\00. Report for myself\` | `Weekly Report_W<ISO週數>_<YYYYMMDD>.md` |
| **待辦清單** | **`D:\00. To-do List\`** | **`To-do List.md`（活文件，就地更新）** |

> **要做的事一律放 `D:\00. To-do List\`，Notion 格式。** 週報寫的是「做了什麼」與
> 「下週打算做什麼」，兩者都是**當週的快照**；待辦清單是**當前狀態**，兩件事不一樣。
> 每次做完週報都要把待辦清單同步更新。

> **對外週報是 .xlsx 不是 .docx**，即使指令說 docx 也一樣 —— 那個資料夾裡每一份都是 xlsx，
> 內容是一張表格不是文件。要照範本走就得是 xlsx。若使用者確實要 docx，先問清楚再轉。

---

## 步驟

### 1. 界定週期

上一份週報的日期**隔天** ～ 今天。上週報告當天的 commit 已經計入上週，不要重複。

```powershell
Get-ChildItem "D:\03. Documents\01. Weekly Report" | Sort-Object Name -Descending | Select-Object -First 3 Name
python -c "import datetime; print(datetime.date.today().isocalendar())"   # 取 ISO 週數
```

### 2. 蒐集本週做過的事

按可信度排序，**四個都要看**：

1. **各 repo 的 git log** —— 主要來源。用
   `git -C "<repo>" log --since="<起日>" --no-merges --pretty=format:"%ad | %h%n%s%n%b" --stat`

   > **一定要看 commit body，不能只看標題。** 這些 repo 的 body 寫了完整的根因、
   > 實測數字與取捨理由，週報裡最有價值的內容幾乎都在那裡，標題只有一句結論。

2. **產出物時間戳** —— `<專案>/docs/Release Version/`、`D:\03. Documents\02. Controller Release\`。
   發行、SAP、manifest、測試報告的 mtime 說明哪一天交付了什麼。

3. **本週新增／修改的專案文件** —— 發行流程、移植說明、runbook、README。
   這些常常是整週最主要的產出，但 git log 標題只會寫「文件：…」。

4. **`~/.claude/skills/` 與 `~/.claude/projects/` 的 mtime** —— 交叉比對本週動過哪些專案，
   用來檢查有沒有漏掉某條工作線。

> ⚠️ **檔案 mtime 不能用來判斷工作發生的時間。** git checkout / rebase 會把整包檔案的
> mtime 刷成同一個時刻 —— 一個 2026-08-28 進版控的專案，裡面每個檔案看起來都是那天改的。
> 判斷時間要用 commit date；mtime 只對**沒有進版控的產出物**（發行檔、文件）有意義。

### 3. 要掃哪些 repo

`.git` 藏在不同深度，直接用這張表比每次搜尋快。掃之前先確認路徑還在。

| Repo | 對應週報列 |
|---|---|
| `D:\01. Project\01. Cubtek_CMC\02. Source Code` | 依內容分流：產品端（雷達協定／需求／實車）→ **1 為昇科**；CI／runner／工具鏈 → **3 控制器** |
| `D:\01. Project\02. Hino 500 Heavy` | **2 Hino 500 Heavy 控制器** |
| `D:\01. Project\00. Mario\01. Source Code\94A010_BUS_77G` | **3 控制器**（重構計畫） |
| `D:\01. Project\00. Mario\01. Source Code\S32DS_VS_94G002_bootloader` | **3 控制器** |
| `D:\01. Project\98. firmware-workflow` | **3 控制器**（工作流導入計畫與跨專案的流程規範，純文件 repo） |

> ⚠️ **HINO 有兩份 clone，同 remote（`controller-hino-500-heavy`）。**
> 掃 `D:\01. Project\02. Hino 500 Heavy`——那是現在在動的那份。
> `00. Mario\01. Source Code\01. Cub\94A010_AIM車隼_HINO\...` 那份停在 `ae2d1d3`（2026-08-28 首次進版控），
> **不要掃它，也不要兩份都掃**（會重複計算）。兩份的去留還沒決定，見待辦清單。
> 每次掃之前先 `git -C <兩份> log --oneline -1` 確認哪一份比較新，別照抄這張表。

新專案會出現，所以每次仍要跑一次
`Get-ChildItem "D:\01. Project" -Directory -Recurse -Depth 6 -Filter ".git" -Force` 補漏。

> **掃到的 repo 對不到上表任何一列時，就在週報新增一列**（見「表格格式」）。
> 不要硬塞進現有列——塞進去之後那一列會同時代表兩個產品，讀的人分不出來，
> 而且下一次排下週規劃時會找不到它的 backlog 該掛在哪。

### 4. 排下週規劃

**下週要做什麼由兩份 backlog 決定，不是憑感覺列。順序是固定的：**

| 順序 | 文件 | 對應週報列 |
|---|---|---|
| 最先 | `D:\01. Project\98. firmware-workflow\workflow-adoption-plan.md`（repo `ci/firmware-workflow`，2026-09-11 起） | **3 控制器**（工作流導入：HIL 測試台、發版鏈、審查規則） |
| 再來 | `...\Cubtek_CMC\02. Source Code\S32DS_VS_94G002_1u03\docs\ci-standardization.md` | **3 控制器**（CI／基礎建設） |
| 最後 | `...\94A010_BUS_77G\docs\refactor_plan.md` | **3 控制器**（94A010_BUS_77G 重構） |

**2026-09-14 到 10-08 這一個月，先照 `workflow-adoption-plan.md` §三的週表排；它排不滿的時間才進
`ci-standardization.md`，那份全部做完才進 `refactor_plan.md`。**
三份 backlog 都掛在第 3 列，所以那一列的「下週」是這個排序的直接產物。

**第 1 列（為昇科）與第 2 列（Hino）沒有 backlog 文件**——前者由客戶需求驅動，
後者跟著發行與 onboarding 走。那兩列的「下週」要從本週的 commit 與未完項推，不是從 backlog 抄。

排的時候：

0. **先讀 `workflow-adoption-plan.md` §三的週表與 §九最後一列（估時太緊時砍的順序）**——
   整份不到 30KB，可以整份讀。§十是月底要對的驗收清單，§附錄 D 是每週五要對的四個問題。
1. **讀 `ci-standardization.md` §十一「後續順序」** —— 那張表已經排好順位並寫了理由，
   照著走。注意**未排號的項目不代表不重要**：`.gitlab-ci.yml` 去專案化沒有編號，
   但文件明寫「做④之前要收掉」，所以它其實排在 ③④ 前面。
2. **檢查擋關關係，別排被擋住的**。目前已知：③ 要等 ④；⑥ 要等第二台 runner
   （2026-08-25 除役 N442 後只剩一台）；④ 要等 `.gitlab-ci.yml` 去專案化。
3. **一週抓 5 個工作天，別排超過。** 排不下就明講排不下——「CI 標準化下週不會全部完成，
   所以重構下週不啟動」是有用的資訊，硬塞成「全部都做」不是。
4. **把「不排入的理由」也寫進去。** 沒寫的話下週會從頭再爭論一次同樣的事。
5. **`refactor_plan.md` 開新項目之前，先收尾已完成卻沒結案的**——未推送的 commit、
   標著「待上機驗證」的項目。那些成本低、風險比新項目高（文件寫「已完成」但成果沒有備份）。
6. 兩份 backlog 都很長（`refactor_plan.md` 133 項），**不要整份讀進來**：
   `ci-standardization.md` 讀 §六 與 §十一，`refactor_plan.md` 讀開頭的「總覽」表格
   （用 `offset`/`limit`，整檔 312KB 超過單次讀取上限）。

### 5. 找出沒記在文件裡的待處理事項

**掃 git 狀態，不要只掃文件。** 實測發現：漏掉的幾乎不是「忘記要做什麼」，
而是**「做完了但沒有收尾」**——沒推送、沒驗證、沒清掉、沒決定。文件記得到前者，記不到後者。

對每個 repo 跑：

```powershell
git -C "<repo>" status --porcelain              # 未提交的改動
git -C "<repo>" stash list                      # 忘在 stash 裡的
git -C "<repo>" log --oneline "@{u}..HEAD"      # 已 commit 但沒推送 ← 最常中
git -C "<repo>" branch --no-merged master       # 沒合併回去的分支
```

再補三種文件層的：

- 文件裡的未勾選項：`^\s*[-*]\s*\[ \]`
- 文件裡的自承缺口：`尚未實作|還沒做|目前只能手動|無人知道|未決事項|待 Day|待上機|待 PM`
- 程式碼標記：`TODO|FIXME|XXX|HACK|TBD`（這個專案很少，兩三筆而已，別指望它）

最後檢查**同一個 repo 有沒有第二份 clone**（`D:\01. Project` 底下掃 `.git`）——
同名的 Eclipse 專案有多份時，IDE 很容易建置到別份副本。

把結果整理成表放進自用詳細版，標上風險高低與建議動作；其中該排進下週的，同步寫進 §4。

### 6. 更新待辦清單 `D:\00. To-do List\To-do List.md`

**這是活文件，就地更新，不要另存日期版本**——同一件事散在十個檔案裡的待辦清單沒有人會看。
Notion 格式：checkbox、表格、`>` callout。

這個資料夾同時放著兩份 backlog 來源（`ci-standardization.md`、`refactor_plan.md`），
它們是 repo 裡那兩份的副本。**改的時候以 repo 那份為準**，並順手比對兩邊有沒有漂掉
（`Get-FileHash -LiteralPath`）。

固定區塊，順序不要換：

| 區塊 | 放什麼 |
|---|---|
| 🔥 本週（W##） | §4 排出來的下週規劃，逐項 checkbox，附估時與依據 |
| ⚠️ 未結案 | §5 掃出來的、不在任何文件裡的項目，標風險高低 |
| ⏸ 被擋住／等條件 | **連同「擋住它的是什麼」與「解除條件」一起寫**，否則每週會重新爭論一次 |
| 📋 排在後面 | 下一批候選，依成本／風險排序 |
| ❓ 等別人 | 卡在 PM／客戶／其他人身上的 |
| 來源文件 | 兩份 backlog 的位置與「該讀哪一節」 |
| ✅ 已完成 | 完成的移到這裡並標日期，**不要直接刪**——之後查「這件事什麼時候做的」會用到 |

每一項都要能追回來源（`ci-standardization.md` §幾、`refactor_plan.md` #幾、或哪一次掃描發現）。

### 7. 產出對外 xlsx

寫一份 spec.json 交給腳本：

```powershell
python "$env:USERPROFILE\.claude\skills\weekly-report\scripts\build_weekly_xlsx.py" spec.json --check
python "$env:USERPROFILE\.claude\skills\weekly-report\scripts\build_weekly_xlsx.py" spec.json
```

```json
{
  "date": "20260828",
  "rows": [
    {"status": "已開案", "project": "為昇科\nCMC DH 控制器", "owner": "林義晏",
     "content": "本週：\n1. ...\n\n下週：\n1. ...", "milestone": "", "note": ""},
    {"status": "未立案", "project": "控制器", "owner": "林義晏", "content": "..."}
  ]
}
```

腳本會自己抓資料夾裡日期最新那份當範本，**只重寫 sharedStrings 與 sheetData**，
其餘 zip entry 逐位元組原樣寫回 —— 樣式、欄寬、框線、列印設定全部保留。
列高依行數自動算（15.75pt/行）。`#` 欄自動編號。寫入後會讀回驗證。
同名檔案預設不覆蓋（要取代加 `"overwrite": true`）。

只有兩三格要改時，直接改也可以，但務必用同樣的手法（複製範本 → 換字串 → 調列高），
不要用 openpyxl 之類的套件重寫，那會掉樣式。

### 8. 產出自用詳細版 md

Notion 格式：表格、`>` callout、`- [ ]` checkbox、code block。
收錄對外版塞不下的東西 —— **踩過的坑與根因、實測數據、取捨理由**、
§5 掃出來的未記錄事項表，最後放一段「本週學到的事」。

第一行標題與檔名一致：`# W35 週報（詳細版）`。

---

## 表格格式

欄位：`開案狀態 | # | 專案名稱 | 擔當vs團隊成員 | 本週進度vs下週規劃 | 檢核點/里程碑 | 備註`

目前三列（`#` 依序遞增；2026-08-28 起由兩列拆成三列）：

| # | 開案狀態 | 專案名稱 | 涵蓋 | backlog |
|---|---|---|---|---|
| 1 | 已開案 | 為昇科<br>CMC DH 控制器 | Cubtek_CMC 的**產品端**工作（雷達協定、需求、實車） | 無，客戶需求驅動 |
| 2 | 已開案 | Hino 500 Heavy<br>控制器 | HINO 500 重型：發行流程、測試框架、版本交付、CI onboarding | 無，跟著發行走 |
| 3 | 未立案 | 控制器 | Mario 線的控制器：`94A010_BUS_77G` 重構計畫，**以及跨專案的 CI／runner／工具鏈／標準化** | `ci-standardization.md`→`refactor_plan.md` |

> **CI 與基礎建設一律歸第 3 列「控制器」，不要放進為昇科那列**——即使程式碼住在
> Cubtek_CMC repo 裡。第 1 列只放那個產品自己的進度，所以它**可以整列空白**
> （2026-08-28 就是：那週 CMC 的工作全是 CI 基礎建設）。

### 這張表不是固定的：沒對到的專案就新增一列

**掃到的工作對不到上面任何一列時，加一列，不要硬塞。** 判準是「讀的人會不會把兩件事
搞混」——同一列同時代表兩個產品，讀的人分不出哪句話在講哪個，排下週時也找不到
backlog 該掛哪裡。

新增一列要決定四件事：

| 欄 | 怎麼填 |
|---|---|
| 開案狀態 | 有正式立案就 `已開案`，內部推動的是 `未立案` |
| # | 接在最後，前面的編號不要動 |
| 專案名稱 | 用**別人認得的產品名**，不是 repo 名或資料夾名（`Hino 500 Heavy 控制器`，不是 `94A010_BUS_77G_20260504_...`） |
| 涵蓋／backlog | 寫進上面那張表，並在 §3 的 repo 表補一行對應，否則下週會再問一次同樣的問題 |

新增之後**把 §3 repo 表與 §4 backlog 表一起更新**——三張表描述同一件事，
漏改一張就會像 2026-08-28 那樣互相矛盾。

E 欄的寫法：

```
本週：
1. 大項
   1.1 子項
2. 大項

下週：
1. ...

待辦事項：          ← 有才寫，例如卡在別人身上的事
1. ...
```

### ⚠️ 這一份要**簡單扼要**，細節放自用版

> 讀的人是別人，只需要知道**這週完成了哪些事、重點是什麼**。

| | 標準 |
|---|---|
| 每格長度 | **12～17 行**。2026-08-28 寫到 31／34 行被退，7 月到 8 月的歷史值是 12～26 行 |
| 本週 | 一項一行，帶得出結果的就給數字（`56.9 分 → 8.7 分`、`八個 job 全綠 201 秒`） |
| 下週 | **短句就好**——「移植測試框架」「接上 CI，跑過測試」「.gitlab-ci.yml 去專案化」這種長度 |
| 不要寫 | 根因、取捨理由、踩過的坑、`①②③` 這種只有自己看得懂的編號、「不排入 X 因為 Y」 |

那些被砍掉的內容不是丟掉，是**放到自用詳細版與待辦清單**——三份文件的分工是
「別人要知道的／我要記得的／我要做的」。

**每一條要能對到證據**（commit、產出檔、文件），數字要是實測值不要估。
上週列在「待辦事項」而本週沒有 commit 觸及的，原樣留著，不要當作已完成。
某個專案本週真的沒有進度，**該列就留空**，不要硬湊。

---

## 陷阱

- **PowerShell 對含 `[` `]` 的檔名**（例如發行產物 `[260826][a]...srec`）**一定要 `-LiteralPath`**，
  否則 `Get-FileHash` / `Copy-Item` / `Get-Content` 會安靜地對不到檔案、不報錯。
- **Python 輸出中文時用 PowerShell 跑**，Bash 工具的輸出會變成亂碼。
- 範本資料夾可能有 Excel 開啟時產生的 `~$` 暫存檔，選範本時要排除（腳本已處理）。

### 使用者手動編輯過之後，再去改那份檔案

**這是最容易安靜出錯的一段。** Excel 一存檔就會改寫整包 zip，兩件事會讓字串比對落空：

| 現象 | 後果 |
|---|---|
| 儲存格內換行由 `\n` 變成 **`\r\n`** | 用 `\n` 寫的比對字串一條都不會中 |
| 編輯過的格子變成 **rich text**（`<si><r><t>…</t></r><r><rPr>…`） | 只找 `<si><t>` 的正規表示式抓不到 |

所以：**比對前把 `\r\n` 正規化成 `\n`，並把一格內所有 `<t>` 串起來再比**；寫回時
沿用檔案現況的換行（`"\r\n" if "\r\n" in ss else "\n"`）。

rich text 的 `<rPr>` 通常只是編輯痕跡（實測是 `Microsoft JhengHei UI` vs 儲存格本身的
微軟正黑體，同樣 12pt 黑色），合併回單一 `<t>` 反而跟其他格一致——但**動之前先比對
`styles.xml` 的基礎字型**，確認不是刻意套的格式。

改別人動過的檔案時，**不要用 `build_weekly_xlsx.py` 整份重建**（它會用自己的 style
規則覆蓋掉手調過的地方），改成只替換目標 `<si>` 的外科式修改，並加一道
「換掉的格數不等於預期就中止、不寫入」的防呆。
