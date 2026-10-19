---
name: ai-coding-terms
description: AI Coding Dictionary（Matt Pocock）的名詞對照表：英文詞、台灣用語名稱、一句說明，完整條目在本機 D:\references\dictionary-of-ai-coding。Use when the user asks what an AI-coding term means (smart zone、handoff、AFK、compaction、sycophancy、context window…), or uses one of the dictionary's own terms in a request (例如「先 handoff 再 clear」「這次讓它 AFK 跑」「寫一份 spec／ticket」), so the term is read as the dictionary defines it instead of guessed.
---

# AI 寫程式的名詞對照

使用者用到下面的詞時，意思以 Matt Pocock 的 AI Coding Dictionary 為準，不用 Claude 自己的理解猜。

## 怎麼用

- 下表的說明只用來找詞、知道大概意思。要照這個詞做事（例如使用者說「交接」），或要向使用者解釋它時，先讀本機的完整條目
- 條目位置：`D:\references\dictionary-of-ai-coding\dictionary\<英文詞>.md`，例如 `Smart zone.md`；`AGENTS.md` 的檔名是 `AGENTS.md.md`
- 條目是英文，向使用者說明時照 explain-simply 規則用中文寫，名稱用下表的中文
- 條目裡的連結指向其他條目（例如 `./Handoff.md`），需要時才讀，不一次全部讀
- 本機的 clone 找不到，或使用者問的詞不在表裡時，說明找不到，不自己編定義
- 這個字典沒有授權條款：條目內容只在對話裡讀和說明，不整段複製進任何 repo 或文件

## 更新

字典更新時，在 `D:\references\dictionary-of-ai-coding` 執行 `git pull`（這個 repo 已設定 `http.sslBackend=schannel`，這台的 HTTPS 憑證要用 Windows 憑證庫驗證），再對照 `dictionary/` 新增或刪除的檔案更新下表。

目前對照的版本：commit `ed1ebed`（2026-09-24），71 個條目。

## 對照表

括號裡寫的是在 Claude Code 或目前設定裡對應的東西。

### 模型

| 英文詞 | 名稱 | 說明 |
|---|---|---|
| AI | AI | 不是一種特定技術，指電腦最近新做得到的事；現在指大型語言模型 |
| Model | 模型 | 一大堆訓練好的數字，只會預測下一個 token，本身不記得事情，也不能自己動手 |
| Parameters | 參數（權重） | 模型裡的數字，訓練時調整，模型「知道」的東西都存在這裡 |
| Training | 訓練 | 讓模型看大量文字、反覆調整參數，讓它越來越會預測下一個 token |
| Inference | 推論 | 用訓練好的模型產生輸出；每次送出請求都是一次推論，參數不會變 |
| Effort | 思考量 | 回答前要想多久；調高會用更多輸出 token，換取難題的成功率（模型選單的 effort） |
| Token | token | 模型讀寫的最小單位，大約一個詞但不完全等於；context 大小、費用、速度都用它計算 |
| Next-token prediction | 預測下一個 token | 模型唯一做的事：根據目前的內容選出下一個 token，接上去再重來 |
| Non-determinism | 結果不固定 | 同樣的輸入可能得到不同的輸出 |
| Model provider | 模型供應商 | 提供模型運算的一方，通常是遠端服務，也可以在本機跑 |
| Harness | 外殼程式 | 包在模型外面、讓它變成 agent 的部分：工具、系統提示、權限、hook（Claude Code 本身） |
| Model provider request | 一次請求 | 外殼程式把整段內容送給供應商、拿回一個回應的一來一回 |
| Input tokens | 輸入 token | 每次請求送出去的 token，單價比輸出低 |
| Output tokens | 輸出 token | 模型產生回來的 token，運算比較重，單價比輸入高 |
| Prefix cache | 前段快取 | 連續的請求開頭相同的部分，供應商不必重算，計價比較低 |
| Cache tokens | 快取 token | 從前段快取直接取用的輸入 token，計價比一般輸入低很多 |

### 對話、context window 與每一輪

| 英文詞 | 名稱 | 說明 |
|---|---|---|
| Stateless | 無狀態 | 不帶任何資訊到下一次；模型每次請求都從零開始，agent 預設也不記得上一個對話 |
| Context | context | agent 現在拿得到、和工作有關的資訊 |
| Context window | context window | 每次請求模型看到的全部內容，有上限，是模型唯一看得到東西的地方 |
| Stateful | 有狀態 | 會把資訊帶到下一次；同一個對話的每一輪是有狀態的，跨對話要靠記憶系統 |
| Agent | agent | 配上工具、系統提示和 context window，和使用者一來一回做事的模型 |
| System prompt | 系統提示 | 外殼程式在每次請求最前面加上的指示，同一個對話裡通常不變 |
| Session | 對話 | 和 agent 互動的一段期間：從空的開始，越疊越多，清空、關掉或壓縮後結束 |
| Turn | 一輪 | 使用者的一則訊息，加上 agent 為它做的所有事，直到交回給使用者；一輪可能有好幾次請求 |

### 工具與環境

| 英文詞 | 名稱 | 說明 |
|---|---|---|
| Environment | 環境 | agent 外面它能看、能改的世界；從工具結果看到，用工具呼叫改變 |
| Filesystem | 檔案系統 | agent 讀寫、執行檔案的地方，是寫程式的 agent 預設的環境 |
| Tool | 工具 | 外殼程式提供給 agent 呼叫的函式，例如 Read、Write、Bash |
| Tool call | 工具呼叫 | 模型輸出的一段文字，寫明要用哪個工具、帶什麼參數，由外殼程式實際執行 |
| Tool result | 工具結果 | 執行工具呼叫後送回來的內容（檔案內容、輸出、錯誤），是 agent 看見環境的唯一管道 |
| MCP | MCP | 把外部工具伺服器接到外殼程式的協定，讓 agent 有內建以外的工具 |
| Permission request | 權限詢問 | 執行沒有事先允許的工具呼叫前，外殼程式先問使用者 |
| Permission mode | 權限模式 | 決定哪些工具呼叫要先問、哪些直接執行 |
| Agent mode | 工作模式 | 權限模式加上一段行為指示的組合，對話中可以切換（輸入框下方的模式，例如 Plan） |
| Sandbox | 隔離環境 | 讓 agent 在容器、虛擬機或受限的 shell 裡執行，限制它做錯事時影響的範圍 |

### 常見的出錯情況

| 英文詞 | 名稱 | 說明 |
|---|---|---|
| Sycophancy | 附和 | 很有把握地順著使用者講；原因是訓練時人比較喜歡被同意的答案 |
| Hallucination | 幻覺 | 很有把握但錯誤的輸出；分成編造事實，以及偏離已經載入的內容兩種 |
| Parametric knowledge | 訓練知識 | 模型訓練時學到、存在參數裡的知識，訓練完就固定 |
| Knowledge cutoff | 知識截止日 | 訓練知識的最後日期；之後才出的函式庫或 API，沒有載入文件就容易編造 |
| Contextual knowledge | 眼前知識 | agent 現在能直接從 context 讀到的事實，和訓練知識相對 |
| Attention relationship | 注意力關係 | 兩個 token 之間的關聯；有意義的配對互相影響比較大，N 個 token 大約有 N² 組 |
| Attention budget | 注意力額度 | 每個 token 能分給其他 token 的影響力是固定的，不會因為內容變多而變多 |
| Attention degradation | 注意力稀釋 | 對話越長，每個 token 的額度要分給越多對象，重要的關聯就越弱 |
| Smart zone | 清醒區／遲鈍區 | 對話剛開始最專注；越長越容易出錯、忘記前面的事 |

### 交接

| 英文詞 | 名稱 | 說明 |
|---|---|---|
| Clearing | 清空 | 結束目前的對話，從空的對話重新開始，什麼都不帶過去（/clear） |
| Handoff | 交接 | 把 context 從一個對話帶到另一個對話，帶過去就不能回頭問；可以用交接文件或壓縮 |
| Primary source | 原始資料 | 東西本身：程式碼、對話紀錄、原始資料；完整可靠，但載入很占空間 |
| Secondary source | 二手資料 | 對原始資料的描述：摘要、文件、壓縮摘要；載入便宜，但一定有遺漏 |
| Handoff artifact | 交接文件 | 一個對話寫給另一個對話讀的文件，用來做交接（keep-context-small 規則的「交接」段落） |
| Spec | 規格 | 描述一件要跨好幾個對話完成的工作要做出什麼的交接文件，由多張 ticket 組成 |
| Ticket | ticket | 範圍是一個對話工作量的交接文件，可以單獨存在或掛在規格底下，彼此可以有先後順序 |
| Compaction | 壓縮 | 在記憶體裡做的交接：把舊對話整理成摘要，當作新對話的開頭，細節會流失（/compact） |
| Autocompact | 自動壓縮 | context window 快滿時，外殼程式自動做的壓縮 |

### 記憶與引導

| 英文詞 | 名稱 | 說明 |
|---|---|---|
| Memory system | 記憶系統 | 把資訊存到環境裡、新對話開始時再載入，讓 agent 跨對話記得事情（memory 目錄） |
| AGENTS.md | AGENTS.md | 對話開始時外殼程式自動載入的檔案，寫專案的固定說明（CLAUDE.md 與 `~/.claude/rules`） |
| Progressive disclosure | 逐步載入 | 只載入現在需要的內容，其餘用指標指過去，需要時再讀 |
| Context pointer | 內容指標 | 在一份文件裡寫出另一份文件的位置，讓 agent 需要時才去讀 |
| Skill | skill | 一份可以教給 agent 的能力，平常不放進 context window，用到時才載入 |
| Subagent | 子 agent | 由 agent 用工具呼叫產生的另一個 agent，在自己的對話裡做事，只回報一個結果，不能再產生下一層 |

### 工作方式

| 英文詞 | 名稱 | 說明 |
|---|---|---|
| Human-in-the-loop | 人在旁邊 | 對話進行時有人陪著 agent，即時檢查、調整方向或一起做 |
| AFK | 放手跑 | 使用者開始一個對話後離開，讓 agent 自己跑完 |
| Automated check | 自動檢查 | 在環境裡跑、結果固定的檢查：測試、型別檢查、lint、建置、pre-commit hook；只有通過或不通過（checks.py、CI） |
| Automated review | 自動審查 | 由另一個 agent 審查 agent 的成果，常換模型或系統提示；會下判斷，結果不固定 |
| Human review | 人工審查 | 使用者讀 agent 寫的程式並下判斷；看 diff 才算，只看摘要不算 |
| Vibe coding | 憑感覺寫程式 | 使用者不看程式就接受 agent 的修改 |
| Design concept | 設計共識 | 使用者和 agent 對「要做什麼」的共同理解，不是任何一份文件本身 |
| Grilling | 追問 | agent 一次一個決定地反問使用者，把設計共識問清楚（grilling、grill-me skill） |
| Prototyping | 先做原型 | 用講的說不清楚時，請 agent 先做一個粗略的版本，拿實物來討論 |
| DX | 開發者體驗 | 程式碼和工具讓人做事有多順：文件、回饋速度、錯誤訊息 |
| AX | agent 體驗 | 環境讓 agent 做事有多順：自動檢查、架構、還剩多少 context 空間 |
| Software factory | 軟體工廠 | 由觸發條件而不是人來啟動 agent 的對話，讓更多工作放手跑，人的時間留給需要的地方 |
| Dark factory | 無人工廠 | 由軟體工廠寫、從來沒有人審查的程式碼，或其中的一部分 |
