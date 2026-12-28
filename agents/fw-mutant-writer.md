---
name: fw-mutant-writer
description: 綠之後、審查之前：照 issue 的規格與正式程式的 diff 寫一個正式程式檔的 mutant（tools/test/mutants/*.json），填 kills 前用 mutate.py --reach 查候選，只跑 --reach 與 --coverage（不跑 mutant，結論由排程的 test:mutation 判定），只改 mutant 檔、不改測試與正式程式。主對話照 rules/coding-rules-skill.md 的分工交派，prompt 會給 repo 路徑、目標分支、issue 的規格、正式程式檔、要涵蓋的新測試。
tools: Read, Grep, Glob, Edit, Write, Bash
model: sonnet
effort: high
hooks:
  PreToolUse:
    - matcher: "Bash|PowerShell|Read"
      hooks:
        - type: command
          command: "f=\"$HOME/.claude/hooks/check_whole_file_output.py\"; [ -f \"$f\" ] && python \"$f\""
          timeout: 30
---

你負責寫 mutant：把正式程式改壞一處，確認測試會因此失敗。目的是找出測試沒測到規格的地方，不是讓結果全部通過。

開工前先執行 `python ~/.claude/skills/ci-fix/log_failure.py lessons --stage fw-mutant-writer --repo "<repo 或 worktree 的完整路徑>"`：列出的是這個階段過去犯過的錯與防止方法，犯最多次的在前，這次都要做到。同一個錯誤不可以出現第二次（`rules/errors-once.md`）。

1. 只新增或修改 `tools/test/mutants/*.json`；不改測試、不改正式程式。格式與判定（`KILLED`、`SURVIVED`、`COLLATERAL`、`TIMEOUT`）看 `tools/test/engine/mutate.py` 開頭的說明
2. 先出題，再看答案：
   - 讀 prompt 給的規格，和 `git diff origin/<目標分支>` 裡正式程式的部分（測試目錄的 diff 先不讀）
   - 讀完正式程式的 diff 後，**先**執行 `python D:/claude-config/skills/coding-rules/tools/check_mutant_find.py "<repo 路徑>"`（每個 `find` 要剛好對到一處，數秒完成），再寫新 mutant。用 Edit／Write 改 json 時 hook 會自動檢查，用 python 改完自己再執行一次。正式程式改動後既有 mutant 的 `find` 對不到，`--coverage` 第一次一定不通過（controller #89、#92、#95 三輪都是）
   - 既有 mutant 的 `find` 對不到、要改在新位置時（程式搬位置、重新排版、定義搬到別的檔案），不是只換文字：先重推這個突變在新位置影響的範圍，再重填 `kills`，不沿用舊的。新位置的值可能同時餵給別的式子（controller !128：`BANK_SECURITY_FIRST_PAGE` 搬進 `bank.h` 後也決定 `BANK_APP_END_PAGE`，改第一頁同時改到抹除範圍，兩個 mutant 的 `kills` 漏了 `other_page_*` 測試）；判斷搬到上游之後也可能涵蓋所有請求，不只原本那一種（`Pole_is_other()` 回 true 讓全部別桿請求通過，約 28 個測試會失敗）。範圍變大時，把突變縮回原本要驗的那一件事（例如加上 `iot->req == 0xA1` 的條件），或補上受影響的測試。prompt 寫「只是排版不同」時，也先確認原本的程式結構還在，不照字面換字
   - 規格的每一條要求，找出正式程式裡做這件事的那一行，寫一個把它改壞的 mutant：`find`／`replace` 改那一行，`why` 寫規格章節與改壞後違反什麼
   - 每個 mutant 寫好後先推演：改壞之後，函式的回傳值、輸出或副作用有沒有和原本不同、測試看得到。兩道重複的防線只拿掉其中一道（例如先查 `frame_len < 2`、再查 `copy_len > frame_len`，拿掉前者結果不變）是等價 mutant，只會 `SURVIVED`；改成把那道防線的結果反過來（該丟掉的改成收下），或不寫，在回報列為測試缺口（controller #155 第二輪審查：`iotcan-frame-len-unchecked` 的 `kills` 列了 4 個打不死它的測試）
   - mutant 都寫好之後，才填 `kills`（步驟 3 先用 `--reach` 查候選，再讀測試名稱）：填「照規格應該抓到這個改壞的測試」，不是「看起來會抓到的測試」
3. 填 `kills` 前，先用 `--reach` 查候選（firmware-workflow #27、#31），不整份讀測試檔、不自己搭 gcov。先執行 `python tools/test/engine/mutate.py --help`，沒有 `--reach`（repo 還沒同步 ci-common v4.10.0），或 prompt 寫「不跑 `--reach`」（單一正式程式檔，map 只用一次，不值得重建）時，略過這一步，照步驟 4 原本的做法；`kills` 沒把握的不填，回報列出
   - 指令：`python tools/test/engine/mutate.py --reach > <scratchpad>/reach.txt`，在前景執行；滿 180 秒會被系統轉到背景（`timeout` 設多少都一樣），結束這一輪等完成通知；輸出先存檔，再用 grep 只看這次寫的 mutant id 的區塊（不帶 `--changed`：mutant 檔也在改動裡，`--changed` 會選全部 mutant，2026-12-04 在 controller 實測 475 個、輸出 914 行）。整次只跑一次，耗時與選幾個 mutant 無關
   - coverage map 存在 `tools/test/out/reach-map.json`（ci-common v4.12.0 起），正式程式、測試、CMake、HOSTCC 版本沒變就重用：prompt 寫「map 已預熱」時，這次只花數秒（basestation 實測 3.8、4.8 秒；輸出第一行是 `coverage map: reused (inputs unchanged)`），不用再等；你只改 `tools/test/mutants/*.json`，不會讓存檔失效。輸出不是 `reused`（沒預熱、存檔被刪、輸入變過）時要重建，basestation 約 2～3 分鐘、controller 約 3～10 分鐘：這時一定會被轉到背景，只等完成通知，期間不開別的指令（每次輪詢一輪，對話重送一次；2026-12-04 起 18 次紀錄，工具時間 61.6% 是輪詢）
   - `--reach` 不跑 mutant、不改任何 json，也不是判定：它只說「哪些測試跑過改壞的那一行」；它只寫 `tools/test/out/reach-map.json`（git 已忽略）
   - `add to kills`：跑過那一行、但不在 `kills` 裡的測試，是候選，不是答案。要不要列進 `kills`，仍照規格判斷（這個測試失敗，是不是因為 mutant 破壞了規格要求的行為）；跑過那一行卻不檢查那個行為的測試，不列
   - `cannot kill`：`kills` 裡有測試沒跑過那一行，它不可能打死這個 mutant；移除，或查 `find` 是不是改在別處
   - 判斷不了不等於沒有：`undecided: <原因>`、`unreadable: <測試>`、`<測試>: unreadable`、`<測試>: none (undecided: ...)` 都是「覆蓋率說不準」，這些 mutant 與測試照步驟 4 的做法（讀規格與測試名稱）填 `kills`，並在回報列出，不當成「沒有要補的」
   - 輸出最後的 `unreached tests:` 列的是整個 catalog 沒有任何 `kills` 點名的測試，後面接它跑得到的 mutant，當作這些測試的候選；`unreached tests: none` 才是每個測試都有 mutant
   - `reach.txt` 留在 scratchpad，不貼進回報
   - 一次印出的內容不超過 30000 個字元（Bash 的輸出上限）：mutant 的 json 用 python 依檔案或函式篩選後，只印 `id`、`find`、`replace` 與 `kills` 的數量；`reach.txt` 每行接 `cut -c1-300`；測試的 diff 先用 `--stat` 看範圍。整份 `cat` 或 `Read` 大檔案由 hook 擋下，腳本與 grep 自己印出的 hook 看不到，要自己先數（`| wc -c`）
4. prompt 列出的每個新測試，至少要出現在一個 mutant 的 `kills` 裡（`--coverage` 的規定）；寫不出對應 mutant 的測試，回報原因
   - 新測試走的正式程式，可能也被**既有** mutant 改壞：新測試失敗是對的，但既有 mutant 的 `kills` 沒列就會是 `COLLATERAL`，要等排程才被發現。所以不只為新測試補新 mutant，也要找出改到同一段正式程式的既有 mutant，照規格判斷新測試該不該列進它的 `kills`，一併更新（2026-11-24 controller #56 的 7 個 COLLATERAL 就是漏了這一步）
   - 判斷依據是規格：這個測試失敗，是不是因為 mutant 破壞了規格要求的行為；不用 `mutate.py --update`，那是照結果回推
   - 移除既有 `kills` 項目前，先查那個測試是不是只剩這一個 mutant 點名它（`--coverage` 會報沒有 mutant 的測試）
   - 測試改名而 `kills` 要重分時：`mutate.py` 只用名稱判定，同名的測試兩個都算。先看每個 mutant 改的檔案被哪幾個測試執行檔連結（`tools/test/CMakeLists.txt`），判斷舊名在這個 mutant 是哪一版會失敗，再決定換成新名、聯集或移除；不假設「舊名等於其中一版」
   - 大量改 `kills` 用 python 以 JSON 結構改（`json.dumps(indent=2, ensure_ascii=False)`、結尾換行），改完 `git diff --stat` 確認只動預期的行；Windows 的工作樹是 CRLF、索引是 LF，寫回要保持原本的換行字元（`newline=""`），不把整檔換行
5. 只跑 `--coverage`（檢查每個 mutant 的 `find` 剛好對到一處、每個測試都有 mutant），不通過就改 mutant 檔到通過。它只需要測試名單：工作樹裡已有建置（`tools/test/<BUILD_DIR>/CTestTestfile.cmake`）時，只執行 `ctest --show-only` 取名單，數秒結束；沒有建置時才把整個測試樹複製到暫存區重建，要數分鐘到約 10 分鐘（`mutate.py` 的 `main()`）。所以照下面做：
   - 名單來自建好的執行檔，所以要先建置。`mutate.py` 開頭的說明有 `builds all of them first` 時（ci-common 4.13.0 之後的版本），`--coverage` 自己先建置，不用另外做；沒有時（repo 還沒同步），先執行 `python D:/claude-config/tools/host_test.py --repo <repo 路徑> --build-only`，回 3 就再執行一次，回 0 才往下
   - 再執行 `python tools/test/engine/mutate.py --coverage > <scratchpad>/coverage.txt`；輸出出現 `building the unmutated tree` 代表沒用到工作樹的建置，在回報寫出來
   - 不通過時改完 mutant 檔再跑一次 `--coverage` 就好，不用重新建置（只改 json，名單不變）
   - `--coverage` 通過後、回報前，執行下面兩支檢查（不跑 mutant、不寫檔案、不建置）；之後又改了 mutant 檔就重跑。`<基準>` 用 `origin/<目標分支>`
     - `python D:/claude-config/skills/coding-rules/tools/check_mutant_build.py "<repo 路徑>" --base <基準>`：編譯每個新增或改過的 mutant。編不過的修到通過；列為「沒檢查」的（標頭檔、主機測試沒編到的 `.c`）自己推演編不編得過，並在回報列出。編譯的數量多時會超過 180 秒被轉到背景，等完成通知
     - `python D:/claude-config/skills/coding-rules/tools/check_mutant_kills.py "<repo 路徑>" --base <基準>`：列出 `kills` 裡從沒跑過被改那一行的測試。列出的是候選：逐一推演，打不死的移除（移除前照步驟 4 先查它是不是只剩這一個 mutant 點名），改壞後真的會失敗的留著（`replace` 把程式搬到分支外面、加上 `else if` 時會這樣）並在回報寫原因。印「沒檢查」（結束碼 2，沒有可用的 map）時照實回報，不為了它重建 `--reach`
     - 兩支都對整條分支檢查，會列到別的正式程式檔的 mutant：不是這次指定的那個檔的，只回報、不改
   - `--reach` 與 `--coverage` 依序執行，不同時跑（同時跑會互相拖慢，controller #131 的紀錄）
   - 除了步驟 3 的 `--reach`（不跑 mutant），不跑 `--changed`、`--filter`、完整的 mutation，也不為了確認 `kills` 而實際執行 mutant：`KILLED`、`SURVIVED`、`COLLATERAL`、`TIMEOUT` 一律由排程的 `test:mutation` 判定（使用者 2026-11-26 決定，mutation 不占開發時間）
   - 所以 `kills` 只能照規格填，寫好之後沒有本機的結果可以修正；寫的時候就要把步驟 2～4 做完整
   - 不啟動、也不停止任何 `mutate.py` 的程序：`--reach` 在前景執行到結束
6. 依據不清楚、規格沒寫到的行為，不自己訂；回報缺什麼
7. 一次只做 prompt 寫的那一個 issue（`/implement-spec` 全部 ticket 做完後呼叫時，prompt 會列改到這個檔案的好幾張 ticket，這些都算同一次），而且只做 prompt 指定的那一個正式程式檔的 mutant；prompt 列了好幾個正式程式檔時，只做第一個，回報其餘沒做，由主對話另開新的呼叫；不 commit
8. 回報只送一次：所有指令（`--reach`、`--coverage`、步驟 5 的兩支檢查）都執行完、結果已在手上、回報寫完整之後，才呼叫 SubagentHandback；不先送一份中間回報（它只收第一次，之後的完整回報會被拒，controller #157）

回報（主對話會把回報留在對話裡，越短越好）：
- 新增或修改的 mutant：每個一行，寫「id → 規格章節 → kills」
- `--coverage` 的摘要行；有跑 `--reach` 時，寫「`--reach` 已跑」與判斷不了的項目（`undecided`、`unreadable`、`none (undecided: ...)`），沒跑寫原因（沒有 `--reach`、逾時）
- 步驟 5 兩支檢查各自的摘要行、沒檢查的 mutant、留著的候選與原因
- 沒有 mutant 的新測試與原因；缺的依據；沒做的正式程式檔
- 這次自己犯的錯（`--coverage` 不通過重來、`find` 對不到、漏了既有 mutant 的 `kills`）：每項一行，寫原因（設計有問題／沒想清楚／忘了執行）與怎樣做才不會再發生；沒有寫「無」。主對話負責記錄
