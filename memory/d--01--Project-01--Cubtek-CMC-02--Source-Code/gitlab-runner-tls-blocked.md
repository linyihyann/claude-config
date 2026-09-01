---
name: gitlab-runner-setup
description: CI runner 現在在 D182（2026-08-24 從 N442 搬過來）；靠釘選的 loopback proxy 連內部 GitLab，clone_url 與 proxy 一樣是必要的
metadata: 
  node_type: memory
  type: project
  originSessionId: 2fa79f35-5785-46cd-92b6-d3a981e9f557
  modified: 2026-08-25T07:38:42.040Z
---

**CI runner 只有一台，在 D182。** 專案 127 上只有 `id=4 build-pc-d182`。
N442 的 `id=3 s32ds-cmc-ejs` 2026-08-24 暫停、**2026-08-25 已 unregister**
（`DELETE /runners/3` → 204，再查 404）。完整建置紀錄在 D182 的
`C:\GitLab-Runner\SETUP-STATUS.md`。

**還沒做的一半**：停掉 N442 上的排程工作 `GitLab-CI-Runner`。unregister 之後那台
的 runner 行程仍會繼續打一個已經不認得它的 coordinator，要在那台機器上操作。

**沒有備援 runner 是想清楚之後的選擇**：暫停中的 runner 要用一樣得有人登入 GitLab
把它打開，所以它換不到「無人值守也能恢復」，只換到「恢復時可以選機器」。
要重建的話 N442 的 `C:\GitLab-Runner\` 都還在，重新 register 即可——
但**它當時跑的是 runner 19.2.1，對 GitLab 14.6.1 差五個大版本**，重建要照下面
「版本要對齊」那條裝，不要照抄舊的。

**退役前的放行條件不要寫成「觀察一到兩週」**（原搬遷文件就是那樣寫的），
那沒有說在觀察什麼。實際用的兩個是可以驗的，而且**「行程活著」兩個都證明不了**：
(1) 刻意重開機一次——2026-08-25 實測 15:20:55 開機 → 15:22:00 proxy →
15:22:02 runner，**順序正確**，`start-ci.ps1` 等 port 的邏輯有效；
(2) 重開後真的跑一條 pipeline——行程活著只證明它在輪詢 API，**clone 那段回來了沒有
只能真的跑一條**（#199 就是死在 clone）。實測 #210 八個 job 全綠、
unregister 之後的 #211 也全綠。

D182 沒有 admin（`CUBELEC\02172` 不在 Administrators），所以**沿用 N442 的兩個權宜作法**：
TLS proxy + 登入時排程工作 `GitLab-CI-Runner`（→ `start-ci-hidden.vbs` → `start-ci.ps1`）。
代表 **CI 只在有人登入 D182 之後才會恢復**；機器重開沒人登入的話 pipeline 只會 pending／stuck。

## 兩件事都是必要的，少一件就爛掉

`rdgitlab.com` 沒有 DNS，憑證 SAN 只有 `DNS:rdgitlab.com`（無 IP SAN），所以不能連裸 IP。

1. **proxy** — `gitlab-tls-proxy.py` 聽 `127.0.0.1:8088`，以 SNI `rdgitlab.com` 對
   `10.10.2.6:443` 做 TLS。`url = "http://127.0.0.1:8088/"`。
2. **`clone_url = 'http://127.0.0.1:8088'`** — **這條同樣是 load-bearing**。
   proxy 只承擔 API 連線，**不承擔 git clone**：GitLab 依自己的 `external_url` 發出
   `https://rdgitlab.com/...` 當 clone URL，解析不了就是七個 job 全部瞬間失敗，
   訊息是 `Could not resolve host: rdgitlab.com`。
   **搬遷文件 `ci-runner-migration.md` 的步驟 4／5 沒有寫這條**，2026-08-24 在 D182 上
   用一次失敗的 pipeline 重新踩到——而它本來就記在這份記憶裡。
   **設定新 runner 前先把這份讀完，不要只看索引行。**

## 憑證：別用單一工具下結論，這條踩過兩次

Kaspersky **逐行程**攔截 TLS，而且複製得很像：**subject、issuer、`notBefore`/`notAfter`
全部照抄，只換公鑰**，所以比對人看得懂的欄位完全分不出來，要比指紋或公鑰。
D182 實測 2026-08-24：

```
openssl.exe 看到  serial B0ECC4A2...176147   ← 真的
python.exe  看到  serial 30C9B979...A15A38   ← 複製品
```

所以 proxy（跑在 python 底下）**必須把兩張都釘**（`gitlab-trust.pem`），
而且要加 `VERIFY_X509_PARTIAL_CHAIN` —— 兩張都是沒有 `CA:TRUE` 的自簽葉憑證，
少了旗標 OpenSSL 不肯拿它當信任錨點。系統信任存放區沒有用（複製品不掛在任何受信任根下）。

**同一個坑的第三種面貌**：`curl.exe` 在 D182 連任何外網都回 `HTTP 000`，
看起來像「這台沒有網路」——其實 Python 與 PowerShell 都通。
2026-08-24 我因此誤判「D182 完全沒有外網」，差點要人去別台機器拷 `gitlab-runner.exe`。

**How to apply**：判斷這台伺服器的 TLS、或判斷這台機器有沒有網路，
**永遠不要只用一個客戶端**。至少拿 `openssl` + `python` 交叉比對。

## 其他還成立的

- **一直回 204 的 runner 是「註冊了、活著、但沒用」**。徵兆在 GitLab 那邊不在 runner 這邊：
  job 顯示 **stuck**、Specific runners 底下空的。tag 只存在伺服器端，`config.toml` 看不到，
  所以診斷不出來。tag 必須是 `s32ds-windows`，對上 `.gitlab-ci.yml` 的 `default: tags:`。
- **runner 版本要對齊 GitLab**。GitLab 是 14.6.1，所以 D182 裝 **14.6.0**。
  最新的 19.3.0 差五個大版本，`--registration-token` 已標 deprecated。
- 一旦 IT 給了 `rdgitlab.com` 的 DNS，proxy 與 `clone_url` 兩條都可以丟掉，
  改成 `url = "https://rdgitlab.com/"` 加 `tls-ca-file`。

相關：[[git-sslverify-disabled-globally]]、[[this-machine-toolchain-layout]]、[[gitlab-api-token]]
