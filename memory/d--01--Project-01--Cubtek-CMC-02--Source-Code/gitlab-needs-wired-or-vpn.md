---
name: gitlab-needs-wired-or-vpn
description: GitLab 10.10.2.6 is unreachable when the dev machine is on Wi-Fi alone — check the adapter before suspecting the server
metadata: 
  node_type: memory
  type: project
  originSessionId: 0fc0eedb-b32d-4a91-a25c-4775208df564
  modified: 2026-08-27T03:20:39.979Z
---

`10.10.2.6`（GitLab／`rdgitlab.com`）**只在有線網路或 Fortinet SSL VPN 起來時連得到**。
單靠 Wi-Fi 沒有到 10.10.x 的路由。

2026-08-26 在 N442 上實測：同一個 session 裡 push 與開 MR 都成功，之後有線網路
（`乙太網路`, Realtek PCIe GbE）與 `乙太網路 3`（Fortinet SSL VPN）雙雙變成
`Disconnected`，只剩 Wi-Fi（172.16.1.194 / GW 172.16.1.254），GitLab 就全面連不到了。

**Why:** 這個失敗模式**看起來完全像伺服器掛掉或憑證出問題** —— ping 不通、TCP 443 不通、
HTTPS timeout，三個客戶端一致失敗。而 [[gitlab-runner-tls-blocked]] 教的是「不要只用單一
客戶端下結論」，那條在這裡會把人帶往錯的方向：客戶端全都同意，因為問題根本不在 TLS 層。

**How to apply:** GitLab 連不到時，**先看網路介面卡再懷疑伺服器**：

```powershell
Get-NetAdapter | Select-Object Name, Status
Find-NetRoute -RemoteIPAddress 10.10.2.6 | Select-Object -First 1 InterfaceAlias, NextHop
```

閘道 ping 得到但 `10.10.2.6` 不通、且路由落在 Wi-Fi 上 → 就是這條，接回有線或撥 VPN 即可。
注意 CI runner 在 D182 上，**不受這台連線狀況影響**，pipeline 照跑。
