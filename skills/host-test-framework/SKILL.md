---
name: host-test-framework
description: 把 tools/ 這套主機端韌體測試框架（真韌體原始碼 + 假周邊 + 虛擬時鐘 + mutation 反向驗證 + CI 檢查）移植到另一個韌體專案，或在已經有它的專案裡新增一個測試。Use whenever the user asks to 移植/搬 測試框架、tools 給別的專案用、新專案要加主機端測試、新增一個 BSW 測試、寫 mutant, or to port / reuse tools/test in another firmware repo, set up host-side firmware tests, or onboard a new S32K/S32DS project onto this CI.
---

# 主機端韌體測試框架：移植與擴充

**程式碼上游**：`D:\01. Project\01. Cubtek_CMC\02. Source Code\tools\`

**文件來源（版控裡的那份才是準的）**：同 repo 的
`S32DS_VS_94G002_1u03/docs/ci-standardization.md`，加上根目錄 `CLAUDE.md` 與
`tools/test/README.md`。**這份 skill 是它們的副本**——它住在 `~/.claude/skills/`、不在版控裡，
換機器或換人就沒有了。有辦法讀得到那個 repo 時，以那邊為準；兩邊不一致時是這裡過期了。

這套東西的本體是：**在 PC 上編譯真實的韌體 `.c`**，底下墊一層把 CMSIS 周邊實例巨集重新指向普通
RAM 的假硬體，用虛擬時鐘跑真的 SysTick 與真的排程表，然後從假暫存器讀回燈號/蜂鳴器時序來斷言。
**韌體原始碼一行都不為測試而改，沒有任何 `#ifdef TEST`。** 移植時這條是底線——一旦開始在韌體裡
加測試用的分支，這套的價值就沒了。

---

## 一、三層切分：判斷一個檔案該不該改

只問一個問題：**換一個專案，這段會不會改？** 會改就往下沉，不會改就往上提。

| 層 | 檔案 | 移植時 |
|---|---|---|
| **A 引擎** | `ci/checks.py`、`ci/check_size.py`、`ci/lint_ci_yaml.py`、`ci/cppcheck_to_codequality.py`、`ci/tests/test_checks.py`、`ci/hooks/*`、`test/runner.c`、`test/mutate.py`、`test/dbc/{gen_dbc.py,dbc.c,dbc.h}`、`test/harness/harness.{c,h}` | **原封不動複製，不准改**。裡面零專案字串，多數還有檢查擋著（見第七節；`dbc/dbc.{c,h}` 不在掃描名單內，但它們本來就是通用的 DBC 存取層） |
| **B 平台** | `test/fake/fake_hw.{c,h}`、`fake_flash.{c,h}`、`fake_can.h`（約 850 行含 `fake_firmware.c`） | 同一顆 MCU（S32K144）直接複製；**換 MCU 要重寫這層** |
| **C 專案** | `ci/project.json`、`test/Makefile`、`test/harness/board_<PCB>.c`、`test/fake/fake_firmware.c`、`test/tests/*`、`test/mutants.json`、各基準 JSON | **每案重寫，這裡才是真正要花腦力的地方** |

`fake_firmware.c` 名義上在 B、實質在 C：它逐一寫著這個專案的韌體符號，模組切分一變就要重寫。

**目錄結構不要改名**。`checks.py cmd_test()` 寫死了 `tools/test` 與 `out/bsw_tests.exe`，
`mutate.py` 也假設同一份佈局。

---

## 二、移植到新專案（照順序做，順序有理由）

### 0. 先確認前提

- 主機編譯器（`C:\MinGW\bin\gcc.exe`）、任一個 `make`（S32DS 內附的 msys make 即可）、`python`。
- **`C:\MinGW\bin` 必須在 PATH 上**，只給 gcc 的絕對路徑不夠——見第五節第 1 條。
- 目標韌體是否為 **Cortex-M / ILP32**：`-m32` 是為了讓 host 跟目標同一個資料模型，
  結構佈局與 bitfield 排列才會一致。不是的話這套的斷言基礎要重新想。

### 1. 複製 `tools/` 整棵樹過去

目前沒有 `sync_toolkit.py`，就是手動複製。**不要複製 `out/`、`out-cov/`、`__pycache__/`。**

### 2. 立刻跑 `python tools/ci/checks.py selftest`

**在改任何東西之前跑。** 這是唯一能驗證「複製過來的引擎是完好的」的辦法——複製、改名、
換行字元轉換都可能讓某個檢查安靜地不再判定，而那不會有編譯錯誤。

### 3. 刪掉上一個專案的基準檔（這步最容易被跳過，也最貴）

**照抄過來的基準檔是全綠的，只是它量的是別的專案。** 症狀不是紅燈，是「檢查看起來都在，
而且全綠」。

| 檔案 | 照抄過來會怎樣 |
|---|---|
| `ci/cppcheck_baseline.json` | 直接繼承別人的數千筆容忍額度——規則還在運作，起點是別人的違規數 |
| `ci/flash_layout.json` | 鎖的是別人的 `SYS_CONFIG`，你的結構怎麼移動都不會被擋 |
| `ci/size_budget.json` | 太寬＝等於沒檢查；太緊＝每個 commit 都紅然後被繞過 |
| `ci/warning_baseline.json` | 在量別人的編譯警告 |
| `test/mutants.json` | `find` 是逐字比對別人的原始碼，一條都不會命中（**這個算幸運，它至少會吵**） |
| DBC / 需求確認表 | 是另一台車的訊號與需求 |

**唯一的例外是 `ci/toolchain.json`：照抄是對的。** 它記的是產生那些數字的**工具**是哪一版，
那是**機器**的性質不是專案的性質。它作廢的時機是換機器或工具升版，不是換專案。

### 4. 寫 `tools/ci/project.json`

檢查層的專案入口。三條規則：

1. **環境變數 > `project.json` > 內建預設**。工具鏈路徑（`S32DS_ROOT`／`HOSTCC`／`CPPCHECK_EXE`／
   `CLANG_FORMAT_EXE`）**刻意不放這裡**，走環境變數——那是機器的性質，寫進版控檔案第一個換機器的人就得改它。
2. **只記名字，不抄數值**。位址記巨集名（`ADDR_APP`），數值從標頭檔讀；欄位長度用 `size_from`
   指向韌體自己宣告的符號。抄第二份就是第二個要同步的東西。
3. **找不到設定要大聲失敗**，不要用預設值跑。

`portability.project_tokens` 填新專案的 PCB／客戶變體巨集名——那是可攜性檢查（掃到專案字串就 FAIL）用來確認
「這些名字沒有漏回引擎層」的依據。

### 5. 改 `tools/test/Makefile`（**不歸 `checks.py` 管，改 `project.json` 不會影響它**）

| 變數 | 要做什麼 |
|---|---|
| `PRJ` | 指向新的 app 目錄 |
| `FW_MODULES` | 用**真的**原始碼編進來的模組清單 |
| `TOOL_MODULES` | `tool/` 底下的共用件 |
| `TEST_SRC` | 測試檔清單（含 `harness/board_<新PCB>.c`） |
| `DBC_FILE` glob | **指名檔名家族**（如 `EJS_BDCAN_*.dbc`），不要用裸 `*.dbc` |
| `INCLUDES` | 新專案的 `inc/`、`include/`、`tool/` |
| `-DCPU_...` | 新專案 S32DS 定義的那個裝置巨集 |

**`FW_MODULES` 的取捨是有內容的，不是抄一抄就好。** 判準：**卡在硬體交握上、主機端永遠等不到的
才換成假件，它上面的邏輯一律用真的**。本專案 `flash.c` 刻意不在裡面（它 `while` 等 `FSTAT.CCIF`），
由 `fake_flash.c` 頂替，好讓上面的 `log.c` 真的跑；`timer.c` 則刻意留在真的那一側，因為
「哪一側的燈接哪個 FTM 通道」正是最該被測到的那類錯誤。

### 6. 改 `tools/test/fake/fake_firmware.c`

沒編進 `FW_MODULES` 的模組要在這裡有替身。它跟上一步是**同一個決定的兩半**。
這是清單裡最容易一次弄對的一項——連結器會逐個告訴你少了什麼。

裡面也放**資料擁有者**（`sys`、`sys_cfg` 這些全域狀態）與可以照抄的小函式。本專案把
`can.c` 的 `CAN_fifo_buf_get()` 逐行照抄過來，封包因此能走真的產線路徑進解碼器；
**FIFO 以下（郵箱過濾器、ID 遮罩、鮑率、bus-off）依然不存在，測試不能拿來當那些的證據。**

### 7. 寫 `tools/test/harness/board_<PCB>.c`（照 `board_94G008.c` 改，約 150 行）

**依 PCB 變體命名，不是客戶變體**——決定腳位的是 PCB。三樣東西，全部從韌體讀出來而不是從文件：

1. `g_task_slots[]` — `main.c` 的 `TASK_FUNC[]` **手抄副本**（見第五節第 4 條）
2. `out_now()` / `out_duty()` / `out_buzz_hz()` / `ch_name()` — 腳位與 FTM 通道對應
3. `g_vbat_default_mv` — 靜止時的電瓶讀值

`g_task_slot_qty` 用 `sizeof` 算，不要另外寫一個數字。
**別忘了 `Makefile` 的 `TEST_SRC` 與那條物件規則**，漏了是 `No rule to make target`。

### 8. 寫測試 ← **真正的工作在這**

**不要一次寫完。** 建議分階段，每一階段都要看到綠燈再往下：

- **階段一**：`hw_boot()` + 一個「開機自檢燈亮 N 秒」的測試。這一個綠了，代表建置、假周邊、
  排程表、腳位對應**四件事同時是對的**——這是移植的真正驗收點。
- **階段二**：把需求文件逐列翻成測試。
- **階段三**：mutants、CI 檢查。

寫法見第三節。

### 9. 寫 `tools/test/mutants.json`

跟著測試一條一條寫。`mutate.py --coverage` 這道檢查會逼你寫完。

### 10. 重新產生基準檔

```
python tools/ci/checks.py layout --update-golden
python tools/ci/checks.py lint --update-baseline
python tools/ci/checks.py lint --misra --update-baseline
python tools/ci/checks.py build --config Debug --update-warning-baseline
python tools/ci/checks.py toolchain --update-golden      # 只在換機器/換工具時
```

`ci/size_budget.json` **沒有產生器，是手寫的**：拿第一次成功建置的實測值**加餘裕**。
卡在實測值上的檢查會每個 commit 都紅，然後就被繞過了。

**每一次調高或重錄基準都要獨立 commit**，讓「檢查標準被調低了」在歷史裡看得見。

### 11. git 設定（三件不會自己出現的事）

```
git config core.hooksPath tools/ci/hooks
python -m pip install -r tools/ci/requirements.txt      # pyyaml，唯一的第三方相依
```

- `.gitattributes` 要有 `tools/ci/hooks/* text eol=lf`——CRLF 的 hook 在 `sh` 底下**靜默不執行**。
- `.gitignore` 要加 `tools/test/out/`、`tools/test/out-cov/`、`__pycache__/`。
- **新加的檔案要 `git add`**：pre-commit 判的是暫存區，未追蹤的 `project.json` 等於不存在
  （而且它曾經因此**靜默變成 no-op 並回報成功**）。

### 12. `.gitlab-ci.yml` 與第一個 MR

每個 job 都只是用不同參數呼叫 `checks.py`，**不要在 YAML 裡自己寫一份指令**——那是「本機過了」
跟「CI 過了」能指同一件事的唯一辦法。最後開一個 MR 確認 pipeline 真的綠：
**本機綠 ≠ runner 綠**（工具路徑、clone 深度、環境變數，三種只有 push 才驗得到的失敗）。

---

## 三、在既有專案新增一個測試

### 註冊點有四個，漏掉第 4 個不會有任何提示

1. `tools/test/tests/test_xxx.c` — 測試本體
2. `tools/test/Makefile`：`TEST_SRC` 加一行 **＋** 底下加一條物件規則（沒有 pattern rule）
3. `tools/test/tests/tests.h` — 函式原型
4. `tools/test/tests/tests_common.c` 的 `g_tests[]` — **roster**

**寫了、宣告了、卻忘了加進 `g_tests[]` 的測試，對整套測試而言是不存在的**：它連得起來、
`-Wall -Wextra -Werror` 不會抱怨、永遠不執行。roster 是跟建好的執行檔要的（`--list`），
不是去 parse 原始碼，所以這裡會給出同樣誠實的答案。

### roster 那一格要寫需求原文

```c
{"bsm_turn_blink", "確認表1-9 第二階: 蜂鳴持續 + 警示燈2.5HZ閃爍, 左或右", test_bsm_turn_blink},
```

失敗時 JUnit 報告直接把這串印在 MR 上。**沒有對應需求列的標成「回歸(確認表無此列)」**——
看到它綠燈時才不會誤讀成「客戶要求這樣」。

### 斷言的三條規矩

- **期望值來自外部基準，不要從韌體抄常數**。這是這套測試能構成「獨立檢查」而不是
  「把韌體再寫一遍」的關鍵。有 DBC 就走 `dbc_phys()`／`dbc_pack()`（`gen_dbc.py` 建置時
  把 DBC 轉成 C 表）；沒有就照需求文件，並在註解裡寫明依據。
- **時序用脈衝萃取**（`tl_pulses()` / `tl_gap()`），需求可以幾乎逐字翻譯。
  **兩個半週期都要斷言**：只看亮燈時間的話，亮 200ms、暗 400ms 的燈也會通過「2.5Hz」。
- **容差要對得起時基**。本專案 `TOL` 是 ±30ms，因為 alert 狀態機由 10ms 的 task slot 推進。

### 然後一定要寫 mutant

```json
{
  "id":     "yaw-resolution",
  "file":   "<app_root>/src/obd_vehicle.c",
  "find":   "yaw_rate * 0.005f",
  "replace":"yaw_rate * 0.01f",
  "kills":  ["obd_yaw_rate_decode"],
  "why":    "解析度要來自 DBC，不是韌體裡的常數"
}
```

- `find` 必須在檔案裡**恰好出現一次**。錨點漂走的 mutant 會靜默地停止測試任何東西。
- 判定是**雙向精確比對**：`kills` 裡的測試活下來 = `SURVIVED`（測試沒在做它宣稱在做的事）；
  `kills` 以外的測試也死了 = `COLLATERAL`（擴大 `kills` 或縮小 mutant）。
- 跑 `python tools/test/mutate.py --filter <id>` 驗一下，確認它真的紅。

---

## 四、移植後不可以拿掉的性質

這幾條是這套東西之所以有效的原因，改掉任何一條都會讓它安靜地退化：

| 性質 | 拿掉會怎樣 |
|---|---|
| 韌體原始碼不為測試而改 | 測到的就不是出貨的那份程式碼了 |
| `-include fake/fake_hw.h` 強制注入 | 韌體會去存取真的周邊位址 |
| 假周邊先 include 真 CMSIS 再重導巨集 | 暫存器佈局／bit mask 不再與目標逐位元相同 |
| `-m32` | 結構佈局與 bitfield 排列跟目標不一致 |
| 輸出從假暫存器讀回，不透過 mock | 「哪一側接哪個通道」這類錯誤會被藏起來 |
| 每個測試一個行程 | 韌體約 140 個函式內 `static` 沒有 init 會重設，第一個測試污染第二個 |
| `-MMD -MP` 標頭相依 | 改常數後舊 `.o` 留著，套件對著沒在編的韌體回報 PASS |
| roster 全覆蓋檢查（`mutate --coverage`） | 「測試有被反向驗證過」會退化成「曾經有過」 |

---

## 五、會遇到的問題（每一條都實際發生過）

1. **`C:\MinGW\bin` 掉出 PATH，症狀完全不指向 PATH。** gcc 會去 `libexec/` 叫 `cc1.exe`，
   而**那支要靠 PATH 找 `libgmp-10.dll`／`libmpfr-4.dll`／`libmpc-3.dll`／`libisl-15.dll`**。
   缺了就是 `STATUS_DLL_NOT_FOUND`，gcc 把它轉成 **exit 1 而且一個字都不印**，`make` 只說
   `Error 1`。**判定方式**：直接跑 `C:/MinGW/libexec/gcc/mingw32/<ver>/cc1.exe --version`，
   回 127／沒有輸出就是這條。Git Bash 自帶的 `/mingw64/bin` 是另一套，不能代替。
2. **DBC glob 要指名檔名家族。** 裸 `*.dbc` 會撈到別條匯流排的檔案，而那些檔名常有空格，
   make 把它拆成兩個字、整個建置死在「找不到 `V1.0.dbc` 這個目標」。
3. **標頭檔的 mutant 需要 clean rebuild。** Makefile 的韌體規則沒有標頭相依時，改 `.h` 之後
   `make` 看不出要重建什麼——症狀跟「測試沒發現錯誤」一模一樣。`mutate.py` 已經對非 `.c`
   的 mutant 強制 `clean build`，**還原之後再 clean 一次**，別把這段拿掉。
4. **`g_task_slots[]` 是 `main.c` 的手抄副本，這是已知缺口。** 改了 `main.c` 的排程表，
   測試不會知道（`main.c` 沒有被編進測試）。移植時要在 board 檔的註解裡把這件事寫下來。
5. **`SURVIVED` 有兩種讀法，先分清楚是哪一種**：測試沒能力發現（修測試），或
   **mutant 從來沒被執行到**（修 mutant）。曾經把 mutant 放在訊息解碼的某個 `case` 裡，
   而那個 `case` 在該情境下根本不會執行——**沒有生效的 mutant 不會抱怨，它只會安靜地給出
   「測試沒用」這個結論**。
6. **`--kills-only` 只回答一半的問題。** SURVIVED 照樣完整驗證，**COLLATERAL 驗不到**。
   不要把它的輸出當成完整版的結果貼出去。
7. **clang-format 的 `--lines` 是「敘述」粒度不是「行」粒度**，範圍落在大型 brace 初始化式
   裡面時整個初始化式都會被重排。帶中文描述的表格（`g_tests[]`）應該排除在納管外——
   CJK 算兩欄寬，那張表天生就會撞 100 欄。

---

## 六、專案長得不一樣時怎麼裁

| 差異 | 要動什麼 |
|---|---|
| **換 MCU** | 重寫 Layer B 的 `fake/`（約 850 行）。作法照舊：先 include 真 CMSIS，再 `#undef` + 重導周邊實例巨集；`ENABLE/DISABLE_INTERRUPTS()` 之類的內嵌組語要中和掉。其餘六～八道檢查照樣能跑 |
| **換 PCB（同 MCU）** | 只寫一個新的 `board_<PCB>.c`。這正是那個檔案存在的理由 |
| **沒有 DBC** | `TEST_SRC`／`INCLUDES` 拿掉 `dbc/`，刪掉 `$(DBC_HDR)` 規則。期望值改從協定文件來，並在測試檔頭寫明依據 |
| **沒有 bootloader** | `project.json` 的 `manifest` 省略 `bootloader_dir` 即可（會誠實記成 `"present": false`）；`image.combine` 那組斷言整段不適用 |
| **不是 S32DS 建置** | `checks.py build` 綁 S32DS headless Eclipse，要把 builder 換掉。**其餘檢查（format／layout／test／mutate／lint／manifest／toolchain）不受影響** |
| **不是 GitLab** | 只改 YAML 那層，`checks.py` 一行都不用動 |

---

## 七、可攜性本身有檢查擋著，不要繞過它

`tools/ci/tests/test_checks.py` 的 `EngineLayerIsPortable` 掃 18 個檔案，禁止引擎層出現
`app_root` 與 `portability.project_tokens` 裡的名字（`fake/` 與 `harness/` 是**列目錄走訪**的，
所以新加的檔案預設就受檢查）。**唯一的豁免是 `harness/board_*.c`**——那個檔案存在的理由就是
讓腳位、排程表與變體名字有地方住。

**寫死的專案名在寫它的專案裡永遠不會失敗，只會在下一個專案裡安靜地不再匹配。**
所以這是檢查，不是 review 習慣。要在引擎層加東西而它需要知道專案的名字，答案一律是
**加進 `project.json`**，不是加一個字串。
