---
name: ci-runner-d182
description: HINO 500 專案的 CI runner 是 D182 上的 runner 4，與 Cubtek_CMC 共用且 concurrent=1
metadata: 
  node_type: memory
  type: project
  originSessionId: 618d2731-1ade-4726-bbcd-1515c41b6c52
  modified: 2026-08-28T07:25:14.189Z
---

HINO 500 重型控制器是 GitLab 專案 **id 129**（`louis/controller-hino-500-heavy`）。
CI 跑在 **D182** 主機的 runner **`id=4 build-pc-d182`**，tag `s32ds-windows`。

那台 runner 是 `project_type`，原本註冊在 Cubtek_CMC（專案 **id 127**,
`louis/Controller_CMC_DH_EJS`）底下且 `locked=true`，所以專案 129 一台 runner 都沒有。
**2026-08-28 已解鎖並掛到專案 129**，現在同時服務 127 與 129。

- ⚠️ 那台是 **`concurrent = 1`**，兩個專案的 pipeline 會互相排隊，不是並行。
  Cubtek_CMC 的變異測試單場約 57 分鐘，撞上就得等。要並行得在 D182 上另註冊一台，
  那需要有人實際登入那台機器（見 `tools/ci/runner/DEPLOY.md`）。
- `.gitlab-ci.yml` 的 `variables:` 寫死的四個路徑（`S32DS_ROOT`／`CPPCHECK_EXE`／
  `HOSTCC`／`APP_ROOT`）在 D182 全部命中，換機器不需要改這個檔案。
- **不要在開發機上更新 `tools/ci/toolchain.json`** —— 那份金檔記的是 D182 的工具版本，
  而 `toolchain:versions` 就在 D182 上跑，改了會直接讓 CI 紅。其他基準
  （warning／size／layout／cppcheck）在開發機上記錄是安全的，因為 toolchain.json
  釘住了決定它們的工具版本，兩台機器都對得上。
- `tools/ci/runner/` 是來源、D182 上 `C:\GitLab-Runner\` 那份是副本，**沒有閘門在守
  兩邊一致**。改了腳本 merge 進 main 不等於 D182 的行為變了。

GitLab 在 `https://10.10.2.6`（憑證 SAN 只有 `DNS:rdgitlab.com`，連裸 IP 要 `-k`／
`http.sslverify false`）。**REST API 不接受帳號密碼**，Windows 認證管理員裡存的是登入
密碼，只夠 git over HTTP 用；要打 API 得另外開 Personal Access Token。

**Louis 不是 GitLab 管理員。** 所以任何要 Admin Area 的東西（instance runner 的
registration token、站台層級設定）都得找別人拿。2026-08-28 決定之後的新專案走
「註冊 instance runner」這條路（`tools/ci/runner/DEPLOY.md` 第 2 節、
`register-instance-runner.ps1`），目前卡在等 admin 給 token —— 腳本本身用一般帳號就能跑。

更詳細的 runner 歷史（從 N442 搬遷、TLS proxy、排程工作）記在鄰近專案
`D:\01. Project\01. Cubtek_CMC\02. Source Code\CLAUDE.md`，本 repo 沒有 CLAUDE.md。
