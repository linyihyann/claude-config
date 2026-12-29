# 開發流程的順序

一件韌體工作（新功能、改行為、修 bug）照下面的順序做。每一步的做法寫在它自己的 skill 或 rules，這份只規定順序、哪一步可以跳過、做完的條件：

1. 追問：`grilling`。討論中有符合 ADR 三項條件的決定（見 `domain-modeling`）、或要統一術語時，改請使用者輸入 `/grill-with-docs`。做完的條件：前緣空了，使用者確認理解一致
2. 原型：照 `prototype.md`。只在討論講不清楚、要先看到結果才能決定時做；做法已經清楚就跳過
3. spec：請使用者輸入 `/to-spec`（只有使用者能啟動，Claude 用 Skill 呼叫不到），草稿給使用者確認後開 issue
4. ticket：請使用者輸入 `/to-tickets`（同上，只有使用者能啟動），草稿給使用者確認後開 issue（開 issue 的規定見 `auto-commit-push-mr.md` 的「Issue」）。做完的條件包括每張 ticket 的驗收條件都寫了邊界與失敗路徑（見 `to-tickets` 的「Firmware repos」）
5. 紅：`fw-test-writer`（小的由主對話做，標準見 `coding-rules-skill.md`）。prompt 的預期結果與依據引用 issue 的內容；寫 prompt 前先列情境清單（見 `coding-rules-skill.md`），並執行 `python D:/claude-config/skills/ci-fix/log_failure.py lessons --stage fw-test-writer --type scenario-missed`，過去漏列的情境適用這次工作的，加進清單（同一個錯誤不可以出現兩次，見 `errors-once.md`）。做完的條件：回報的「情境 → 測試」對照表涵蓋清單上每一項
6. 綠：`fw-code-writer`（小的由主對話做，標準同第 5 步）。綠之後、審查之前，新增行為或改了判斷邏輯時，交 `fw-mutant-writer` 寫這次的 mutant（`/implement-spec` 例外：每張 ticket 只做紅、綠，mutant 等全部 ticket 做完、審查之前，對整合分支每個正式程式檔各做一次，見 `skills/implement-spec/SKILL.md` 第 4a 步；主對話先在背景預熱 `--reach` 的 map；填 `kills` 前跑 `--reach` 查候選、再跑 `--coverage`，不跑 mutant；一個正式程式檔一次呼叫，見 `coding-rules-skill.md`），有沒有 mutant 的測試先處理，再進審查；mutant 的結論由排程發現，不在這一步等；只改常數、註解、重構（不改行為），或 repo 沒有 `mutate.py` 時跳過，直接進審查
7. 審查：`fw-reviewer`。有必須修正的項目時，小的由主對話先紅再綠修；其餘開新的 `fw-test-writer`（缺測試，先紅）或 `fw-code-writer`（再綠），不用 SendMessage 接回原本的，修完請審查再看修正的 diff；沒有必須修正才往下。收到審查回報後，先讀 `fw-review/after-review.md` 再處理。建議修正：初審有必須修正要修時，小的（只動已改到的檔案、不改變行為）一起修，只補審一次；其他情況每一項另開 issue（一項一張，同一個檔案可併成一張），MR 描述「建議修正」表的處理欄寫「另開 #N」；issue 在開 MR 之前開好，使用者在對話裡指定要修的才在這個 MR 修
8. PR：主對話照 `auto-commit-push-mr.md` 的「PR 的時機」做，描述寫 `Closes #N`；開 MR 前用 `open-mr` skill 的 `open_mr.py check` 檢查，沒有 FAIL 才用 `open_mr.py create` 開

第 5～8 步的分工見 `coding-rules-skill.md`。

## 每一步的 model 與 effort

| 步驟 | model | effort | 在哪裡設定 |
|---|---|---|---|
| 1. 追問 | Opus | high | 主對話，用 `/model` 切 |
| 2. 原型 | Opus | medium | 主對話，用 `/model` 切 |
| 3. spec | Opus | high | 主對話，用 `/model` 切 |
| 4. ticket | Opus | high | 主對話，用 `/model` 切 |
| 5. 紅 | Sonnet | high | `agents/fw-test-writer.md` |
| 6. 綠 | Sonnet | high | `agents/fw-code-writer.md` |
| 6. 綠之後寫 mutant | Sonnet | high | `agents/fw-mutant-writer.md` |
| 7. 審查 | Opus | high | `agents/fw-reviewer.md` |
| 8. PR | Sonnet | medium | 主對話 |
| 5～8. `/implement-spec` 的主對話 | Sonnet | high | 主對話 |
| `/issue-triage` 的主對話 | Opus | medium | 主對話，用 `/model` 切 |
| `/issue-implement` 的主對話 | Sonnet | high | 主對話，用 `/model` 切 |
| `/issue-bench` 的主對話 | Opus | medium | 主對話，用 `/model` 切 |

- 第 5～7 步的 model 與 effort 寫在定義檔的 frontmatter，主對話不用切；改設定時改定義檔，不在 prompt 裡指定
- 第 1～4 步在主對話，進入這一步時先比對目前的 model 與 effort 和表上的設定：不一樣就停下來，告知使用者用 `/model` 切到表上的設定，等使用者切好或明確說不切，才開始做這一步；一樣就不停、不提醒。第 8 步不一樣時只用一句話提醒，照常往下做
- 第 5～7 步交給 subagent 時，model 與 effort 由定義檔自動切換，進入這幾步不用比對、不用提醒
- 三個 `/issue-*` 指令的主對話設定由使用者 2026-12-24 指定；開始時比對，不一樣就照第 1～4 步的做法停下來請使用者切。`issue-triager` 的設定寫在 `agents/issue-triager.md`
- 第 1～4 步看不出目前的 effort 時，照實說明看不出來，請使用者確認，不當作一樣
- 第 1 步做完、決定已經交接後，用 /clear 開新對話，再依表上的設定做第 2～4 步（都是 Opus）：避免後面每一步都重送很長的追問對話。第 4 步做完、/clear 之後才切到 Sonnet（第 5～8 步的主對話），不在同一個對話來回切換
- 依據：錯誤越上游影響越大，所以追問用 Opus／high；spec 是第 5 步預期結果的唯一依據，轉寫漏掉細節的代價大，所以用 Opus／high；第 4 步的驗收條件要推出邊界與失敗路徑，漏一條就要重開 `fw-test-writer`，所以用 Opus／high（第 3、4 步的 model 是使用者 2026-12-24 要求）；第 5 步要測什麼由主對話的情境清單決定，測試寫弱時排程的 `test:mutation` 會出現 `SURVIVED`、審查用不同的 model 再看一次，已有把關，所以用 Sonnet；effort 用 high，少重試幾輪比每輪少想一些省；第 6 步已有紅的測試擋著，做錯會被發現，所以 model 用 Sonnet；effort 用 high（2026-11-19 使用者要求）；第 7 步審查的 model 和寫程式的不同，盲點不同，找問題比較有效；effort 用 high（使用者 2026-12-24 要求）

## 從哪一步開始

- 想法還不清楚、有幾種做法要選：從第 1 步開始
- 要做的 issue 已經寫明預期行為與依據（小 bug、已開好的 ticket）：從第 5 步開始
- issue 沒有寫預期行為或依據：先補進 issue，再從第 5 步開始；不拿對話裡的說法當 `fw-test-writer` 的依據
- 沒改 `.c`／`.h` 的工作（文件、設定、rules）：不走第 5～7 步，改完直接到第 8 步
- 做 ticket 之前先看它的 Parent：有 Parent spec 的 ticket，和同一個 repo 裡同一份 spec 的其他 ticket 算同一件工作，第 7 步審查與第 8 步 MR 等這些 ticket 都做完才做一次，不論是不是用 `/implement-spec`；交接文件寫的時機與這條不同時，以這條為準。spec 的 ticket 分散在幾個 repo 時，每個 repo 各自一個 MR，跨 repo 的 ticket 不互相等；要在某張 ticket 紅綠完成後先審，要使用者明說
- spec 底下的 ticket 都開好了，要一次做完：使用者輸入 `/implement-spec #<spec>`，由 skill 依依賴圖一張一張做第 5、6 步，合進同一條整合分支，第 7 步只在全部做完後對整條分支做一次，第 8 步開一個 MR。主對話的 model／effort 照表上「`/implement-spec` 的主對話」；依據：主對話要列每張 ticket 的情境清單，漏列的代價和第 4 步漏寫邊界一樣，所以 effort 用 high（推測，跑過幾份 spec 再依審查退回的次數調整）
- 零散的 issue 由 `/issue-triage` 整理、加上 `ready` 後，使用者輸入 `/issue-implement <目標分支>` 分批做第 5～8 步。一批算一件工作：審查一次、開一個 MR，不等別的 repo（使用者 2026-12-24 決定）。各份規則裡 `/implement-spec` 的例外（mutant 的時機、ticket 分支的刪除、一個 MR），對 `/issue-implement` 的一批同樣適用
- 有 `bench` 的 issue（只剩實測）累積幾張後，使用者輸入 `/issue-bench <目標分支>` 上台架；通過才合併等待中的 MR

開始一件工作時，在回覆裡用一行寫出從哪一步開始、跳過哪幾步與原因；使用者指定從哪一步開始時照使用者的。

## 換階段

第 4 步做完、要進第 5 步時，對話已經很長就提醒可以先交接再 /clear（照 `keep-context-small.md` 的「交接」）：決定都已經寫進 issue，新對話讀 issue 就能接著做。

原因（只寫現行規則的理由；model、effort 歷次調整的經過見 git log）：

- 順序：使用者 2026-11-17 確認。第 3、4 步不能省：`fw-test-writer` 的預期結果要有依據、`fw-review` 要對照 issue 的 spec 找漏做與多做、MR 要寫 `Closes #N`，三件事都要有 issue 才做得到。原型放在 spec 之前，是為了在寫 spec、開 ticket 之前確認做法可不可行
- model 或 effort 和表上不同時停下來，不只提醒（使用者 2026-11-18）：只提醒的話會直接往下做，等於沒切；第 5～7 步由定義檔自動切換，不用提醒。第 8 步只提醒不停（使用者 2026-12-22 決定）：到這一步時判斷都已做完，停下來會讓工作停在一半，也和 `auto-commit-push-mr.md` 的直接執行相反
- 第 4 步寫邊界與失敗路徑、第 5 步先列情境清單、沒有必須修正時建議修正另開 issue（使用者 2026-11-20 要求減少紅、綠、審查之間的來回）：basestation 專案 9 次審查的退回原因是 issue 沒寫邊界與失敗路徑（#54／#58 回覆丟掉後要不要重開、#41 長度下限）、測試只涵蓋 prompt 寫到的情境（`hold_reply_for_slot()` 3 個呼叫端只測了兩桿；刪掉 dropped 事件測試仍全過）、建議修正也在同一個 MR 修而多一次再審。有必須修正時本來就要補審，所以小的建議修正改成一起修（使用者 2026-12-24 決定，數字見 `after-review.md` 第 7 步）。第 4 步的 effort 用 high 也是因為這幾次退回都漏了邊界與失敗路徑
- 第 5 步用 Sonnet：`fw-test-writer` 是最花 token 的一步（大任務一次 10～23M cache read），換 Sonnet 省最多；測試寫弱時還有情境清單、Opus 審查、排程的 mutation 把關。改回 Opus 的條件：審查常退回缺測試、情境沒涵蓋，或排程常出現 `SURVIVED`
- 綠之後交 `fw-mutant-writer`，限新增行為或改了判斷邏輯時：補上新功能沒人寫 mutant、新測試打死既有 mutant 的 `kills` 沒人更新的缺口（controller job #8615 的 7 個 `COLLATERAL` 隔 3 天才被排程發現）。mutant 的 `find` 要比對正式程式，新功能要等綠之後才寫得出來；由寫測試的一方出 mutant，容易挑自己測試抓得到的改法。除了 `--reach`（2026-12-04 加，見 `coding-rules-skill.md`）只跑 `--coverage`（使用者 2026-11-26 要求 mutation 不影響開發時間），`SURVIVED`、`COLLATERAL` 由排程發現後另開 MR。model／effort 用 Sonnet／high：結果由 `mutate.py` 機械判定，審查還有 Opus 再看；這是推測，審查常抓到 mutant 沒抓到的測試漏洞時改回 Opus
- 第 1 步要留紀錄時改用 `/grill-with-docs`：2026-11-27 使用者決定採用 ADR（`docs/adr/`）與術語表（`GLOSSARY.md`）。專案層級的決定原本只在 issue 與個人記憶裡，團隊看不到；第 1 步照舊只用 `grilling` 的話，不會產生 ADR。
- 有 Parent spec 的 ticket 做完再審（使用者 2026-11-30 糾正）：firmware-workflow #19 紅綠完成後，主對話照交接文件「之後的步驟」把 #19 當單張 ticket 交 `fw-reviewer`，沒有確認 #16 是同一件工作；#20 還要改同一支 `mutate.py`，那次審查約 15 萬 tokens，之後會過時。交接文件由舊對話寫，時機寫死時接手的對話不會回頭對照規則，所以這裡規定以本檔為準，`keep-context-small.md` 的交接也要求寫出 spec 與其他 ticket 的狀態
