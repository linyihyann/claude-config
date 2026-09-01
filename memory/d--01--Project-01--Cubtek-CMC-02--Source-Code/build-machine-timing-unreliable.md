---
name: build-machine-timing-unreliable
description: "This PC intermittently runs builds/tests 10-100x slow; never trust a single timing measurement, and never leave a long command unbounded"
metadata: 
  node_type: memory
  type: project
  originSessionId: 69d5db74-d11f-4f87-9dea-da94b7939923
  modified: 2026-08-21T01:05:55.020Z
---

這台開發機（同時也是 GitLab runner）會**間歇性地**讓建置與測試慢上 10～100 倍，
沒有徵兆、不會重現。2026-08-20/21 實測到的兩次：

- 同樣 15 個 mutant，`mutate.py --jobs 8` 跑了 **6778 秒**（`--jobs 1` 只要 500 秒）
- 一次單一 `make build` 在**整夜沒有 CI、沒有其他負載**的機器上跑了 **14.6 小時**（冷機 29 秒）
- pre-commit hook 文件寫 ~140s，實測常常**超過 10 分鐘**

**Why:** 硬體是 i5-1240P（4 P-core + 8 E-core，1.7GHz 基頻的 28W 筆電晶片，
`NUMBER_OF_PROCESSORS=16` 很有誤導性），而且掛著**兩套常駐即時防毒**：
Norton Security Ultra 與 Kaspersky Endpoint Security。
**`Get-MpPreference` 會回報 `RealTimeProtectionEnabled: False`，那是因為 Defender
被那兩套接管了，不是因為沒有防毒** —— 照字面讀會得到完全相反的結論（我犯過這個錯，
並據此排除了正確的嫌疑犯）。要看真實情況用
`Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct`。

**How to apply:**
- **任何效能數字都要量兩次以上，而且要確認量的時候機器上沒有別的東西**（CI job、
  使用者自己的 `mutate.py`、你自己上一個背景任務）。單次量測在這台機器上沒有意義。
- **長指令一律 `run_in_background`，而且要主動回頭確認它有沒有卡住。** 不要留一個
  沒有上限的前景指令 —— 我留過一個跑了 14 小時整夜。
- 慢的時候**先懷疑機器，再懷疑程式碼**。
- 相關：[[gitlab-runner-tls-blocked]]、[[uncommitted-work-and-recovery]]
