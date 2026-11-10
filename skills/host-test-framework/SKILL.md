---
name: host-test-framework
description: 主機端韌體測試（CMake + CTest + Unity + FFF，引擎在 ci-common toolkit/host-test/）的移植與擴充：在電腦上編譯真的韌體 .c、接上假周邊、一個測試一個行程執行，再用 mutate.py 反向驗證。Use whenever the user asks to 移植/搬 測試框架、新專案要加主機端測試、新增一個測試、寫 mutant、把 Makefile 版的主機端測試改成 CMake 版（例如 basestation）、改主機端測試的引擎, or to set up host-side firmware tests, add a host test or mutant, or onboard an STM32CubeIDE/CMake firmware repo onto the host-test CI jobs.
---

# 主機端韌體測試：移植與新增測試

這套測試在電腦上用 MinGW gcc 編譯**真的韌體 `.c`**，底下接假周邊（假的 flash、暫存器、HAL 標頭），
用 CTest 一個測試一個行程執行；再用 `mutate.py` 故意把韌體改錯，確認對應的測試真的會失敗（反向驗證）。

**依據（以這三處為準，這份 skill 是摘要，不一致時是這裡過期）**：

| 內容 | 位置 |
|---|---|
| 規定與原因 | firmware-workflow repo 的 `test-tools-evaluation.md`（`D:\01. Project\98. firmware-workflow`），先看〈4. 規定總表〉 |
| 引擎正本 | ci-common `toolkit/host-test/`（`D:\01. Project\99. ci-common`，v3.6.0 起），CI job 在 `templates/stm32cubeide-cmake.yml` 最後三個 |
| 範例專案 | bootloader（`D:\01. Project\smart-road-active-warning-system_bootloader`，分支 `AB_Bank`）的 `tools/test/`，`CMakeLists.txt` 的註解與 `README.md` 寫了每個設定的原因 |

**底線：韌體原始碼不為測試而改，沒有 `#ifdef TEST`。** 在韌體裡加測試用的分支，測到的就不是出貨的那份程式。

CMC 等還沒改 CMake 的專案用自己 repo 裡的舊版（`Makefile`＋`runner.c`＋`CHECK` 巨集），以那個 repo 的
`tools/test/README.md` 為準，這份 skill 不適用（評估文件〈4〉`mutate.py` 一列：新版只放在 ci-common，舊版留在各自的 repo）。
只有第三節「改了程式之後要跑哪些 mutant」兩種版本都照做（什麼時候跑哪些，規定在 coding-rules skill「改完程式後跑哪些測試」）。

---

## 一、哪些檔案可以改

| 層 | 檔案 | 怎麼處理 |
|---|---|---|
| 引擎 | `tools/test/engine/`（Unity、FFF、`THIRD_PARTY`、`host_test.cmake`、`host-gcc.cmake`、`host-test-presets.json`、`discover_tests.cmake`、`check_standins.py`、`requirement.h`、`mutate.py`），`tools/ci/` 的 `check_requirements.py`、`check_toolchain.py`、`crap.py`、`gitlab_junit.py`、`toolchain.json`，共 23 個檔（ci-common 3.16.0 起） | 從 ci-common 複製，**專案裡不改**。CI 的 `toolkit:host-test` 比對這 23 個檔的 sha256，少一個或內容不同就 FAIL。要改照第四節 |
| 專案 | `tools/test/CMakeLists.txt`、`CMakePresets.json`（只 include 引擎的 preset）、`fake/`、`harness/`、`tests/`、`mutants/<模組>.json`（ci-common 4.0.0 起，3.x 是單一的 `mutants.json`），`tools/ci/project.json` | 每個專案自己寫，bootloader 的同名檔案可以當範本 |

---

## 二、移植到新專案

下圖是移植的順序，每一步通過才做下一步：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart TD
    A["0. 確認工具與環境變數"] --> B["1. 從 ci-common 複製引擎"]
    B --> C["2. 寫 CMakeLists.txt、CMakePresets.json、project.json"]
    C --> D["3. 寫假周邊與替身"]
    D --> E["4. 先寫一個測試，本機三行指令通過"]
    E --> F["5. 照需求寫其他測試，每個測試配 mutant"]
    F --> G["6. .gitlab-ci.yml 加三個 job，開 MR 看 pipeline 通過"]
```

### 0. 工具與環境變數

| 工具 | 怎麼找到 |
|---|---|
| MinGW 32 位元 gcc 6.3.0 | 環境變數 `HOSTCC`（D182 是 `C:\MinGW\bin\gcc.exe`），**gcc 所在的資料夾也要在 PATH 上**（第七節第 1 條） |
| Ruby 3.4.12 | 環境變數 `RUBY_EXE`，執行 Unity 的 `generate_test_runner.rb` |
| CMake、Ninja、Python 3 | PATH |

gcc 和 Ruby 的版本記在 `tools/ci/toolchain.json`，`python tools/ci/check_toolchain.py` 檢查。

目標要是 Cortex-M（ILP32）：`-m32` 讓結構在主機上的排列和板子相同，韌體從 flash 讀的結構才對得上。

### 1. 從 ci-common 複製引擎

在專案根目錄（PowerShell，`<ci-common>` 是 ci-common 的 clone，先 fetch 到最新的 `main`）：

```
Copy-Item -Recurse -Force <ci-common>\toolkit\host-test\engine\* tools\test\engine\
Copy-Item -Force <ci-common>\toolkit\host-test\ci\* tools\ci\
```

不要從別的專案複製：專案裡的副本可能比 ci-common 舊。

### 2. CMake 專案與 `project.json`

編譯器、ABI 旗標、preset 由引擎提供（ci-common 3.16.0 起，評估文件〈5〉「引擎提供的建置部分」），專案只寫自己才知道的部分：

- `CMakePresets.json` 只寫 `{"version": 10, "include": ["engine/host-test-presets.json"]}`。preset 指定 toolchain 檔
  `engine/host-gcc.cmake`：檢查 `HOSTCC`、gcc 的資料夾在 PATH 上、`CFLAGS`／`LDFLAGS` 沒設定，加上 ABI 旗標
  `-std=gnu11 -m32 -g -O0 -fshort-enums -mno-ms-bitfields`。`CMakeLists.txt` 不再寫這些，也不在 preset 設 `CMAKE_C_FLAGS`
  （cache 有它時 toolchain 的 ABI 旗標整組被略過）
- `include(engine/host_test.cmake)`
- 先建替身函式庫（`add_library(test_support STATIC fake/… harness/…)`），再用
  `host_test_firmware(firmware SOURCES <韌體檔>... SUPPORT test_support)` 建韌體函式庫：互相連結、覆蓋率都在裡面。
  要編進測試的韌體檔**逐一列出**（〈4〉「韌體檔案」）
- 替身標頭抄了真標頭的巨集值時，`host_test_check_standins(firmware MACROS … REAL … STANDIN …)`。`REAL` 不存在 configure 就停止；
  它所在的資料夾不在 `app_root` 底下時，寫進 `project.json` 的 `test.source_dirs`，`mutate.py` 的工作區才有
- `include_directories` 把 `fake/` 排在專案的 `inc/` 前面，韌體 include 的標頭才會用到假的那一份
- 韌體路徑寫小寫的 `src/`、`inc/`：`mutate.py` 只把 `app_root` 底下這兩個資料夾（加上 `test.source_dirs`）複製到它的工作區
- 每個測試檔呼叫一次 `add_host_test(<名稱> SOURCE tests/<名稱>.c LIBRARIES test_support COMPILE_OPTIONS ...)`
- 測試程式和替身加 `-Wall -Wextra -Werror`；韌體不加（韌體在主機的編譯器下會有警告，例如位址放在 `uint32_t`）
- 要用 `objcopy` 時用 `${CMAKE_OBJCOPY}`（`host-gcc.cmake` 設成 gcc 同一個資料夾的那一個）

`tools/ci/project.json` 給 `mutate.py` 讀：`app_root`（放 `src/`、`inc/` 的資料夾）、`test.build_dir`（`out`）。

`.gitignore` 加 `tools/test/out/`、`__pycache__/`。

### 3. 假周邊與替身

判斷要用真的還是假的：**在主機上等不到的硬體交握換成假的，它上面的邏輯用真的。**
例如 bootloader 的 `sig.c` 要用 PKA、HASH，主機上沒有，所以不編譯，由 `fake/fake_sig.c` 代替；
`bank.c` 的判斷邏輯用真的，接在假的 flash 上。

假的 HAL 標頭（bootloader 的 `fake/stm32u3xx_hal.h`）只宣告韌體用到的符號，常數值抄自 `Drivers/` 的原檔。
韌體多用一個符號就編譯失敗，這是刻意的：新用到的周邊要有人決定怎麼模擬。

替身用 FFF 還是手寫，照評估文件〈7〉的判斷順序：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart TD
    A["替身函式"] --> B{"板子上這個函式會返回？"}
    B -->|"不會（例如重置）"| H["手寫"]
    B -->|會| C{"測試要檢查的只有<br/>呼叫次數、參數值、回傳值？"}
    C -->|"否：要記資料內容、<br/>要算結果、要依狀態判斷"| H
    C -->|是| F["FFF"]
```

例子（bootloader）：`__get_IPSR`、`Feed_WatchDog` 用 FFF；`NVIC_SystemReset` 板子上不會返回，手寫並用
`longjmp` 跳回測試；`Calculate_CRC32` 要真的算 CRC，手寫。有狀態的替身不另外包 FFF 的 `custom_fake`。

### 4. 先寫一個測試

先寫一個最簡單的測試（例如開機後讀一個狀態），在 `tools/test` 執行：

```
cmake --preset host-test
cmake --build --preset host-test
ctest --preset host-test
```

這一個通過，代表建置、假周邊、引擎都接好了，再往下寫。寫法見第三節。

### 5. 照需求寫其他測試

把需求文件逐節翻成測試，每寫一個測試就在 `mutants/<模組>.json` 加對應的 mutant（第三節）。

### 6. CI

`.gitlab-ci.yml` include ci-common `main` 的 `templates/stm32cubeide-cmake.yml`，加四個 job（寫法照 bootloader）：

```yaml
toolchain:host-test:
  extends: .stm32cubeide-cmake:host-test-toolchain
  stage: check

toolkit:host-test:
  extends: .stm32cubeide-cmake:host-test-drift
  stage: check

test:host:
  extends: .stm32cubeide-cmake:host-test
  stage: test
  needs: ["toolchain:host-test"]

test:mutation:
  extends: .stm32cubeide-cmake:host-test-mutation
  stage: test
  needs: ["toolchain:host-test"]
```

`stage`、`needs` 寫在專案：job 名稱由專案決定，範本不能指名。`test:host` 的 job 逾時是範本的 `timeout: 1h`
和 `JOB_TIMEOUT_SECONDS: "3600"`，要改時兩個一起改（單一測試的逾時由它算出，〈8〉）。

`test:mutation` 是 mutation job（ci-common v3.8.0 起）：只在排程 pipeline 跑（每天 12:00，〈4〉「CI」），runner 標籤
`d182-mutation`、`interruptible: false` 寫在範本，專案不用寫。`timeout:` 照〈8〉決定，下圖是順序：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart TD
    S["第一次加 test:mutation：不寫 timeout:<br/>用範本的 24h，合併後 play 排程"] --> A
    A["看 CI 上 test:mutation 的 log<br/>記下 mutate.py 印出的 worst case"] --> B{"超過排程間隔 24 小時？"}
    B -->|是| C["不寫 timeout:，用範本的 24h"]
    B -->|否| D["test:mutation 覆寫 timeout:<br/>為 worst case 的秒數"]
```

用 CI 上印的值，不用本機的值：worst case 由單一測試的逾時算出，單一測試的逾時又由最慢的測試時間算出，
要用真的會跑 job 的 runner 量到的時間。2026-11-02 basestation 本機印 `7870s`，CI 上印 `7929s`，用本機的值
碰到最壞情況時 job 會在 mutate.py 跑完前被 GitLab 砍掉（使用者 2026-11-03 決定改用 CI 的值）。

例子（2026-11-02 排程 pipeline）：basestation 印出 `worst case 7929s`，比 24 小時短，寫 `timeout: 7929s`；bootloader
印出 `worst case 164135s`（約 45.6 小時），不寫。兩個都在註解寫實測的 mutant 數、測試數，mutant 數或測試數改變時重算。

MR 合併後在 GitLab 建排程（GitLab 14.6 的 CI/CD → Schedules）：`ref` 是主要分支、cron `0 12 * * *`、時區 `Asia/Taipei`。
push、merge request 的 pipeline 不會有 `test:mutation`；要立刻確認時在排程頁按 play。

建排程前先把 mutation runner 開放給專案（Settings → CI/CD → Runners，`build-pc-d182-mutation` 按 Enable，或
`glab api -X POST "projects/<id>/runners" -f runner_id=6`）。它是 project 型的 runner，只會接已開放專案的 job；
有 `d182-mutation` 標籤的只有它，沒開放時 `test:mutation` 會一直 pending（2026-11-10 controller pipeline 1116）。

最後開 MR 確認 pipeline 通過。本機通過不代表 runner 通過：工具路徑、環境變數只有在 runner 上才驗證得到。

---

## 三、在既有專案新增一個測試

1. 在 `tests/test_<檔名>.c` 寫 `void test_<名稱>(void)`。同一個檔案裡的 `test_` 開頭函式會自動登記，不用另外列清單；
   **新的測試檔**要在 `CMakeLists.txt` 加一個 `add_host_test()`
2. 函式第一行寫 `REQUIREMENT("§<章節>: <需求原文>");`。沒寫的話 CI 的 `test:host` FAIL；測試失敗時 GitLab 報告會顯示這一行
3. 斷言用 Unity 的 `TEST_ASSERT_*`：
   - 參數順序是**期望值在前、實際值在後**
   - `_MESSAGE` 的訊息只能是固定字串，不能帶 `%u`；比對數值時 Unity 自己會印出期望值和實際值
   - 期望值來自需求文件，不從韌體抄常數，並在註解寫明依據。從韌體抄的話，韌體的值錯了測試也會通過
4. 在 `mutants/<模組>.json` 加 mutant（bootloader 的實際例子，放在 `mutants/bank.json` 的 `{"mutants": [...]}` 裡）：

   - 檔名用 mutant 改到的韌體模組名稱（改 `bank.c` 放 `bank.json`）；只是慣例，`mutate.py` 只看 `file` 欄位
   - id 在所有 `.json` 裡只能出現一次，重複時 `mutate.py` 停止並寫出兩個檔名
   - 沒有 `mutants/` 時 `mutate.py` 停止，不讀舊的 `mutants.json`（評估文件〈9〉「mutant 目錄」）


   ```json
   {
     "id": "ident-magic-ignored",
     "file": "V3_nonTrustZone_changegroup/Core/Src/bank.c",
     "find": "\tif (ident->magic != IDENT_MAGIC)\n",
     "replace": "\tif (0)\n",
     "kills": ["test_refuse_no_ident"],
     "why": "12.4: 只看其他欄位，magic 不同的檔案也會被接受"
   }
   ```

   - `find` 在檔案裡要**剛好出現一次**；`kills` 寫 CTest 的測試名稱（有 `test_` 前綴）
   - 結論雙向比對：`kills` 裡的測試通過＝SURVIVED（測試沒在檢查它說的事）；`kills` 以外的測試失敗＝COLLATERAL
     （擴大 `kills` 或縮小 mutant）；`kills` 全部失敗而且至少一個是逾時＝TIMEOUT（算符合，結論分開寫）
   - COLLATERAL 的 log（ci-common 3.10.0 起）在每個多殺的測試後面寫它是失敗還是逾時、跑了幾秒：
     `also killed test_fail (failed, 0.037s), test_slow (timed out, 12.053s)`。`failed` 是 mutant 真的影響到那個測試；
     `timed out` 也可能是機器忙碌讓測試變慢，先在本機用 `--filter` 重跑再判斷（評估文件〈15〉）
   - ci-common 4.0.1 起，`kills` 以外的測試**只有逾時、沒有失敗**時不算 COLLATERAL：結論印 `killed`，
     後面寫 `not judged, timed out outside kills: test_slow (9.680s)`，算符合目錄，總結另外計數。
     原因：controller pipeline 1116 的 `csq-timeout-resend`、`rx-buf2-restart` 因 runner 忙碌讓 `test_session_day`
     超過 T 而被判 COLLATERAL，本機不設逾時單跑兩個都通過。代價：mutant 讓 `kills` 以外的測試卡死（無窮迴圈）
     時也不會被標出來，只看得到這行提醒
5. 在 repo 根目錄確認：

   ```
   python tools/test/engine/mutate.py --filter <id>    這個 mutant 會讓 kills 的測試失敗
   python tools/test/engine/mutate.py --coverage      每個測試都有 mutant
   ```

   全部 mutant 跑一次時不加 `--filter`（bootloader 109 個約 26 分鐘）。每個測試的逾時是「最慢的正常測試 × 1.25 ＋ 4 秒」
   （PIT 的預設值，〈8〉）；ci-common v3.7.0 和更早的 `mutate.py` 要給 `--job-timeout`，v3.7.1 起已拿掉。

### 改了程式之後要跑哪些 mutant

什麼時候跑哪些（每次改程式、新增或修改測試與 mutant、完整執行），規定在 coding-rules skill「改完程式後跑哪些測試」，
這裡只寫指令：

- **每次改程式**：`mutate.py --coverage`（CMake 版 `tools/test/engine/mutate.py`，Makefile 版 `tools/test/mutate.py`）。
  兩版都會檢查每個 mutant 的 `find` 在 `file` 裡剛好出現一次（CRLF 換成 LF 後算）、每個測試都有 mutant，不跑 mutant，幾秒完成
- **只跑幾個 mutant**：
  - Makefile 版：`--file <git diff --name-only 印出的路徑>`（可以重複給），或 `--filter <id 的一部分>`。
    2026-11-02 controller 的 bank.c 5 個，1 分 23 秒
  - CMake 版（ci-common v3.7.1）：**沒有 `--file`**，只能用 `--filter <id 的一部分>` 選 id。每次執行都會先編譯、
    跑一次沒改過的程式，要選的 id 分好幾組時不一定比完整執行快。2026-11-02 決定不把 `--file` 加進引擎：bootloader
    128 個 mutant 有 83 個在 bank.c，只跑改到的檔案省得不多，引擎又要先改 ci-common 再複製到各專案
- **完整執行**：不加選項（2026-11-02 本機量到：controller 122 個 `--jobs 4` 9 分 22 秒，bootloader 128 個約 36 分鐘）。
  依據：Makefile 版 `mutate.py`（controller）開頭的說明寫，完整執行要放在排程的 pipeline 或特意安排的本機執行，不放在 git hook
- `--kills-only` 更快，但看不到 COLLATERAL（第七節第 8 點），只在同一個函式反覆修改時用，不能當作這次改動的結論

---

## 四、改引擎

引擎要改時先改 ci-common，再複製到各專案，不直接改專案裡的副本：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
flowchart LR
    A["改 ci-common<br/>toolkit/host-test/"] --> B["python tools/toolkit_checksums.py --write<br/>更新範本裡的校驗碼"]
    B --> C["ci-common MR 合併、自動發版"]
    C --> D["第二節第 1 步的兩行 Copy-Item<br/>複製進每個專案"]
    D --> E["專案的 toolkit:host-test<br/>比對 23 個 sha256"]
```

- ci-common 的 pipeline 會檢查範本裡的校驗碼和 `toolkit/` 相同（`toolkit_checksums.py --check`），
  並執行三支 CI 程式的測試（`tests/host-test/`）。本機執行：
  `PYTHONPATH=toolkit/host-test/ci python -m unittest discover -s tests/host-test -p "test_*.py"`
- ci-common 刪掉的檔案，`Copy-Item` 不會從專案刪掉，要手動刪
- 三支 CI 程式的測試只放在 ci-common，不複製進專案

---

## 五、從 Makefile 版改成 CMake 版（例如 basestation）

規定見評估文件〈6〉，bootloader（MR !1）、basestation（MR !1）都做過一次。

| Makefile 版 | CMake 版 |
|---|---|
| `g_tests[]` 登記 `{"名稱", "需求原文", test_名稱}` | 不登記；函式第一行 `REQUIREMENT("§…")`（開頭統一成 `§`） |
| `CHECK(條件, "格式 %u", ...)` | `TEST_ASSERT_TRUE_MESSAGE(條件, "固定字串")` |
| `CHECK_EQ(實際值, 期望值, ...)` | `TEST_ASSERT_EQUAL_*_MESSAGE(期望值, 實際值, ...)`，**順序對調** |
| `mutants.json` 的 `kills` 寫 `名稱` | 寫 `test_名稱`，依模組拆進 `mutants/<模組>.json`（ci-common 4.0.0 起） |
| `runner.c`、`Makefile`、`CHECK` 巨集 | 刪掉 |

- `Makefile` 裡測試以外的步驟照搬成 CMake；替身標頭抄巨集值的比對用 `host_test_check_standins()`（〈4〉）
- 舊的替身照第二節第 3 步的圖逐一分類，只計次的換 FFF
- 舊的測試標「回歸」、需求文件沒有對應章節時，先在需求文件找到或補上章節，`REQUIREMENT` 才有 `§` 可以寫；
  找不到依據的數值列進需求文件的待確認事項（basestation 在 §3.3 補了 0x12、0x28）
- 舊的 `CHECK` 失敗後會繼續執行，所以舊測試有 `CHECK(x != NULL); if (x != NULL) {…}` 的寫法。Unity 的斷言失敗就停止這個測試，
  改寫時拿掉這種 `if`；前面沒有斷言的 `if` 是測試本身的邏輯，保留
- 確認方式（〈13〉）：
  1. 測試數量不變，名稱只多 `test_` 前綴
  2. 改寫前先用舊引擎跑一次全部 mutant，記下每個的結論；新引擎跑出來每一個都要一樣，不一樣的逐筆說明原因。
     這一項證明改寫斷言沒有讓測試變得不嚴格
  3. 拿掉一個 `REQUIREMENT`，CI 要 FAIL

---

## 六、不可以拿掉的性質

| 性質 | 拿掉會怎樣 |
|---|---|
| 韌體原始碼不為測試而改 | 測到的不是出貨的那份程式 |
| `-m32` | 結構排列和板子不同，從 flash 讀的資料對不上 |
| `-fshort-enums -mno-ms-bitfields` | enum 和有 bit-field 的結構，大小與欄位位置和板子不同；編譯和測試都不會報錯 |
| `fake/` 排在專案 `inc/` 前面 | 韌體 include 到 `Core/Inc/` 的同名標頭，帶進整個 HAL 與 app 的設定結構（bootloader README〈檔案〉） |
| 一個測試一個行程（CTest 用 `-n` 執行單一測試） | 韌體裡的 `static` 變數沒有重設，前一個測試影響下一個 |
| `REQUIREMENT()` 與 CI 的檢查 | 測試和需求的對應只剩下記憶，失敗時報告也看不到是哪一條需求 |
| 每個測試都有 mutant（`--coverage`） | 「測試反向驗證過」退化成「曾經驗證過」 |
| `noTestsAction: error` | 沒有任何測試登記時 ctest 顯示通過 |

---

## 七、遇過的問題

1. **`C:\MinGW\bin` 不在 PATH 上，gcc 回 exit 1 而且不印任何訊息。** `cc1.exe` 靠 PATH 找
   `libgmp-10.dll` 等 DLL。引擎的 `host-gcc.cmake` 會檢查，PATH 沒設好時 configure 就停止。
   Git Bash 的 `/mingw64/bin` 是另一套 gcc，不能代替
2. **需求原文不用 Unity 的 `TEST_MESSAGE`**：Unity 2.7.0 把 32～126 以外的 byte 印成 `\xNN`，中文會變成一串跳脫碼。
   `REQUIREMENT()` 直接用 `printf` 印
3. **GitLab 報告裡的中文變亂碼**：CTest 依主控台碼頁解讀測試的輸出，碼頁 950 時 JUnit 檔的中文是亂碼。範本的
   `test:host` 先執行 `chcp 65001`
4. **GitLab 14.6 沒有 `CI_JOB_TIMEOUT`**（15.7 才有），用它算逾時會得到 0，等於不設逾時。所以 job 逾時另外寫在
   `JOB_TIMEOUT_SECONDS`
5. **mutate.py 不要和其他耗 CPU 的工作同時跑**：逾時是用「沒有其他程式在跑」時量到最慢的測試算的。試做時 6 個工作目錄平行跑，
   正常的測試也超過逾時，87 個 mutant 只有 38 個符合目錄
6. **讀到 NULL 而當掉的 mutant 會記成 TIMEOUT**：Windows 處理當掉的程式要 2.2～5.8 秒，超過單一測試的逾時。
   這是符合目錄的結果，不是錯誤
7. **SURVIVED 有兩種原因，先分清楚**：測試沒有能力發現（修測試），或 mutant 改的那行在這個測試裡根本沒執行到（修 mutant）
8. **`--kills-only` 只跑 `kills` 裡的測試**，看不到 COLLATERAL，不能當作完整的結果
9. **跑到一半停掉 `mutate.py`（TaskStop、/clear），之後的結論都不能用**：正在跑的 mutant（`--jobs` 個）的測試程序被結束，
   記成 COLLATERAL（幾乎所有測試都「失敗」）；後面的全部記成 BUILD。2026-11-02 controller AB_Bank_Testing：
   4 個 COLLATERAL 緊接 30 個 BUILD。log 最後沒有 `exit=` 或出現這種一整串時，從停掉的地方之後重跑
10. **測試檔名不要有 `update`、`install`、`setup`**：Windows 的 UAC 把檔名有這些字、沒有 manifest 的 32 位元程式當成安裝程式，
    執行時要求系統管理員權限。建置時 `discover_tests.cmake` 執行 `-l` 失敗，訊息是「The requested operation requires elevation」。
    basestation 的 `test_update.c` 因此改名為 `test_ab.c`（測試名稱不變，`mutants.json` 不受影響）
