# 卡住的 CI job 怎麼處理

`rules/auto-commit-push-mr.md` 已授權：卡住的 CI job 或 pipeline，Claude 直接取消再 retry，不用問。指令在 `glab.md` 的「Job 與 pipeline」。

## 判斷卡住

兩項都成立才算：

- job 跑的時間遠超過同一個 job 以前成功時的時間（用 `glab api "projects/:id/jobs?scope[]=success"` 查）
- log 最後一段一直沒有新輸出

只有一項成立時（例如跑得比較久，但 log 還在動），不取消。

## 取消與 retry

- 取消卡住的 job，再 retry 同一個 job；整條 pipeline 卡住時，取消再 retry 整條
- 會發行版本的 job（例如 `release:version`）被取消、又沒有較新的 pipeline 接手時，retry 它，確認版本有發出去
- 同一個 job retry 後又在同一步卡住，就不再 retry，在回覆裡寫出卡住的位置，請使用者到 runner 上處理

## 回覆要寫

取消了哪些 job、為什麼判斷卡住（跑了多久、以前多久、log 停在哪）、retry 後的 job id。

## runner

- `build-pc-d182-ci-common`（id 5，tag `d182`），跑在 D182 上；共用範本在 `ci/ci-common`
- 卡住的 job 會一直占著這台 runner，後面的 pipeline 都要等

## 權限

自動模式的權限檢查會擋下取消 job 的指令，`settings.json` 的 `autoMode.allow` 要有允許 `glab api -X POST .../cancel`、`.../retry` 的說明（設定內容見 `references/permissions-settings.md`）。
