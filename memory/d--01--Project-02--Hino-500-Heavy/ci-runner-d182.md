---
name: ci-runner-d182
description: HINO 500 專案的 CI runner 是 D182 上的 runner 4，與 Cubtek_CMC 共用且 concurrent=1
metadata: 
  node_type: memory
  type: project
  originSessionId: 618d2731-1ade-4726-bbcd-1515c41b6c52
  modified: 2026-09-04T03:03:39.885Z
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
- **2026-09-01 runner 那一半已搬走**：D182 的 runner 設定、共用 CI 模板與文件，唯一來源
  改成 GitLab 專案 **`louis/ci-common`**（`runner/`、`docs/`、`templates/`）。
  **本 repo 的 `tools/ci/runner/` 已於 2026-09-04 整個移除**（最後那份指路 README 過期了：
  它寫只 include `bootloader.yml`，但 L1／L2 分層後實際 include 三份）。runner 的任何東西
  ——`DEPLOY.md`／`start-ci.ps1`／`register-instance-runner.ps1`／`config.toml.template`
  ——**這個 repo 都沒有，去 ci-common 找**。本 repo 指向它的入口是 `.gitlab-ci.yml`
  開頭註解與 `include: project: louis/ci-common`。
  搬的原因：這裡和 `Controller_CMC_DH_EJS` 各有一份都自稱來源，四天就分岔。
  D182 現在服務 126、127、129 三個專案。漂移檢查改用 ci-common 的 `runner/check-drift.ps1`。

⚠️ **2026-09-04 遠端整條歷史被 force-push 重寫過**（連根 commit 的 SHA 都換了）。
早於這天的本地 clone／分支與 `origin/main` **沒有共同祖先**，`git pull` 會報 unrelated
histories，要用 `git branch -f main origin/main` 之類的方式直接指過去，不要試著 merge。

GitLab 在 `https://10.10.2.6`（憑證 SAN 只有 `DNS:rdgitlab.com`，連裸 IP 要 `-k`／
`http.sslverify false`）。**REST API 不接受帳號密碼**，Windows 認證管理員裡存的是登入
密碼，只夠 git over HTTP 用；要打 API 得另外開 Personal Access Token。

**沒有 PAT 也能開 MR** —— 用 GitLab 的 push options，走的是 git 不是 API：
`git push -o merge_request.create -o merge_request.target=main -o merge_request.title="..."`
（還有 `merge_request.remove_source_branch`、`merge_request.description`）。push 完 remote
會回一行 MR 網址。這台機器沒有 `glab` CLI，查 pipeline／MR 狀態目前無解，只能開瀏覽器看。

**Louis 不是 GitLab 管理員。** 所以任何要 Admin Area 的東西（instance runner 的
registration token、站台層級設定）都得找別人拿。2026-08-28 決定之後的新專案走
「註冊 instance runner」這條路（`tools/ci/runner/DEPLOY.md` 第 2 節、
`register-instance-runner.ps1`），目前卡在等 admin 給 token —— 腳本本身用一般帳號就能跑。

更詳細的 runner 歷史（從 N442 搬遷、TLS proxy、排程工作）記在鄰近專案
`D:\01. Project\01. Cubtek_CMC\02. Source Code\CLAUDE.md`，本 repo 沒有 CLAUDE.md。
