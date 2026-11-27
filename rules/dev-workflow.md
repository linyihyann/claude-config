# 開發流程的順序

一件韌體工作（新功能、改行為、修 bug）照下面的順序做。每一步的做法寫在它自己的 skill 或 rules，這份只規定順序、哪一步可以跳過、做完的條件：

1. 追問：`grilling`。討論中有符合 ADR 三項條件的決定（見 `domain-modeling`）、或要統一術語時，改用 `/grill-with-docs`。做完的條件：前緣空了，使用者確認理解一致
2. 原型：照 `prototype.md`。只在討論講不清楚、要先看到結果才能決定時做；做法已經清楚就跳過
3. spec：`to-spec`，草稿給使用者確認後開 issue
4. ticket：`to-tickets`，草稿給使用者確認後開 issue（開 issue 的規定見 `auto-commit-push-mr.md` 的「Issue」）。做完的條件包括每張 ticket 的驗收條件都寫了邊界與失敗路徑（見 `to-tickets` 的「Firmware repos」）
5. 紅：`fw-test-writer`。prompt 的預期結果與依據引用 issue 的內容；寫 prompt 前先列情境清單（見 `coding-rules-skill.md`）。做完的條件：回報的「情境 → 測試」對照表涵蓋清單上每一項
6. 綠：`fw-code-writer`。綠之後、審查之前，新增行為或改了判斷邏輯時，交 `fw-mutant-writer` 寫這次的 mutant（只跑 `--coverage`，不跑 mutant，見 `coding-rules-skill.md`），有沒有 mutant 的測試先處理，再進審查；mutant 的結論由排程發現，不在這一步等；只改常數、註解、重構（不改行為），或 repo 沒有 `mutate.py` 時跳過，直接進審查
7. 審查：`fw-reviewer`。有必須修正的項目時，開新的 `fw-test-writer`（缺測試，先紅）或 `fw-code-writer`（再綠）修，不用 SendMessage 接回原本的，修完請審查再看修正的 diff；沒有必須修正才往下。建議修正預設不在這個 MR 修（見 `fw-review/after-review.md`）
8. PR：主對話照 `auto-commit-push-mr.md` 的「PR 的時機」做，描述寫 `Closes #N`

第 5～8 步的分工見 `coding-rules-skill.md`。

## 每一步的 model 與 effort

| 步驟 | model | effort | 在哪裡設定 |
|---|---|---|---|
| 1. 追問 | Opus | high | 主對話，用 `/model` 切 |
| 2. 原型 | Opus | medium | 主對話，用 `/model` 切 |
| 3. spec | Sonnet | high | 主對話 |
| 4. ticket | Sonnet | high | 主對話 |
| 5. 紅 | Sonnet | high | `agents/fw-test-writer.md` |
| 6. 綠 | Sonnet | high | `agents/fw-code-writer.md` |
| 6. 綠之後寫 mutant | Sonnet | high | `agents/fw-mutant-writer.md` |
| 7. 審查 | Opus | medium | `agents/fw-reviewer.md` |
| 8. PR | Sonnet | medium | 主對話 |
| 5～8. `/implement-spec` 的主對話 | Sonnet | high | 主對話 |

- 第 5～7 步的 model 與 effort 寫在定義檔的 frontmatter，主對話不用切；改設定時改定義檔，不在 prompt 裡指定
- 第 1～4、8 步在主對話，進入這一步時先比對目前的 model 與 effort 和表上的設定：不一樣就停下來，告知使用者用 `/model` 切到表上的設定，等使用者切好或明確說不切，才開始做這一步；一樣就不停、不提醒
- 第 5～7 步用 subagent，model 與 effort 由定義檔自動切換，進入這幾步不用比對、不用提醒
- 看不出目前的 effort 時，照實說明看不出來，請使用者確認，不當作一樣
- 第 1 步做完、決定已經交接後，用 /clear 開新對話，再依表上的設定切 model（第 2 步 Opus，第 3、4、8 步 Sonnet）：避免把很長的追問對話用別的 model 重送一遍；沒做原型就直接用 Sonnet，不在同一個對話來回切換
- 依據：錯誤越上游影響越大，所以追問用 Opus／high；spec 是第 5 步預期結果的唯一依據，轉寫漏掉細節的代價大，所以 effort 用 high；第 4 步的驗收條件要推出邊界與失敗路徑，漏一條就要重開 `fw-test-writer`，所以 effort 用 high；第 5 步要測什麼由主對話的情境清單決定，測試寫弱時排程的 `test:mutation` 會出現 `SURVIVED`、審查用不同的 model 再看一次，已有把關，所以用 Sonnet；effort 用 high，少重試幾輪比每輪少想一些省；第 6 步已有紅的測試擋著，做錯會被發現，所以 model 用 Sonnet；effort 用 high（2026-11-19 使用者要求）；第 7 步審查的 model 和寫程式的不同，盲點不同，找問題比較有效

## 從哪一步開始

- 想法還不清楚、有幾種做法要選：從第 1 步開始
- 要做的 issue 已經寫明預期行為與依據（小 bug、已開好的 ticket）：從第 5 步開始
- issue 沒有寫預期行為或依據：先補進 issue，再從第 5 步開始；不拿對話裡的說法當 `fw-test-writer` 的依據
- 沒改 `.c`／`.h` 的工作（文件、設定、rules）：不走第 5～7 步，改完直接到第 8 步
- spec 底下的 ticket 都開好了，要一次做完：使用者輸入 `/implement-spec #<spec>`，由 skill 依依賴圖一張一張做第 5、6 步，合進同一條整合分支，第 7 步只在全部做完後對整條分支做一次，第 8 步開一個 MR。主對話的 model／effort 照表上「`/implement-spec` 的主對話」；依據：主對話要列每張 ticket 的情境清單，漏列的代價和第 4 步漏寫邊界一樣，所以 effort 用 high（推測，跑過幾份 spec 再依審查退回的次數調整）

開始一件工作時，在回覆裡用一行寫出從哪一步開始、跳過哪幾步與原因；使用者指定從哪一步開始時照使用者的。

## 換階段

第 4 步做完、要進第 5 步時，對話已經很長就提醒可以先交接再 /clear（照 `keep-context-small.md` 的「交接」）：決定都已經寫進 issue，新對話讀 issue 就能接著做。

原因：使用者 2026-11-17 確認這個順序並要求寫成 rules。第 3、4 步不能省：`fw-test-writer` 的預期結果要有依據、`fw-review` 要對照 issue 的 spec 找漏做與多做、MR 要寫 `Closes #N`，三件事都要有 issue 才做得到。原型放在 spec 之前，是為了在寫 spec、開 ticket 之前確認做法可不可行。2026-11-18 使用者要求進入主對話的步驟時，model 或 effort 和表上不同要停下來告知切換（原本只寫「提醒」，提醒完會直接往下做，等於沒切）；第 5～7 步由定義檔自動切換，不用提醒。同一天使用者要求第 5 步（寫測試）與第 7 步（審查）的 effort 改成 medium，model 仍是 Opus。2026-11-19 使用者要求第 8 步（PR）的 effort 改成 high：ci-common 的 mutate.py 同步工作，PR 時漏了改 `toolkit/` 後要更新校驗碼表，MR 的 pipeline 才發現失敗；PR 要檢查這類 repo 專屬的前置規定，effort 提高。同一天使用者又要求第 8 步（PR）的 effort 改回 medium，model 仍是 Sonnet。同一天使用者要求第 6 步（綠，`fw-code-writer`）的 effort 由 medium 改成 high，model 仍是 Sonnet。2026-11-20 使用者要求減少紅、綠、審查之間的來回：basestation 專案 9 次審查的退回原因是 issue 沒寫邊界與失敗路徑（#54／#58 回覆丟掉後要不要重開、#41 長度下限）、測試只涵蓋 prompt 寫到的情境（`hold_reply_for_slot()` 3 個呼叫端只測了兩桿；刪掉 dropped 事件測試仍全過）、建議修正也在同一個 MR 修而多一次再審，所以第 4 步要寫邊界與失敗路徑、第 5 步先列情境清單、第 6 步後先跑 mutate、建議修正預設另開 issue。同一天使用者要求第 4 步（ticket）的 effort 由 medium 改成 high（驗收條件要寫邊界與失敗路徑，上面那幾次退回都是漏了這些），第 5 步（寫測試）由 Opus／medium 改成 Sonnet／high：情境清單、mutate、Opus 審查三道把關加上後，原本「測試寫弱就沒有人把關」的理由不成立，而 `fw-test-writer` 是最花 token 的一步（大任務一次 10～23M cache read），換 Sonnet 省最多。改回 Opus 的條件：綠之後的 mutate 常有 `SURVIVED` 要另開 `fw-test-writer` 補，或審查常退回缺測試、情境沒涵蓋。同一天使用者同意把寫 mutant 從 `fw-test-writer` 拆給 `fw-mutant-writer`：mutant 的 `find` 要比對正式程式，新功能要等綠之後才寫得出來，本來就要另開一次呼叫；由寫測試的一方出 mutant，容易挑自己測試抓得到的改法，`SURVIVED` 就找不到漏洞。model／effort 用 Sonnet／high：結果由 `mutate.py` 機械判定，審查還有 Opus 再看；這是推測，審查常抓到 mutant 沒抓到的測試漏洞時改回 Opus。2026-11-24 使用者要求「mutation 只在排程的時候才跑」「修改程式後也不跑」，第 6 步之後的寫 mutant 與 mutate 檢查拿掉，`fw-mutant-writer` 不再交派；上面「綠之後的 mutate」當第 5 步把關的理由因此不再成立，把關剩情境清單與審查，所以第 5 步改回 Opus 的條件改看：審查常退回缺測試、情境沒涵蓋，或排程常出現 `SURVIVED`。同一天（2026-11-24）使用者又要求「把 mutate 加入一個新的 subagent」「加入流程」：恢復第 6 步之後的 `fw-mutant-writer`，但限定新增行為或改了判斷邏輯時才做，只寫這次的 mutant、更新受影響既有 mutant 的 `kills`，不跑完整的 mutation；原因是上述缺口（新功能沒人補 mutant、新測試打死既有 mutant 的 `kills` 沒人更新，controller job #8615 的 7 個 `COLLATERAL` 隔 3 天才被排程發現）。代價：每個符合條件的 ticket 多一次 subagent 呼叫，加上 `mutate.py --changed` 的執行時間（2026-11-20 的 `test:mutation-changed` 曾跑 873、1286 秒，是 MR 拿掉它的原因）；第 5 步改回 Opus 的條件沿用上面兩項。2026-11-26 使用者要求 mutation 都移到排程：第 6 步之後的 `fw-mutant-writer` 只寫 mutant、只跑 `--coverage`，不再跑 `--changed`，`SURVIVED`、`COLLATERAL` 改由排程發現後另開 MR。第 5 步改回 Opus 的條件中「排程常出現 `SURVIVED`」仍適用。2026-11-27 使用者決定採用 ADR（`docs/adr/`）與術語表（`GLOSSARY.md`），第 1 步要留紀錄時改用 `/grill-with-docs`：專案層級的決定原本只在 issue 與個人記憶裡，團隊看不到；第 1 步照舊只用 `grilling` 的話，不會產生 ADR。
