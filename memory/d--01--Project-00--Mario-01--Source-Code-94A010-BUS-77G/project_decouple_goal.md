---
name: project-decouple-goal
description: "User's long-term goal for 94A010_BUS_77G — decouple and modularize the whole project, not just vehicle.c; also holds the reusable criterion for evaluating external best-practice/PDF documents against this project's real constraints"
metadata: 
  node_type: memory
  type: project
  originSessionId: 6c26fa2a-7cad-433c-8a23-1dc417b229da
  modified: 2026-07-31T05:56:14.818Z
---

使用者的最終目標是把整個 94A010_BUS_77G 專案解耦、模組化，不只是 vehicle.c。原話（2026-07-22）：「整個專案耦和的狀態很高，我最終希望整個專案都可以解耦、模組化」。

**Why**：這次對話深挖 `vehicle.c`／`radar.c` 兩個模組後，發現同樣的耦合模式在兩邊都獨立存在——全域「上帝結構」（`sys`/`sys_cfg`/`radar_var`/`diagn_var`）被幾乎每個模組直接讀寫、客製變體用內嵌 `#if` 而非表驅動/介面化選擇（見 [[reference-issue-tracking-docs]]）。使用者認知到這是全專案共通問題，不只是單一檔案的事。

**How to apply**：
- 這個目標已寫進 `docs/refactor_plan.md` 開頭「總目標」章節，往後任何模組層級的重構討論都應該回頭連結到這個總目標，而不是只當成孤立的單檔案問題。
- 務實路徑已確立：比照 `vehicle.c` 目前唯一被驗證可行的模式——模組專屬架構審查文件（問題+解法+風險評估）→ 拆成小步可驗證的 Phase → 每個 Phase 用 cppcheck MISRA 掃描數字＋上機行為基準比對（見 `docs/vehicle_refactor_cppcheck_baseline.md`）驗證無回歸。**不要建議一次性全專案大重構**——這是裸機韌體、無單元測試框架、要撐幾十種客製變體，只能靠上機實測，大爆炸式重構風險極高。
- 下一個候選模組是 `radar.c`（本次對話已累積深度分析，見 `docs/radar_architecture_notion.md`），但實際排序要看使用者後續怎麼決定，不要自作主張直接開始。
- 每次模組分析發現耦合/變體爆炸類問題時，記得對照這個總目標，判斷是否要往 `docs/refactor_plan.md` 補一筆（見 [[feedback-log-refactor-items]]）。

**2026-07-31 補充：解耦的架構定位確認為「AUTOSAR-lite」，不是字面照搬 AUTOSAR 或 Clean Architecture**。使用者問「解耦方向是類似 AUTOSAR 或 Clean Architecture 那樣嗎」，討論後雙方確認方向：抽兩者共通的核心原則——「每個模組擁有自己的狀態、對外只開放存取函式（getter/setter），其他模組不直接讀寫你的全域變數」——但不導入 AUTOSAR 的 SWC/RTE/BSW 分層＋ARXML 工具鏈（太重、需要程式碼產生器、跟現有「小步 Phase 隨時可 revert」方法論衝突），也不套 Clean Architecture 的同心圓分層＋依賴反轉（這裡沒有「換框架」情境，且其慣用的介面/多型抽象在 C 裡容易變成函式指標表——`key.c` 的多鍵函式指標抽象已被本專案自己的分析判定「沒有真的落地、屬於過度設計」，是個反面案例）。**這不是新方向，只是幫既有做法取名字**：`refactor_plan.md` 裡 #13（alert.c 直接讀 diagnostic/radar/ADC 全域狀態應改呼叫模組介面）、#37（ADC.c 需要匯出查詢介面）、#38（ADC 底層存取仲裁）等十幾項本來就是這個原則的具體實例。往後任何模組的 Phase 設計，只要牽涉到「這個全域變數該讀寫端直接碰，還是該經過擁有端的存取函式」，都可以用「AUTOSAR-lite：擁有權+存取函式，不上 RTE/工具鏈」這個守則來判斷，不需要每次重新討論架構典範選型。

**2026-07-31 再補充：客製變體（`switch_type.h` 的編譯期 `#if`）要不要改成執行期切換，判斷標準是「差異是參數還是演算法」，不是一律搬同一招**。使用者帶來一份外部文件（《編譯期切換改為執行期切換》），主張把 `#ifdef` 客戶巨集改成執行期讀 EEPROM/client_id、綁定唯讀設定表（表驅動設計），差異是邏輯而非參數時用策略模式（函式指標，全部客戶編譯進單一 binary）或建置系統層級的檔案隔離（Makefile/CMake 依客戶選檔案）。討論後結論：**診斷完全成立、部分作法要打折扣**，理由是這個專案的兩個具體限制（文件本身沒有、是這個專案特有的）：
1. 這裡的客戶差異絕大多數不是參數（像文件舉的閃爍 30ms/50ms），而是完整不同的演算法/協定實作——`customer_out.c` 十幾個獨立客製 `warn()` 函式、`radar.c` `BSD_radar_rpt()` 20+ 客製分支、`obd_vehicle.c` 每客戶不同訊號字典，這些用文件的「解法一：策略模式」（全部客戶邏輯都編譯進同一份 binary）會讓 flash 用量隨客戶數暴增。
2. App 的 flash 容量已知吃緊（`app_bootloader_issues_notion.md` 記錄的 `APPLICATION_SIZE`/`APP_HALF_SIZE` 約 224KB 上限問題尚待解決），不是文件講的「現代車用 MCU 這點消耗微乎其微」可以無腦套用的情境。

**判斷標準**（以後評估任何客製變體要不要做執行期切換都套用這個）：
- **純參數差異**（時序/閾值/CAN ID/bit 排列等「值」不同）→ 採用文件的表驅動＋唯讀常數表＋active pointer 模式，對應 `refactor_plan.md #68`（`switch_type.c` 三個預設值產生函式要從複製貼上改成資料表，是目前 Track C 優先度最高的一批）。文件的 `struct + ROM table + p_active_cfg` 寫法可以直接當 #68 的參考實作範本。
- **演算法/協定差異**（完整邏輯不同，不只是數值不同）→ 採用文件的「解法二：檔案層級隔離」（一客戶一個 `.c` 檔＋Makefile/建置系統決定編譯誰），對應既有 `refactor_plan.md #4`（`vehicle_variant_*.c` 客戶拆檔）、`#41`（`customer_out.c` 樣板抽取）。這條路徑仍是編譯期依客戶選檔案（不是單一 binary），達不到文件講的「單一 binary 過 ISO 26262 稽核」的終極效果，但比較符合這裡的 flash 現實，且能解決「giant `#if` 區塊在共用函式裡讓人腦解析不了」這個已經在多個模組架構文件裡反覆出現的真實痛點。
- 文件講的「解法一：策略模式全部編譯進去」**不建議專案層級全面採用**，只在個別已證實 flash 有餘裕的小範圍模組才考慮。
- 文件的「單一 binary 可證明測試覆蓋率」這個 ISO 26262 賣點，在這個專案目前沒有單元測試框架/HIL 的現實下（見 CLAUDE.md「靠建置成功 + MISRA lint + 上機除錯」）還無法真正兌現，先不當成採用理由的主要依據，等測試基礎設施補上後再重新評估。
- 這整個「客製切換要不要改執行期」的重構屬於全專案規模的架構變更，比照既有原則不做一次性大改，而是掛進 Track C 逐模組 Phase 節奏裡執行，不是 Track C 開始前的前置工程。

**2026-07-31 三度補充：過多 if-else 的重構手法（提早返回 vs 查表法+函式指標），採用與否要看分支之間是否共用可變狀態，不是一律套用**。使用者又帶來一份外部文件（《函式存在過多的 if-else 的問題》），主張用 Guard Clauses（提早返回）消除巢狀縮排、用 LUT+函式指標把 O(N) 分支判斷降成 O(1) 查表。討論結論：
- **提早返回（Guard Clauses）：直接採用，不用開獨立 Phase**。零風險、跟 `CLAUDE.md` 既有「新程式碼採現代 C 風格」原則一致，`radar.c` 的 `Target_output_JPB()` 已經有這種寫法。往後每次因為其他原因動到某個函式時，順手拉平它的巢狀 if 即可，不需要為此另外立項或排進 refactor_plan.md。
- **查表法＋函式指標：要挑著用，不是通用解方**，判斷標準是「這幾個分支執行完會不會共用/踩到同一份可變狀態」。答案是「不會」（分支彼此真正獨立、選了誰就只執行誰）才適合，答案是「會」就寧可只做提早返回，不要硬套查表法。這個專案本身就有兩個反面案例可以對照，加上一個正面案例：**正面案例**——`radar.c` 的 `radar_var.func[i] = Radar_BSD;`，每個雷達 ID 綁一個獨立函式指標，運作良好；**反面案例一**——`key.c` 的架構分析已經判定「5 種按鍵手勢的多鍵函式指標抽象」沒有真的落地、屬於過度設計，因為那 5 種手勢共用同一組 `static` 去彈跳狀態、ISR 跟主迴圈分工不對稱，不是真正獨立的分支；**反面案例二（2026-07-31 補充，套用開閉原則 OCP 文件時查證）**——`alert.c:2364` 依 `warn_lv.pa_lv`（`WARN_LV1`/`WARN_LV2`/`WARN_LV3`）分派蜂鳴器行為的 if-else 鏈，結構上跟外部文件範例（依警示等級分派動作）幾乎一樣，但查證後三個分支對 `on_time`/`off_time`/`buzzer_lv2`/`lv2_event` 這組共享狀態的處理方式不對稱——`WARN_LV3` 刻意不設定 `buzzer_lv2`，讓外部第 2392 行的 `if ((buzzer_lv2 == false) && (warn_lv.pa_lv != WARN_LV3))` 能專門避開它，`pa_lv` 這個值本身在「分派」之後還會被外部程式碼重新讀取判斷——不是真正獨立的分支，硬套查表法+函式指標反而更難懂。

**2026-07-31 五度補充：外部文件評估準則（見上方四度補充）已套用第 6-10 份文件，全部結論記錄於此，不重複展開**：第 6 份《全域變數與封裝》→ 驗證既有 AUTOSAR-lite 方向成立，查出 `radar_var` 3 個外部模組 6 處直接寫入的具體案例，補進 `refactor_plan.md #13` 案例三；第 7 份《車用 WDT 設計》→ 部分採用，`#112`（輕量 Alive Supervision）/`#113`（視窗型看門狗）；第 8 份《車用設計 應該加入 RESET 嗎》→ 部分採用，`#114`（Reset Reason 偵測），冗餘設計不採用（警示系統非執行器控制，失效模式類別不到門檻）；第 9 份《車用 bootloader 流程》→ 驗證既有 A/B 提案已涵蓋大部分內容，查出兩個提案沒涵蓋的缺口（`RUN_APPLICATION()` 缺 de-init/VTOR、Commit+重試計數器機制），分別補進 `bootloader_issues_notion.md` 問題 8 與 `bootloader_ab_update_proposal_notion.md` §13/§14；第 10 份《ISR 設計哲學》→ 驗證 CAN ISR 已符合 top-half 規範，但查出 `sys`/`diagn_var` 缺 `volatile`（`radar_var`/`vehicle` 有，不一致），且 Combine 量產組態使用較高優化等級、非純理論風險，記為 `#115`（優先度「高」，是目前最具體的發現）；第 11-13 份《Critical Section》《Race Condition》《優先權反轉》→ 優先權反轉不適用（無 RTOS/Mutex/NVIC 優先權分級），查出 `flash.c` 的 `DISABLE_INTERRUPTS()` 包住整個硬體忙碌等待迴圈、正常行駛期間會阻塞雷達 CAN 接收，補進 `flash_issues_notion.md` 問題 6；第 14 份《開閉原則 OCP》→ 沒有新判斷依據，既有準則已涵蓋，`alert.c` 反面案例補進本節（見上）。往後同類文件持續用四度補充的 4 步法評估，不需要每次重新展開完整論證，只記錄查證結果與結論。
- 文件裡「WCET／分支預測失敗」跟「MC/DC 100% 覆蓋率／ASIL 稽核」這兩個論述，跟前一份文件的 ISO 26262 賣點一樣要打折扣：這裡是 40ms round-robin 排程、Cortex-M4，不是硬即時 RTOS，WCET 精確度不是主要考量；MC/DC 覆蓋率要等有單元測試框架才能兌現。查表法真正該拿來當理由的是「好讀＋好擴充（加新分支不用動舊分支，符合開閉原則）」，不是這兩個車規稽核論點。

**2026-07-31 四度補充：外部技術文件（PDF）評估準則——這是一套已經重複驗證 5 次的通用評估方法，往後任何類似文件都直接套用，不用重新論證**。這次對話使用者陸續帶來 5 份外部文件（編譯期→執行期切換、過多 if-else、DMA+Ring/Ping-Pong Buffer、Macro vs static inline、if/else-if/else 使用情境／MISRA Rule 15.7），每次都要求「不是空泛認同，要對照這個專案實際程式碼給出真正的判斷」。5 次評估下來，浮現出一致的模式：

1. **診斷通常成立，但要拿實際程式碼驗證，不能只憑文件描述抽象接受**——例如查 `radar.c`/`can.c` 確認「有沒有 else 收尾」「有沒有硬體 CAN filter」「有沒有用 DMA」都是直接讀程式碼/查暫存器設定/跑 cppcheck 確認，不是憑印象回答。
2. **文件的推薦解法，其說服力主要建立在 ISO 26262 ASIL B/C/D、100% MC/DC 覆蓋率、AUTOSAR/Clean Architecture 工具鏈、單一 binary 通過稽核這類「車規稽核」論述上——這一整類論述在這個專案目前的現實下都要打折扣，不能當作採用的主要理由**。原因：這是裸機韌體、沒有單元測試框架、沒有 HIL，唯一的驗證手段是建置成功＋MISRA lint＋上機除錯（見 `CLAUDE.md`），MC/DC／ASIL 稽核在這個驗證基礎沒補上之前都還無法真正兌現。
3. **把稽核包裝拆掉之後，只留「對這個專案有具體、可驗證回報」的部分**：跟已知架構債對得上（如 DMA 解決 `#38` 仲裁問題）、跟既有驗證過的工具鏈能力對得上（如 `static inline` 已有 `Src_is_OBD_active()` 先例）、能直接量到數字變化（如 cppcheck MISRA finding 數）——這些才是真正的採用理由。
4. **結論通常是「部分採用」而非全有全無**：拆成「直接採用」（guard clause、macro→static inline、Rule 15.7 補 else）、「條件式採用」（DMA 只在 ADC 做、客製切換依參數/演算法分流）、「不建議」（策略模式全編、UART/CAN+DMA、稽核論述本身當理由），並各自記錄到 `docs/refactor_plan.md`（具體待辦，見 [[feedback-log-refactor-items]]）或本檔案（架構準則）。

**How to apply**：下次使用者再帶類似的外部最佳實踐文件來時，不用重新走一遍完整論證，直接套這 4 步：(1) 對照程式碼查證文件講的現況是否屬實；(2) 找出文件推薦解法背後的稽核類賣點，預設打折扣；(3) 找這個專案自己的具體回報證據；(4) 給出「部分採用」的分層結論並記錄。目前已經套用過的 5 份文件與結論見上方各則補充，`docs/refactor_plan.md` 對應項目為 `#68`/`#4`/`#41`（執行期切換）、`#109`（DMA）、`#110`（macro→static inline）、`#111`（MISRA 15.7 批次掃除），if-else guard clause 準則未開獨立項目。

**2026-07-31 六度補充：新一類文件——聲稱「直接分析本專案實際程式碼」（引用具體函式名/程式片段當作「現有問題」），而非泛用最佳實踐——需要在四步法的第 (1) 步加碼，逐條查證每個具體宣稱，不能照單全收**。使用者帶來三份這類文件（`main_現有設計問題.pdf`／`interrupt_現有設計問題.pdf`／`CAN_現有設計問題.pdf`），逐一比對程式碼後，大多數具體宣稱屬實，但也抓到文件本身的錯誤/誇大——例如「`RXMGMASK=0x1FFFFFFF` 是全開」這句話跟 FlexCAN 標準語意相反（`0x0` 才是不比對/全開，`0x1FFFFFFF` 是嚴格比對每一位元）、「ISR 隨 mailbox 數量線性增長」但 `TX_IDX` 其實是固定編譯期常數、`CAN_IRQ_HANDLE()` 的 TX/RX 互斥實務上因為 IFLAG1 電位觸發應該只是多一次 ISR 重入延遲、不是文件講的資料永久遺失。**這類文件的可信度不能只看它「聲稱分析了你的程式碼」就打折降低查證強度，反而要更仔細查證，因為它們比泛用最佳實踐文件更容易讓人誤以為「都已經對照過程式碼了」而跳過驗證**。查證後最終發現本場最嚴重的具體缺陷：`can.c` 的 `CAN_fifo_buf_put()`/`CAN_fifo_buf_get()` 有裝飾性的假鎖註解、`can_rx_fifo[].qty` 存在真實的 ISR↔主迴圈 RMW 競爭，影響全部三條 CAN 匯流排的每一筆收訊，記為 `#116`（優先度「高」）；其餘查證屬實且值得記錄的項目：`system.c` 的 `Enter_app()`/`Enter_bootloader()` 跳轉缺乏中斷防護，與已知的 Bootloader 側 `RUN_APPLICATION()` 問題對稱，記為 `#117`；`main()` 排程器邊界判斷用 `==` 而非 `>=`，記為 `#118`；`CAN_IRQ_HANDLE()` TX/RX 互斥、`CAN_TX_MSG()` 忙等待阻塞主迴圈約 1ms，分別記為 `#119`/`#120`；`scg_run_cfg()` 的 SIRC 忙等待無逾時併入既有 `#74`。低價值/不建議記錄的部分：`memset` 打洞位元組疑慮、magic number 通用批評——都是已知既有專案文化，沒有新增具體案例，明確不採用文件建議的大改法。
