---
name: weekly-report
description: 產出每週週報（對外 xlsx，只產這一份）。不修改待辦清單 To-do List.md。內容從各 repo 的 git log、發行產物與本週新增文件蒐集而來。Use whenever the user asks to 做週報 / 寫週報 / 產出週報 / 整理這週做的事 / weekly report, or asks what was done this week or what is left to do.
---

# 週報產出

每週五產一份 xlsx。**先蒐集再寫，不要憑印象填。**

| 產物 | 位置 | 命名 |
|---|---|---|
| 對外週報 | `D:\03. Documents\01. Weekly Report\` | `週報_軟體開發部_林義晏_<YYYYMMDD>.xlsx` |

> **只產出上表的對外 xlsx，不另存 md。**
> 根因、取捨、未收尾事項等細節寫在回覆裡給使用者看。

> **週報的產物只放在 D 槽，不進任何 git repo、不上 GitLab**（Louis 2026-09-11 指示）。
> 蒐集資料時讀 repo，產出時不寫回 repo。

> ⚠️ **D182 沒有 `01. Weekly Report`**（2026-10-02 實測）。
> 使用者會把當週要交的 xlsx 放在 `00. Report for myself`（2026-10-02 那份已填好其他列），
> 在那一份上做外科式修改（見最後一節），不要用 `build_weekly_xlsx.py` 重建。
> 當週還沒有使用者提供的 xlsx 時（2026-10-08）：複製上週交出的那份成新日期的檔名，只替換「智慧號誌」那一格；
> C2 那一格清成空白的「本週：／下週：」讓使用者填（不要留上週的內容），沒有進度的列維持原樣。

> **對外週報是 .xlsx 不是 .docx**，即使指令說 docx 也一樣 —— 那個資料夾裡每一份都是 xlsx，
> 內容是一張表格不是文件。要照範本走就得是 xlsx。若使用者確實要 docx，先問清楚再轉。

> **每一列都用「本週：做了什麼 → 效益」加上「下週目標」**（使用者 2026-11-05 指示）。
> 寫法見〈內容結構〉。

> **寫進 xlsx 的文字，寫入前先載入 `humanizer-zh-tw` 潤飾**（使用者 2026-11-20 指示）。
> 週報是 xlsx，不在 `rules/docs-humanizer.md` 的「給人看的 .md」範圍，所以另外寫在這裡。
> 潤飾時保留數字、指令碼、檔名與 commit 對應的事實；每一項要讓讀的人看懂
> 做了什麼、為什麼做、帶來的成效（見記憶 `plain-language-writing`）。
> 回覆裡列給使用者看的草稿，也先潤飾過再貼。

> **內容先給使用者看過、確認沒問題，才寫入 xlsx**（使用者 2026-11-27 指示）。
> 順序：蒐集 → 在回覆裡列出每一列的草稿（本週、下週目標）與下週不排入的理由 → 等使用者確認或修改 →
> 才複製範本、寫入檔案。使用者提出修改時，改完再列一次，不先寫入。
> 原因：2026-11-27 那次先寫入再給使用者看，使用者指出第 7～9 項看不出為什麼做、成效是什麼，
> 前後改寫三次，每次都要重寫檔案，檔案被 Excel 開著時還寫入失敗。
> **xlsx 的內容不寫 issue 編號**（`#24`、`#86～#88` 這類都不寫，使用者 2026-11-27 指示）。
> 編號對讀週報的人沒有意義；要對照 issue 時，編號只寫在回覆裡（排程、不排入理由、未收尾事項）。
> 草稿每一項檢查：不懂這個專案的人看得出為什麼做、成效是什麼；沒有行話（模組、計數器、解封這類詞要換成白話）；
> 還沒上實機或還沒接進產品的，寫明「尚未」。

> **用詞一律台灣習慣**，不用中國大陸或香港說法。常踩的：模板→template／範本、清零→歸零、
> 復位→復歸、代碼→程式碼、數據→資料、服務器→伺服器、內存→記憶體、固件→韌體、
> 質量→品質、默認→預設、調試→除錯、循環→迴圈／輪流、優化→最佳化、支持→支援、
> 通過（by means of）→用／經由、實現→實作、視頻→影片、信息→資訊。
> 英文術語不要硬翻，直譯出來看不懂的（板凳版、檯面上）就換成講得通的中文或保留英文。

> **不用口語比喻與行話**（2026-09-15 起，Louis 逐條指定）。
> 一律換成中性、直述的說法：
> 棘輪→寫「誰來擋、什麼條件」（「MISRA 違規數多於前一版就 FAIL」）、
> 閘門→寫它檢查什麼（「三道閘門」→「編譯、測試、格式檢查」；「漂移閘門」→「副本被改過會 FAIL」）、
> 坑／踩坑→問題／遇過的問題、砍→延後／取捨、插隊→因 X 必須優先處理、
> 抓到→發現、缺陷→問題、打 tag／打版號→建立版本標記／自動發版、
> 抽成→獨立成／集中到、上機／排上機→燒進板子實測、訊框→封包、
> 硬撐→照原排程繼續、放寬→改成允許、吃掉→佔用、模板契約→template 格式檢查（或寫「格式不符就 FAIL」）、
> 打包→組成封包（訊號）／產生發行檔（出貨）／合併進同一個 byte（位元）。
> 反方向：工程師本來就懂的縮寫直接用（CRC、CAN、DBC、MISRA、HAL、CI/CD、MR），不硬翻成「檢核碼」。
> 通則：對外文件裡的每個詞先問「主管看得懂嗎」，看不懂就換成「它做了什麼」。

---

## 步驟

### 1. 界定週期

上一份週報**完成的時間** ～ 現在（2026-10-08 使用者指定：「從上週五 1 點後開始整理，整理到現在時間」）。
上週報告寫完之後才做的 commit（例如 10/02 下午的 9 筆）沒有計入上週，要算進本週；寫完之前的已計入上週，不要重複。
完成時間看上一份 xlsx 的 mtime，或直接問使用者。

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
| `D:\01. Project\01. Cubtek_CMC\02. Source Code` | 依內容分流：產品端（雷達協定／需求／實車）→ **1 為昇科**；CI／runner／工具鏈／**測試框架** → **3 控制器** |
| `D:\01. Project\02. Hino 500 Heavy` | 同樣分流：產品端（發行、實車）→ **2 Hino**；CI／**測試框架** → **3 控制器** |
| `D:\01. Project\99. ci-common`（remote 2026-09-09 起是 **`ci/ci-common`**） | **3 控制器**（共用 CI repo，2026-08-31 建立） |
| `louis/ci-runner`（⚠️ **本機沒有 clone**） | **3 控制器**（D182 機器層，2026-09-03 由 ci-common `git subtree split` 分出） |
| `D:\01. Project\00. Mario\01. Source Code\94A010_BUS_77G` | **3 控制器**（重構計畫） |
| `D:\01. Project\00. Mario\01. Source Code\S32DS_VS_94G002_bootloader` | **3 控制器**（⚠️ 2026-09-04 起：**這個 repo 沒有 remote**） |
| `D:\01. Project\98. firmware-workflow`（⚠️ 2026-09-11 實測**資料夾是空的**，repo 只在 GitLab `ci/firmware-workflow`） | **3 控制器**（工作流導入計畫與跨專案的流程規範，純文件 repo） |
| `D:\01. Project\smart-road-active-warning-system_controller`（remote `Enni/smart-road-active-warning-system_controller`，工作分支 `mqtt_issue`，A/B 用 `AB_Bank`） | **4 智慧號誌**（2026-10-02 加進這張表。⚠️ `D:\01. Project\V3_nonTrustZone` 是同一個 remote 的舊 clone，停在 9/03，不要掃。`D:\01. Project\smart-road-active-warning-system_controller_AB` 是同一個 repo 的 worktree（`AB_Bank`），用 `git log --all` 掃主 repo 就涵蓋，不要重複計算） |
| `D:\01. Project\smart-road-active-warning-system_basestation`（remote `Enni/smart-road-active-warning-system_basestation`，工作分支 `AB_Bank`） | **4 智慧號誌**（智慧號誌的基地台，2026-11-09 加進這張表） |
| `D:\01. Project\smart-road-active-warning-system_bootloader`（工作分支 `AB_Bank`，2026-10-05 起有原始碼） | **4 智慧號誌**（A/B bank 的 bootloader 端。2026-10-08 加進這張表；10/02 的 `9bbf486 up to git` 是 owner 的第一筆，不是我們的工作） |

> ⚠️ **本機 clone 會落後遠端，而且不會告訴你。** 2026-09-11 實測 `99. ci-common` 本機停在 v2.5.1，
> 遠端 `main` 已到 v3.2.0（差 15 版、兩天的工作）；`Controller_Refactor` 本機的 `origin/master` 也是舊的。
> **每個 repo 掃之前先 `git ls-remote --heads <url>` 跟本機 `git log -1 origin/<預設分支>` 對一次**，
> 對不上就 `git fetch --prune`（只更新 remote-tracking，不動工作樹）或 bare clone 到 scratchpad 讀。
> 讀還沒搬到 issues 的待辦文件（例如 `TEAM-ROLLOUT.md`）也要讀遠端那份，本機那份可能是上週的。

> ⚠️ **Hino 那一列不是整包歸第 2 列**——2026-09-04 實測，Hino repo 那週六筆 commit
> **每一筆都是框架或 CI**，第 2 列因此整列空白。**先看 commit 在做什麼，再決定歸哪一列。**

> ⚠️ **`94A010_BUS_77G` 有兩份 clone，2026-09-11 起已經分岔了**：
> `D:\01. Project\94A010_BUS_77G` 多了 `ci/commit-msg-hook`（已推）與 `ci/commit-msg-and-release-notes`（未推），
> `00. Mario\01. Source Code\94A010_BUS_77G` 停在 `bd0c685`。09-04 那次「五項全同」已不成立。
> **兩份都要掃，但 `master` 上那 10 個未推送的 commit 兩邊都有，只算一次。**
> 另外遠端 `master` 是另一條線（`ece0f7d`，CI 那五筆），不含那 10 個——比對「有沒有推送」要看
> `git ls-remote`，不要信本機的 `origin/master`。

> ⚠️ **`00. Mario\...\01. Cub\94A010_AIM車隼_HINO\...` 那份不要掃**——停在 `ae2d1d3`
> （2026-08-28 首次進版控），與 `02. Hino 500 Heavy` 同 remote。
> 每次掃之前先 `git -C <兩份> log --oneline -1` 確認哪一份比較新，別照抄這張表。

> ⚠️ **判斷「是不是重複 clone」要比五項，不能只看資料夾長得像。**
> 2026-08-28 把 `02. Hino 500 Heavy` 判成 clone 是**錯的**，而且方向危險——照那個建議做
> 會刪掉一個真的專案。它跟 CMC 是**不同 remote、不同歷史**，只是兩邊的 S32DS 專案內部
> 名稱都叫 `S32DS_VS_94G002_1u03`。**remote／root commit／HEAD／commit 總數／檔案數
> 五項全同才算重複。**

新專案會出現，所以每次仍要跑一次
`Get-ChildItem "D:\01. Project" -Directory -Recurse -Depth 6 -Filter ".git" -Force` 補漏。

> ⚠️ **掃本機資料夾抓不到「只存在於 GitLab 的 repo」。** 2026-09-04 就漏了 `louis/ci-runner`
> —— 它 09-03 分家出去，本機從來沒有 clone，所以資料夾掃描完全看不到它。
> **每週補跑一次遠端清單**（唯讀，不會動到任何東西）：
>
> ```powershell
> git ls-remote --heads https://10.10.2.6/louis/ci-runner.git
> git ls-remote --heads https://10.10.2.6/ci/ci-common.git
> git ls-remote --heads https://10.10.2.6/ci/firmware-workflow.git
> git ls-remote --heads https://10.10.2.6/louis/Controller_Refactor.git
> ```
>
> （`ci/ci-runner` 不存在，runner repo 沒有跟著搬進 group。）
> 要看它的 commit 就 `git clone --bare` 到 scratchpad 再 `git log`，不要 clone 進 `D:\01. Project`
> ——那會讓下一週的資料夾掃描把它算成新的工作副本。
> **`git subtree split` 分出去的 repo 前幾個 commit 是搬過去的歷史，會跟來源 repo 重複計算**，
> 只有分家之後的才是新工作（那次只有 `9d90da4` 一個）。

> **掃到的 repo 對不到上表任何一列時，就在週報新增一列**（見「表格格式」）。
> 不要硬塞進現有列——塞進去之後那一列會同時代表兩個產品，讀的人分不出來，
> 而且下一次排下週規劃時會找不到它的 backlog 該掛在哪。

### 4. 排下週規劃

**下週要做什麼由 open issues 決定，不是憑感覺列。** 待辦開在改動所在的 repo；跨 repo 的工作（工作流程、ci-common、測試框架）開在 `ci/firmware-workflow`（2026-11-09 決定，見各 repo 的 `docs/agents/issue-tracker.md`）。讀這幾個專案的 open issues：

| GitLab 專案 | 對應週報列 |
|---|---|
| `ci/firmware-workflow` | **3 控制器** |
| `ci/ci-common` | **3 控制器** |
| `Enni/smart-road-active-warning-system_controller` | **4 智慧號誌** |
| `Enni/smart-road-active-warning-system_bootloader` | **4 智慧號誌** |
| `Enni/smart-road-active-warning-system_basestation` | **4 智慧號誌** |

指令一律用 `glab api`（`ci/ci-common` 的 `glab issue`／`glab mr` 會回 404，見 `D:\claude-config\references\glab.md`），專案路徑的 `/` 寫成 `%2F`：

```bash
glab api "projects/ci%2Ffirmware-workflow/issues?state=opened&per_page=100"
```

回傳的每個 issue 用 `iid`、`title`、`labels`、`description`（找 `## Blocked by`）、`web_url`。

下圖是從 open issues 排出下週的流程：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart TD
    A["一個 open issue"] --> D{"Blocked by 裡<br/>還有 open 的 issue？"}
    D -- 有 --> E["不排；回覆裡寫卡在哪個 issue"]
    D -- 沒有 --> F{"有 P1／P2／P3？"}
    F -- 沒有 --> G["不排；回覆裡請使用者加 label"]
    F -- 有 --> H["依 P1 → P2 → P3 排<br/>同一級照 iid 由小到大"]
    H --> I{"排滿 5 個工作天？"}
    I -- 否 --> H
    I -- 是 --> J["其餘寫進回覆的不排入理由"]
```

- **順序看 label**：`P1` → `P2` → `P3`，取代原本「`workflow-adoption-plan.md` → `TEAM-ROLLOUT.md` → 測試框架」的固定順序。同一級照 `iid` 由小到大（先開的先排）；使用者要調整順序時改 P label，不在週報裡另外排
- **Blocked by 還沒關的不排**：內文 `## Blocked by` 列的 issue 還有 open 的，下週還不能開始
- **沒有 P label 的不排**：在回覆裡列出來，請使用者加 label
- 例子：`ci/firmware-workflow` 有 #3（P1）、#5（P1，Blocked by #3）、#4（P2）、#7（P2）。排出的順序是 #3 → #4 → #7；#5 等 #3 關掉才能排

**沒有搬到 issues 的待辦文件**：照舊讀文件裡的未勾選項，排在同一張表對應的列。這兩份 2026-11-09 使用者決定先不開 issue，不要在回覆裡提醒搬移：

| 文件 | 對應週報列 |
|---|---|
| `ci/firmware-workflow` 的 `workflow-adoption-plan.md` §三 | **3 控制器** |
| `ci/ci-common` 的 `docs/TEAM-ROLLOUT.md` | **3 控制器** |

controller 的 `docs/MQTT斷線問題分析與修正.md` §7、bootloader 的 `AB_bank更新.md` §8 與 `AB_bank_app端修改.md` §7 已在 2026-11-09 搬到 issues，清單改成連到 issue，只從 issues 讀。

測試框架的待辦原本寫在 `test-framework-scaling.md`，這份檔案已不存在（2026-11-09 使用者確認），測試框架的待辦只從 `ci/firmware-workflow` 的 issues 讀。
`ci-standardization.md`、`refactor_plan.md` 不參考（2026-10-27 使用者指示）。

**第 1 列（為昇科）與第 2 列（Hino）沒有 issues**——前者由客戶需求驅動，
後者跟著發行走。那兩列的「下週」要從本週的 commit 與未完項推，不是從 issues 抄；
**沒有產品端進度就留空**。

排的時候：

1. **一週以 5 個工作天計，別排超過。** 排不下就明講排不下，寫成「全部都做」沒有用。
2. **把「不排入的理由」寫在回覆裡給使用者**（不寫進 xlsx）：被 block、沒有 P label、排不下。沒寫的話下週會從頭再爭論一次同樣的事。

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
- 文件裡的自承缺口：`尚未實作|還沒做|目前只能手動|無人知道|未決事項|待 Day|待上機|待燒進板子|待 PM`
- 程式碼標記：`TODO|FIXME|XXX|HACK|TBD`（這個專案很少，兩三筆而已，別指望它）

最後檢查**同一個 repo 有沒有第二份 clone**（`D:\01. Project` 底下掃 `.git`）——
同名的 Eclipse 專案有多份時，IDE 很容易建置到別份副本。

把結果整理成表寫在回覆裡，標上風險高低與建議動作；其中該排進下週的，同步寫進 §4。

### 6. 產出對外 xlsx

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
     "content": "本週：\n1. 做了什麼 → 效益\n\n下週目標：\n1. ...",
     "milestone": "", "note": ""},
    {"status": "未立案", "project": "控制器", "owner": "林義晏", "content": "..."}
  ]
}
```

腳本會自己抓資料夾裡日期最新那份當範本，**只重寫 sharedStrings 與 sheetData**，
其餘 zip entry 逐位元組原樣寫回 —— 樣式、欄寬、框線、列印設定全部保留。
列高依行數自動算（15.75pt/行）。`#` 欄自動編號。寫入後會讀回驗證。

> ⚠️ **15.75 pt/行只夠螢幕顯示，列印或轉 PDF 時最後一行會被切掉**（2026-10-02 用 Excel 匯出 PDF 實測，
> 微軟正黑體 12pt 每行約需 18 pt）。另外，沒有 `customHeight="1"` 的列，Excel 開檔時會自己重算列高、
> 忽略 `ht`。內容多的格子：列高設成「行數 × 18」並加上 `customHeight="1"`。腳本目前沒有這樣做。
同名檔案預設不覆蓋（要取代加 `"overwrite": true`）。

只有兩三格要改時，直接改也可以，但務必用同樣的手法（複製範本 → 換字串 → 調列高），
不要用 openpyxl 之類的套件重寫，那會掉樣式。

### 7. 在回覆裡交代細節

xlsx 只放精簡的內容。下面這些寫在回覆裡給使用者看，不另存檔案：
每項對應的 commit、§5 掃出來的未收尾事項表、下週「不排入的理由」、掃過／沒掃到的 repo。

---

## 內容結構

每一列都照這兩段寫（使用者 2026-11-05 指示，原本是 2026-10-02 只用在「智慧號誌」那一格的寫法）：

| 段 | 要寫什麼 | 怎麼寫 |
|---|---|---|
| **本週：** | 完成的事項與它帶來的效益 | 編號條列，每項寫成「做了什麼 → 效益」，例如「修正更新的 4 個問題 → 避免更新失敗而須派人到現場」。做了什麼用**動詞開頭**，對得到 commit 或產出檔，帶得出數字就帶數字；效益寫讀的人在意的結果 |
| **下週目標：** | 下週預計完成的關鍵任務 | 3 項左右、短句、排得出優先順序；要**能完成的**，不是願望清單。來源見 §4 |

沒有亮點、遭遇問題兩段。做到一半卡住的事，寫成下週目標，卡在別人身上的寫明是誰。

---

## 表格格式

欄位：`開案狀態 | # | 專案名稱 | 擔當vs團隊成員 | 本週進度vs下週規劃 | 檢核點/里程碑 | 備註`

目前五列（`#` 依序遞增；2026-08-28 起由兩列拆成三列；2026-10-02 使用者的檔案已有第 4、5 列）：

| # | 開案狀態 | 專案名稱 | 涵蓋 | backlog |
|---|---|---|---|---|
| 1 | 已開案 | 為昇科<br>CMC DH 控制器 | Cubtek_CMC 的**產品端**工作（雷達協定、需求、實車） | 無，客戶需求驅動 |
| 2 | 已開案 | Hino 500 Heavy<br>控制器 | HINO 500 重型的**產品端**工作：發行流程、版本交付、實車 | 無，跟著發行走 |
| 3 | 未立案 | 控制器 | Mario 線的控制器：`94A010_BUS_77G` 重構計畫，**以及跨專案的 CI／runner／工具鏈／標準化／測試框架／工作流導入** | `ci/firmware-workflow`、`ci/ci-common` 的 open issues（依 P label） |
| 4 | 已開案 | 智慧號誌<br>（擔當：陳恩妮、林義晏） | 陳恩妮（Enni）的 STM32U385 控制器，repo `smart-road-active-warning-system_controller` 與 `…_bootloader`。我們負責 MQTT 與 A/B bank 更新（2026-10-08 起 app 端除了 lora_cmd.c、flash.c、main.c 都可以改；2026-11-09 起這三個檔案和 bootloader 的 Core/sx126x 在分支上也可以改，只是不直接改 master／main） | controller、bootloader、basestation 的 open issues（依 P label） |
| 5 | 未立案 | C2<br>（擔當：Scott、林義晏） | C2 軟體與 C2 Sensor。沒有 repo，內容由使用者提供，不要自己補 | 無 |

> **CI、基礎建設與測試框架一律歸第 3 列「控制器」，不要放進為昇科或 Hino 那列**——
> 即使程式碼住在 Cubtek_CMC 或 Hino 的 repo 裡。第 1、2 列只放那個產品自己的進度，
> 所以它們**可以整列空白**（2026-08-28 第 1 列就是空的；2026-09-04 第 2 列是空的）。

> ⚠️ **測試框架歸第 3 列，這是 2026-09-04 訂的，之前寫在第 2 列是錯的。**
> 理由跟 CI 一樣：框架的改動**同時落在 CMC 與 Hino 兩個 repo**，解決的是
> 「改一次要不要改兩份」，不是任何單一產品的功能進度。掛在 Hino 那列會讓
> **下次排下週的人找不到它該掛在哪**——而它的待辦（`ci/firmware-workflow` 的 issues）
> 本來就跟 CI 並列在第 3 列。
>
> 判斷方式：**問「這件事做完，受益的是一個產品還是所有專案？」** 所有專案 → 第 3 列。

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

新增之後**把 §3 repo 表與 §4 的 GitLab 專案表一起更新**——三張表描述同一件事，
漏改一張就會像 2026-08-28 那樣互相矛盾。

E 欄的寫法（每一列各自一份；「下週目標」不能省）：

```
本週：
1. 做了什麼 → 效益
2. ...

下週目標：
1. 短句
2. ...
```

### ⚠️ 這一份要**簡單扼要**，細節寫在回覆裡

> 讀的人是別人，只需要知道**這週完成了哪些事、重點是什麼**。

| | 標準 |
|---|---|
| 每格長度 | **12～17 行**（含段名）。2026-08-28 寫到 31／34 行被退，7 月到 8 月的歷史值是 12～26 行 |
| 本週 | 一項一行，「做了什麼 → 效益」，帶得出結果的就給數字（`56.9 分 → 8.7 分`、`187 行 → 3 個 extends`） |
| 下週目標 | **短句就好**——「移植測試框架」「接上 CI，跑過測試」「.gitlab-ci.yml 去專案化」這種長度 |
| 不要寫 | 根因、取捨理由、遇過的問題細節、`①②③` 這種只有自己看得懂的編號、「不排入 X 因為 Y」 |

那些被精簡掉的內容寫在回覆裡給使用者看（見步驟 7）。

**每一條要能對到證據**（commit、產出檔、文件），數字要是實測值不要估。
上週列在「待辦事項」而本週沒有 commit 觸及的，原樣留著，不要當作已完成。
某個專案本週真的沒有進度，**該列就留空**，不要硬湊。

---

## 注意事項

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

> 2026-10-02 使用者提供的檔案，style id 與腳本的 `DATA_STYLES` 不同（檔案：A 9、B～D 12、E 13、F 10、G 11、
> 第一列 A 19；腳本：B～D 13、E 14、F 11、G 12、第一列 A 21），用腳本重建會套錯格式。
> 那次的做法：確認目標 `<si>` 只被一格引用、原文是預期的內容，才替換文字與那一列的列高；
> 寫入後比對其他 zip 項目逐 byte 相同，再用 Excel 唯讀開啟、匯出 PDF 看實際的樣子。
>
> 2026-10-08 用 Python `zipfile` 做同樣的事時遇到三個問題：
> - `dst.writestr(info, data)` 直接用來源的 `ZipInfo`，寫入時會改掉它的位移與壓縮大小，之後再讀來源檔會出現
>   `Bad CRC-32`。寫入時傳 `copy.copy(info)`，比對前重新開啟來源檔。
> - 刪除列的 `ht=` 屬性要寫 `\sht="…"`（前面一定有空白），寫 `\s*ht=` 會把 `customHeight="1"` 切成 `customHeig`。
> - 匯出 PDF 時，E 欄（寬 133）一行約 45 個中文字就會自動換行，換行的那幾行不在「行數 × 18」裡，最後幾行會被切掉。
>   超過的句子改短，不要只加列高。
