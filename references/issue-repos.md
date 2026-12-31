# `/issue-*` 的 repo 參數

`/issue-triage`、`/issue-implement`、`/issue-bench` 的 `<repo>` 照下表找主 clone，GitLab 專案由那個 clone 的 `origin` 決定。

| `<repo>` | 主 clone |
|---|---|
| `basestation` | `D:\01. Project\smart-road-active-warning-system_basestation` |
| `bootloader` | `D:\01. Project\smart-road-active-warning-system_bootloader` |
| `controller` | `D:\01. Project\smart-road-active-warning-system_controller` |
| `firmware-workflow` | `D:\01. Project\98. firmware-workflow` |

- 表上沒有的名稱、或路徑不存在時，停下來問使用者，不猜。`ci-common` 沒有 issue（開在 `firmware-workflow`）
- 目前的對話可以在任何資料夾。`git`、`glab`、`issue_status.py` 一律在那個主 clone 裡執行（每個指令前加 `cd "<路徑>" &&`），skill 裡寫的「repo 裡」指的都是它
- 目前的對話不在那個 repo 時，它的記憶不會自動載入，開始前先讀 `C:\Users\02172\.claude\projects\<代號>\memory\MEMORY.md`，沒有這個檔就略過。代號是把主 clone 路徑的 `:`、`\`、空白、`.`、`_` 換成 `-`
