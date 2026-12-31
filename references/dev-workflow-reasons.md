# 開發流程各規則的理由

`rules/dev-workflow.md` 的理由，要改那份的規則時先讀。

## model 與 effort

- effort：使用者 2026-12-30 指定各步驟的值（`dev-workflow.md` 的表）：第 1～4 步與 `/issue-triage`、`/issue-bench` 用 low，第 7 步審查用 low，其餘（第 5、6、8 步、`/implement-spec`、`/issue-implement`）用 medium；`issue-triager`、`bench-log-analyst` 同一天指定 low
- model：第 1～4 步用 Opus，因為錯誤越上游影響越大：spec 是第 5 步預期結果的唯一依據，第 4 步的驗收條件漏一條邊界或失敗路徑就要重開 `fw-test-writer`（第 3、4 步的 model 是使用者 2026-12-24 要求）；第 5 步要測什麼由主對話的情境清單決定，測試寫弱時排程的 `test:mutation` 會出現 `SURVIVED`、審查用不同的 model 再看一次，已有把關，所以用 Sonnet；第 6 步已有紅的測試擋著，做錯會被發現，所以用 Sonnet；第 7 步審查的 model 和寫程式的不同，盲點不同，找問題比較有效

## 流程

原因（只寫現行規則的理由；model、effort 歷次調整的經過見 git log）：

- 順序：使用者 2026-11-17 確認。第 3、4 步不能省：`fw-test-writer` 的預期結果要有依據、`fw-review` 要對照 issue 的 spec 找漏做與多做、MR 要寫 `Closes #N`，三件事都要有 issue 才做得到。原型放在 spec 之前，是為了在寫 spec、開 ticket 之前確認做法可不可行
- model 或 effort 和表上不同時停下來，不只提醒（使用者 2026-11-18）：只提醒的話會直接往下做，等於沒切；第 5～7 步由定義檔自動切換，不用提醒。第 8 步只提醒不停（使用者 2026-12-22 決定）：到這一步時判斷都已做完，停下來會讓工作停在一半，也和 `auto-commit-push-mr.md` 的直接執行相反
- 第 4 步寫邊界與失敗路徑、第 5 步先列情境清單、建議修正和必須修正同一輪修完、整輪只補審一次（使用者要求減少紅、綠、審查之間的來回）：審查退回多半是因為 issue 沒寫邊界與失敗路徑、測試只涵蓋 prompt 寫到的情境。建議修正原本另開 issue 以省一次補審，結果 issue 一直長出來，2026-12-31 使用者要求收斂，改成在同一個 MR 處理完（見 `after-review.md` 第 7 步）
- 第 5 步用 Sonnet：`fw-test-writer` 是最花 token 的一步（大任務一次 10～23M cache read），換 Sonnet 省最多；測試寫弱時還有情境清單、Opus 審查、排程的 mutation 把關。改回 Opus 的條件：審查常退回缺測試、情境沒涵蓋，或排程常出現 `SURVIVED`
- 綠之後交 `fw-mutant-writer`，限新增行為或改了判斷邏輯時：補上新功能沒人寫 mutant、新測試打死既有 mutant 的 `kills` 沒人更新的缺口，不補要等排程才發現。mutant 的 `find` 要比對正式程式，新功能要等綠之後才寫得出來；由寫測試的一方出 mutant，容易挑自己測試抓得到的改法。除了 `--reach`（見 `subagent-dispatch.md`）只跑 `--coverage`（使用者要求 mutation 不影響開發時間），`SURVIVED`、`COLLATERAL` 由排程發現後另開 MR。model 用 Sonnet：結果由 `mutate.py` 機械判定，審查還有 Opus 再看；這是推測，審查常抓到 mutant 沒抓到的測試漏洞時改回 Opus
- 第 1 步要留紀錄時改用 `/grill-with-docs`：使用者決定採用 ADR（`docs/adr/`）與術語表（`GLOSSARY.md`），讓團隊看得到專案層級的決定；只用 `grilling` 不會產生 ADR
- 有 Parent spec 的 ticket 做完再審：同一份 spec 的其他 ticket 可能還要改同一個檔案，先審的結果會過時，審查等於白做。交接文件由舊對話寫，時機寫死時接手的對話不會回頭對照規則，所以這裡規定以本檔為準，`keep-context-small.md` 的交接也要求寫出 spec 與其他 ticket 的狀態
