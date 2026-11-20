# 改完程式後跑哪些測試

專案有主機端測試與 mutant（`tools/test/mutants/*.json`，ci-common 3.x 與 Makefile 版是 `tools/test/mutants.json`）時，改完程式依序：

1. **每次改程式**：建置並跑全部的主機測試，輸出 JUnit 報告（`ctest --preset host-test --output-junit <報告>`），再跑報告的檢查與 `mutate.py --coverage`
   - repo 有 `tools/ci/check_requirements.py` 時執行 `python tools/ci/check_requirements.py <報告>`（每個測試的第一行要是 `REQUIREMENT("§<章節>: <說明>")`），不通過先改好再 commit。這是 CI 在 `ctest` 之後執行的同一支程式
   - `--coverage` 不跑 mutant、沿用剛建好的測試，幾秒完成；它檢查每個 mutant 的 `find` 在檔案裡剛好出現一次（改到的程式讓 mutant 對不上時會報錯），以及每個測試都有 mutant
2. **改到 crap 範圍內的 `.c`**（repo 的 `tools/ci/project.json` 有 `crap` 段落，改到它 `include` 範圍內、扣掉 `exclude` 的 `.c`）：在 `tools/test` 依序執行 `cmake --preset host-test-coverage`、`cmake --build --preset host-test-coverage`、`ctest --preset host-test-coverage`，再執行 `python ../ci/crap.py`。有 `FAIL` 就先加主機測試或把函式改簡單（抽成函式、減少判斷），通過再 commit。這是 CI `test:crap` 用的同一支程式和設定
3. **新增或修改了測試、mutant**：用 `--filter <id>` 只跑那幾個 mutant，確認 `kills` 的測試會失敗（依「修 bug 先寫能重現的測試」）；沒改就不跑 mutant
4. **完整執行 `mutate.py`**（每個 mutant 都重新編譯、跑全部測試，bootloader 271 個，依單輪測試時間估計 3～4 小時，2026-11-20 估算，還沒完整跑過）：
   - CI 有排程的 mutation job 時（例如 bootloader 的 `test:mutation`，只在排程 pipeline、主要分支執行，2026-11-20 起每天台灣時間 18:00），交給合併後的排程，Claude 不在本機跑，使用者要求時才跑；排程結果有 mutant 不符合時再開 MR 處理。**MR pipeline 不跑 mutation**：`test:mutation-changed` 已從 basestation、bootloader、controller 與 ci-common 的範本拿掉，不要加回去
   - 沒有排程 job 的專案，也不在本機完整執行，使用者要求時才跑；在 MR 描述與回覆寫明完整執行沒有跑、跑了哪些 `--filter`
   - 交給 subagent 驗證時，prompt 只寫要跑的 `--filter` 與 `--coverage`，不寫「時間可接受就整份跑一次」

只跑部分 mutant 看不到：改到的程式讓其他 mutant 的結論改變（原本由某個測試抓到，改完變成 SURVIVED 或 COLLATERAL），要等完整執行才知道。

報告的檢查與 `crap.py` 都不加進 pre-push：push 才不會每次多等一輪建置與測試；改在本機跑測試時一起跑，本機結果和 CI 一致，不會等 CI 跑了十幾分鐘才失敗。

指令（各版本的選項、`--kills-only` 的限制）見 host-test-framework skill 第三節「改了程式之後要跑哪些 mutant」。

原因：每次改完都完整跑 mutate 太浪費時間（使用者 2026-11-02）；改到的程式已由全部主機測試重跑過，`--coverage` 擋下對不上的 mutant，其他 mutant 結論的改變接受合併後由排程檢查（使用者 2026-11-03 決定）。使用者 2026-11-17 要求「以後 mutant 只跑修改的部分」：controller 387 個 mutant 在本機完整執行超過 1.5 小時，commit、審查、開 MR 都要等它，所以沒有排程 job 的專案也不在本機完整執行。2026-11-20 使用者決定 MR pipeline 不跑 mutation，只靠本機 `--filter` 加排程：`test:mutation-changed` 讓 MR 要等它跑完才自動合併（basestation job 7557 跑 873 秒、job 7638 跑 1286 秒），runner `d182-mutation` 各專案共用、limit 為 1，MR 的 job 還要排在完整排程後面；本機 `--filter` 已在紅階段確認新寫的測試會失敗，其他 mutant 的結論改變沿用 2026-11-03 的決定，接受合併後由排程檢查。`mutate.py --changed` 引擎保留，只是沒有範本用它。
