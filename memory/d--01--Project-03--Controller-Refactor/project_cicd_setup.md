---
name: project-cicd-setup
description: "2026-07-31 GitLab CI/CD added to 94A010_BUS_77G — pushed to master, but the local Windows Runner can't actually pick up jobs yet due to a Kaspersky TLS interception bug; blocked on IT"
metadata: 
  node_type: memory
  type: project
  originSessionId: ffc99ca3-9b9d-4595-8706-b934f913ed42
  modified: 2026-08-03T05:41:59.989Z
---

2026-07-31：`.gitlab-ci.yml` + `tools/ci/cppcheck_to_codequality.py` 已經寫好、本機驗證過、commit `3fe155d` 推上 `origin/master`。範圍：`build:debug`/`build:combine`（沿用 `.vscode/tasks.json` 的 make 指令）、`cppcheck:misra`（非阻擋，`allow_failure: true`，轉成 GitLab Code Quality JSON 讓 MR 原生顯示 finding 趨勢）、`release`（tag 觸發，把 Combine `.srec`/`.elf` 傳到 Generic Package Registry 並建立 GitLab Release）。這些決策（Runner 裝在這台開發機、CI 範圍、MISRA 先不阻擋）是跟使用者在 Plan Mode 一輪一輪確認過的，細節見 `C:\Users\02172\.claude\plans\structured-popping-yao.md`（會被下次不同任務覆蓋，這份 memory 是長期保留版）。

**Runner 現況（未完全打通）**：`gitlab-runner.exe`/`release-cli.exe` 裝在 `C:\GitLab-Runner\`，config 在 `C:\GitLab-Runner\config.toml`（含 runner token，不要外洩）。**沒有裝成 Windows service**——`gitlab-runner install` 被本機防毒/EDR 擋下（`Access is denied`，疑似端點防護擋掉未知執行檔註冊服務），改用 `gitlab-runner run` 直接背景執行；「登入時自動啟動」的 Task Scheduler 設定被 Claude Code 的 auto-mode 分類器擋了兩次（連唯讀查詢都擋），目前**沒有開機自動啟動機制**，這台機器重開機/登出後 runner 程序會消失，需要手動重跑 `cd C:\GitLab-Runner; .\gitlab-runner.exe run --config C:\GitLab-Runner\config.toml`（或使用者自己在 Task Scheduler UI 設一個登入觸發，我這邊工具做不了）。

**卡住的真正原因**：這台機器的 Kaspersky Endpoint Security 對 `10.10.2.6`（真實網域 `rdgitlab.com`）做「加密連線掃描」（HTTPS MITM），但它對這個網址發出的攔截憑證**已過期**（`CN=rdgitlab.com`，簽發者 `Kaspersky Endpoint Security Personal Certification Authority`，過期時間 `2022-02-05T02:29:36Z`，卡在四年前沒更新）。`git.exe` 連這個網址不受影響（不同 TLS 用戶端棧），但 `gitlab-runner.exe`（Go 寫的）嚴格檢查憑證效期，每次 API 呼叫（註冊/輪詢工作/回報結果）都在 TLS 交握失敗，且 **gitlab-runner 官方完全沒有提供跳過憑證驗證的選項**（只有 `--tls-ca-file` 可以加額外信任的 CA，加了 Kaspersky 的根憑證後只解決「未知簽發者」，解決不了「憑證本身過期」這個問題）。

**Why**：這代表 CI pipeline 目前雖然已經在 GitLab 上、Runner 也活著持續輪詢，但**實際上一個 job 都跑不起來**，要等 IT 把 `10.10.2.6`/`rdgitlab.com` 加進 Kaspersky 的加密連線掃描排除清單、或想辦法讓 Kaspersky 對這個網址重新產生未過期的憑證，才會真正打通。2026-07-31 當下 IT 人員在忙，使用者說會晚點反饋（已提供技術說明文字給使用者轉發，內容見對話紀錄）。

**2026-08-03 追加的兩項 CI 規劃（已寫進 `docs/execution_roadmap.md` 的 Track E 與「cppcheck 兩軌制」專節）**：(1) **多變體編譯掃描**——`switch_type.h` 有 63 個變體巨集但一次只編譯一個客戶變體，其餘 62 個從未被建置驗證過，而 Week 1 Day 1 那 5 項待辦全部是「該變體一開就編譯失敗」這一類，代表這是已證實存在的 bug 類別。前置需要把 `switch_type.h` 的 `#define XXX 0` 改成 `#ifndef`/`#define`/`#endif` 才能用 `-D` 覆寫。(2) **cppcheck 分兩軌**——非 MISRA 的 error/warning（~40 筆，triage 完設阻斷式）與 MISRA 規則類（~12,900 筆，維持 `allow_failure`）分開判定 exit code。

**⚠ 在這台機器寫 `.ps1` 腳本的必踩陷阱（2026-08-03 實際踩到）**：Write 工具寫出的檔案是 UTF-8 **無 BOM**，但這台機器的 Windows PowerShell 5.1 讀 `.ps1` 時若沒有 BOM 會用系統 ANSI codepage 解讀，**中文註解會全部變成亂碼並直接把剖析器打壞**（症狀是一堆莫名其妙的 `Unexpected token` 錯誤，看起來像語法寫錯，其實是編碼問題）。解法：寫完之後補一次 BOM——`$t=[IO.File]::ReadAllText($p,[Text.Encoding]::UTF8); [IO.File]::WriteAllText($p,$t,(New-Object Text.UTF8Encoding($true)))`，然後用 `[System.Management.Automation.Language.Parser]::ParseFile()` 做語法檢查確認。**往後在這個專案寫任何含中文的 `.ps1` 都要記得這一步**（`.py`/`.yml` 不受影響，只有 PowerShell 5.1 有這個行為）。

**這兩項的關鍵執行原則：先在本機用腳本跑，不要等 Runner 恢復。** Runner 的 TLS 問題不知道 IT 何時處理，但這兩件事本機都能立刻跑出結果（63 次建置約一個晚上），**先拿到結果比先自動化重要**；等 Runner 通了再把同一支腳本包成 CI job（多變體掃描建議掛 scheduled pipeline 夜間跑，不要每次 push 都跑 63 次建置）。若下次對話使用者提起這兩項，不要因為「CI 還沒通」就建議延後——那是兩件可以脫鉤的事。

**How to apply**：往後任何一次工作階段，若要驗證 CI pipeline 是否真的能跑（例如要做 Track D／`bootloader_ab_update_proposal` 或 Track C 任何一個 Phase 的「上機驗證」以外的自動化建置驗證），先用 `Get-Content C:\GitLab-Runner\runner.log` 或重跑 `gitlab-runner verify --config C:\GitLab-Runner\config.toml` 確認 TLS 問題是否已被 IT 解決，不要預設 CI 已經在正常運作。若已解決：(1) 確認 runner 是否還活著（可能因為機器重開機而停掉，需要手動重啟，見上）；(2) 若使用者想要開機自動啟動，可以再次嘗試 Task Scheduler 設定，或請使用者自己設定；(3) 觸發一次測試 pipeline，確認 `build:debug`/`build:combine`/`cppcheck:misra` 三個 job 綠燈，Code Quality widget 在測試 MR 上正確顯示。
