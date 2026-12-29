# 改完程式後跑哪些測試

專案有主機端測試與 mutant（`tools/test/mutants/*.json`，ci-common 3.x 與 Makefile 版是 `tools/test/mutants.json`）時，改完程式依序做下面各項。全部主機測試由主對話在審查之後、最後一次程式修改之後跑一次；`fw-test-writer`、`fw-code-writer` 只跑定義檔指定的測試檔：

1. **改完程式**：建置並跑全部的主機測試，輸出 JUnit 報告（`ctest --preset host-test --output-junit <報告>`），再跑報告的檢查與 `mutate.py --coverage`
   - repo 有 `tools/ci/check_requirements.py` 時執行 `python tools/ci/check_requirements.py <報告>`（每個測試的第一行要是 `REQUIREMENT("§<章節>: <說明>")`），不通過先改好再 commit。這是 CI 在 `ctest` 之後執行的同一支程式
   - `--coverage` 不跑 mutant、沿用剛建好的測試，幾秒完成；它檢查每個 mutant 的 `find` 在檔案裡剛好出現一次（改到的程式讓 mutant 對不上時會報錯），以及每個測試都有 mutant
2. **改到 crap 範圍內的 `.c`**（repo 的 `tools/ci/project.json` 有 `crap` 段落，改到它 `include` 範圍內、扣掉 `exclude` 的 `.c`）：在 `tools/test` 依序執行 `cmake --preset host-test-coverage`、`cmake --build --preset host-test-coverage`、`ctest --preset host-test-coverage`，再執行 `python ../ci/crap.py`。有 `FAIL` 就先加主機測試或把函式改簡單（抽成函式、減少判斷），通過再 commit。這是 CI `test:crap` 用的同一支程式和設定
3. **mutation（`mutate.py` 跑 mutant）**：
   - 新增行為或改了判斷邏輯時，綠之後由 `fw-mutant-writer` 寫這次的 mutant、更新受影響既有 mutant 的 `kills`，填 `kills` 前跑 `--reach`、再跑 `--coverage`；其他情況不跑 `--changed`、`--filter`（2026-11-26 起）。只改常數、註解、重構時不做。Claude 與其他 subagent 不自己寫或改 mutant 檔
   - 完整執行（全部 mutant）一律不在本機跑，只由排程 pipeline 跑（例如 bootloader 的 `test:mutation`，只在排程 pipeline、主要分支執行，2026-11-20 起每天台灣時間 18:00）；排程結果有 mutant 不符合時再開 MR 處理。**MR pipeline 不跑 mutation**：`test:mutation-changed` 已從 basestation、bootloader、controller 與 ci-common 的範本拿掉，不要加回去。使用者明確要求時才在本機執行（`hooks/check_local_mutate.py` 會先詢問）。repo 的前置檢查清單要求本機跑時以本條為準，並把清單改掉。MR 描述與回覆寫 `--coverage` 的摘要行；沒跑的寫「未跑」與原因，完整的 mutation 寫「只由排程跑，本次未跑」，不寫成通過

本機只有 `--coverage` 擋 `find` 對不上和沒有 mutant 的測試；所有 mutant 的結論（新寫的 mutant 有沒有被抓到、既有 mutant 變成 SURVIVED 或 COLLATERAL）都要等排程才知道。

報告的檢查與 `crap.py` 都不加進 pre-push：push 才不會每次多等一輪建置與測試；改在本機跑測試時一起跑，本機結果和 CI 一致，不會等 CI 跑了十幾分鐘才失敗。

指令（各版本的選項、`--kills-only` 的限制）見 host-test-framework skill 第三節「改了程式之後要跑哪些 mutant」。

原因：每次改完都完整跑 mutate 太浪費時間（使用者 2026-11-02）；改到的程式已由全部主機測試重跑過，`--coverage` 擋下對不上的 mutant，其他 mutant 結論的改變接受合併後由排程檢查（使用者 2026-11-03 決定）。使用者 2026-11-17 要求「以後 mutant 只跑修改的部分」：controller 387 個 mutant 在本機完整執行超過 1.5 小時，commit、審查、開 MR 都要等它，所以沒有排程 job 的專案也不在本機完整執行。2026-11-20 使用者決定 MR pipeline 不跑 mutation，只靠本機 `--filter` 加排程：`test:mutation-changed` 讓 MR 要等它跑完才自動合併（basestation job 7557 跑 873 秒、job 7638 跑 1286 秒），runner `d182-mutation` 各專案共用、limit 為 1，MR 的 job 還要排在完整排程後面；本機 `--filter` 已在紅階段確認新寫的測試會失敗，其他 mutant 的結論改變沿用 2026-11-03 的決定，接受合併後由排程檢查。`mutate.py --changed` 引擎保留，只是沒有範本用它。2026-11-24 使用者要求「mutation 只在排程的時候才跑」「修改程式後也不跑」：連本機的 `--filter` 也拿掉，上面「本機 `--filter` 已在紅階段確認」的做法停用，所有 mutant 結論都由排程檢查。同一天使用者又要求把 mutate 放進獨立的 subagent 並加入流程：新增行為或改了判斷邏輯時，綠之後交 `fw-mutant-writer` 寫這次的 mutant 並跑 `--coverage`、`--changed`（上面 2026-11-20 的 `--filter` 做法沒有恢復）；完整的 mutation 仍只由排程跑。原因：新功能沒人補 mutant、新測試打死既有 mutant 的 `kills` 沒人更新（controller job #8615 的 7 個 COLLATERAL 隔 3 天才被排程發現）。代價：`--changed` 的執行時間（`test:mutation-changed` 曾跑 873、1286 秒，本機時間預期相近，是推測）。2026-11-26 使用者要求 mutation 都移到排程、不影響開發時間：`--changed` 也拿掉，`fw-mutant-writer` 除了 `--reach` 只跑 `--coverage`。原因：改到 mutant 檔時 `--changed` 會跑整個 json，controller #53、#38 在負載下要數小時，每個 ticket 都卡在這一步。
