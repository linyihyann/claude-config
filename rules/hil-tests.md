# 硬體測試都要做成 HIL 測試

需要在板子上確認的測試，一律寫成 HIL 測試（pytest 實機測試），放在 repo 的 `tools/board_test/`，不用臨時腳本加人看 log 當作正式結果：

- 實機測試交 `bench-runner`（Opus／low，`agents/bench-runner.md`）執行，主對話不自己碰板子：主對話排測試計畫、取得使用者確認、轉達要使用者動手的步驟、寫回結果（使用者 2026-12-30 指定）。使用者確認測試計畫後直接交派，不另外問要不要開 agent；`hooks/check_board_writes.py` 擋下其他對話與 agent 寫板子的指令，被擋時改交 `bench-runner`
- 開始前先讀 repo 的 `tools/board_test/`（用法看裡面的 `README.md`），有現成的就用，沒有才新增一支。bootloader、basestation、controller 這個資料夾的共用程式是 ci-common `toolkit/board-test/` 的副本，要改共用部分先改 ci-common
- 新增的測試符合下面全部：
  - 標 `@pytest.mark.hardware(purpose="…")`，沒加 `--hardware` 時不碰板子；`purpose` 用一句話寫測試目的（要確認什麼行為），會印在報告上
  - 用 `restored_board`：核對探針與產品代碼、測前備份、測後不論通過或失敗都還原並比對
  - 由 `assert` 判定通過或失敗，預期值的依據照 `design-basis.md`
  - 證明它抓得到錯：用修正前的版本跑一次要失敗，或測試裡有一項已知會失敗的對照
  - 不碰板子的部分（解析輸出、判定）另有一般的 pytest 測試
- 測試檔進 repo、跟著修正的 MR 一起合併；映像、備份、帳密、金鑰放 repo 外
- 每次跑實機測試都要有測試結果報告，內容包含測試目的；報告與 log 都放 `D:\04. Test Report\<repo>-<日期>-<時間>\`，含金鑰的 flash 備份不放進去：共用的 `tools/board_test/hw_report.py` 在加 `--hardware` 時自動寫 `report.html`、`output.log`、`result.json` 與 `gdb\`（GDB 原始 log），失敗或中途停止也寫。別的 repo 新增 `tools/board_test/` 時從 ci-common `toolkit/board-test/` 帶過去；還沒有這個工具、或只能用腳本加人工操作時，自己寫一份同樣內容的 HTML（整體結果、每項的目的與結果、失敗原因、還原比對、板子 UID、映像 sha256、受測 commit）
- 結果和預期不同（失敗、沒跑成、中途斷掉）時一定要交 `bench-log-analyst` 分析，由 hook `hooks/check_board_test_analysis.py` 讀報告資料夾的 `result.json` 檢查，沒分析就擋下。本來就該失敗的對照（例如修正前的版本）加 `--expect-failure "<原因>"`，不要求分析；加了卻通過時仍要分析
- 跑完在回覆寫出報告的完整路徑；`/issue-bench` 的 `session.md` 也寫上這個路徑
- 結果寫進 issue 或 MR 時，附 pytest 的摘要行與還原的比對結果
- 原因調查可以用臨時腳本；查出原因後，把能重現的檢查補成 HIL 測試
- 現在做不成 HIL 的（要人動手、要好幾塊板、缺設備）：在回覆寫出原因，用現有腳本加程式自動判定，並另開 issue 追蹤，不可以默默略過
- 燒錄前後的檢查仍照 `bench-flash-verification.md`；有 `bench` 的 issue 照 `skills/issue-bench/SKILL.md`

原因：使用者 2026-12-27 要求「以後有硬體測試，都要加入 HIL 流程」。當天 controller#218 用臨時腳本測兩塊控制器的更新，沒有先查 12-25 已合併的 bootloader `tools/board_test/`（!93）；結果靠人看 log，板子沒有自動還原，之後改到同一段程式時也沒有測試可以重跑。

報告的原因：使用者 2026-12-30 要求「跑實機測試都要產生測試結果報告」「報告內容要加上測試目的」。原本結果只印在終端機，視窗關掉就沒有紀錄。同一天指定「測試 log 與報告都放到 `D:\04. Test Report`」。

一定要分析的原因：使用者 2026-12-30 問「怎麼確保測試失敗後 bench-log-analyst 一定會執行」，同意用 hook 擋。沒有 `result.json` 的（臨時腳本、舊報告）hook 看不到，仍靠這條規則。
