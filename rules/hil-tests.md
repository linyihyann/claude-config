# 硬體測試都要做成 HIL 測試

需要在板子上確認的測試，一律寫成 HIL 測試（pytest 實機測試），放在 repo 的 `tools/board_test/`，不用臨時腳本加人看 log 當作正式結果：

- 開始前先讀 repo 的 `tools/board_test/`（沒有時看 bootloader repo 的，`conftest.py` 檔頭有用法），有現成的就用，沒有才新增一支
- 新增的測試符合下面全部：
  - 標 `@pytest.mark.hardware`，沒加 `--hardware` 時不碰板子
  - 用 `restored_board`：核對探針與產品代碼、測前備份、測後不論通過或失敗都還原並比對
  - 由 `assert` 判定通過或失敗，預期值的依據照 `design-basis.md`
  - 證明它抓得到錯：用修正前的版本跑一次要失敗，或測試裡有一項已知會失敗的對照
  - 不碰板子的部分（解析輸出、判定）另有一般的 pytest 測試
- 測試檔進 repo、跟著修正的 MR 一起合併；映像、備份、帳密、金鑰放 repo 外
- 結果寫進 issue 或 MR 時，附 pytest 的摘要行與還原的比對結果
- 原因調查可以用臨時腳本；查出原因後，把能重現的檢查補成 HIL 測試
- 現在做不成 HIL 的（要人動手、要好幾塊板、缺設備）：在回覆寫出原因，用現有腳本加程式自動判定，並另開 issue 追蹤，不可以默默略過
- 燒錄前後的檢查仍照 `bench-flash-verification.md`；有 `bench` 的 issue 照 `skills/issue-bench/SKILL.md`

原因：使用者 2026-12-27 要求「以後有硬體測試，都要加入 HIL 流程」。當天 controller#218 用臨時腳本測兩塊控制器的更新，沒有先查 12-25 已合併的 bootloader `tools/board_test/`（!93）；結果靠人看 log，板子沒有自動還原，之後改到同一段程式時也沒有測試可以重跑。
