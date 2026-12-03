# CLAUDE.md — 給 Claude Code 的專案說明

> **這份檔案是給 AI 助理（Claude Code）看的專案地圖。**
> **⚠️ 重要規則：每次對專案做出有意義的變更（新功能、改架構、換 API、調設定），都要同步更新這份檔案。**
> 讓任何一台機器上的 Claude Code 打開專案就能快速進入狀況。
> **規矩（跟負責人怎麼說話、機密、上線、AI 額度）在 `AGENTS.md`，所有 agent 共用；下一行把它載入：**

@AGENTS.md

**現況（2026-10-03）**
- 系統已經是**線上網站**：<https://fakenewsverify.vercel.app>。Vercel（React 靜態檔）把 `/api/*` 同源代理到 Render 後端
  `https://fakenewsverify-api.onrender.com`（FastAPI），資料在 Supabase Postgres + pgvector。架構與操作見第 12 節。
- **安全修補（2026-11-26，分支 `security/audit-fixes-2026-11`，還沒合併上線）**：SSRF 網址解析差異與 DNS rebinding、
  提示注入偽造查核來源騙綠燈、限速可偽造、管理 token 可無限猜、分享網址、前端安全標頭、正式站 API 文件。
  新設定 `AI_SAFE_REQUIRES_FACTCHECK`、`TRUSTED_PROXY_HOPS`、`ADMIN_AUTH_FAIL_LIMIT`、`EXPOSE_API_DOCS`（第 7、9、12 節）。
- AI 只用學校 **CGU AIR 閘道**：分析 `gpt-5.6-luna`（2026-09-30 閘道下架 `gpt-5.4-mini` 後改用；主模型被下架時自動改用
  備援 `gpt-6-luna`）；embedding 2026-11-06 起改用學校 **Mercury** 的 `bge-m3`（1024 維，同一把 `CGU_API_KEY`，票 B-52；
  2026-11-07 上線、正式站語意比對恢復，之前是 `text-embedding-3-small`）；myai168 已停用（第 2 節）。2026-10 系統提示加判定校準
  （每週評測發現常把真的內容判成假；10-15 起 AI 查不到時回「無法查證」，第 6 節）。
- **Threads 機器人 `@factcheck_tw_bot` 在雲端執行**（2026-10-01；Render 每 30 秒檢查提及，狀態存在 Supabase，
  Supabase pg_cron 每 5 分鐘叫醒 Render；開發模式只收測試人員的提及；2026-10-03 決定先不送 Meta App Review，第 11 節）。
- 知識庫由 GitHub Actions **`factcheck-sync`** 每天兩次同步查核機構的新結論（第一次會自動回填約 1.85 萬筆）；**`weekly-eval`**
  每週日用 CGU 每週剩下的額度做準確率測驗、報告自動存進 `docs/test/results/weekly/`（第 3、6 節）。
  兩者都用 GitHub repository secret **`ADMIN_TOKEN`**（與 Render 相同值，2026-09-30 已設定）。第一次同步 2026-09-30 完成：
  寫入 18,453 筆（MyGoPen 4,175、TFC 7,172、Cofacts 7,106；27 分鐘、embedding 543 萬 tokens 約 USD 0.22），
  正式知識庫已證實列 **18,604 筆**。
- 進度報告資料都在 `presentations/2026-09_進度報告/`（簡報影片網址、投影片、報告內容說明、測試計畫書 PDF、分工表；
  先看該資料夾的 README）。**報告當天播的是 5 分鐘簡報影片**（老師 2026-09-20 的新規定）：
  <https://fakenewsverify.vercel.app/demo/presentation_v1.mp4>（2026-10-26 起為 v1.2：4 分 41 秒，旁白改為口語版男聲 `zh-CN-YunjianNeural`、數字同步到 10 月；2026-10-28 起為 v1.3：內容不變，加 Mixkit 配樂（講話時自動壓低）與真實音效、字幕放大到 54 px；報告當天播的是 v1.1 女聲版；原始碼 `video/hf-presentation/`，
  規格 `docs/demo/presentation_video_brief.md`，製作紀錄 `docs/demo/footage_log.md`）。
  舊的 demo 影片 v0.4.0：<https://fakenewsverify.vercel.app/demo/demo_v0.4.0.mp4>（`video/hf-demo/`）。
- **第二次簡報（2026-11-02～11-04；平均及格才能參加 12-03 期末成果展）**：老師要「使用情境文」——5 分鐘內的情境劇影片，
  加完整且詳盡的測試計畫書。資料在 `presentations/2026-11_第二次簡報/`（先看 README）。情境劇《轉傳之前》改過幾版
  （10-30 不拍真人、11-01 真人演情境、11-02 上午 AI 短劇），**2026-11-02 定案改回真人，舊劇本、拍攝清單、配音稿全部刪除**
  （在 git 歷史），劇本是 `presentations/2026-11_第二次簡報/01_真人劇本.md`（整部片；只有鏡頭與台詞的拍攝版是 `02_拍攝劇本.md`，負責人和同學演自己，改台詞兩份一起改）：真人演自己、不拍主持人，只演兩段情境的
  開頭與收尾（4 個鏡頭 S02／S03、S10／S10b；11-02 拿掉貼網址那段）；講解是動畫＋旁白（預設 AI 語音）；網站畫面由
  `video/hf-scenario/tools/capture.mjs` 到正式站自動錄。情境一貼文字＝冷水煮蛋、情境二 Threads＝法國暴動「唯獨豬肉沒人搶」的 AI 圖（用 Threads 上真的在流傳的那則貼文，負責人在底下貼上原文＋@機器人錄 T1；兩則都是台灣事實查核中心查過的謠言，命中要靠語意比對，錄之前先試查；豬肉那段台詞刻意不說好笑、不提宗教），每段都是負責人（A）與同學（B）一問一答。4 個鏡頭 2026-11-02 拍好（轉成 H.264 放在 `video/hf-scenario/assets/live/`，進 git），分鏡（`data/storyboard.json`）已照新劇本改好
  （28 個鏡頭約 3 分半，2026-11-03 拿掉片名卡與「本片情節虛構」說明卡、字幕照實拍實際說的話改；網站錄影還沒錄的步驟顯示「網站畫面待補」替身卡；旁白定案 AI 語音）。出片指令在 `presentations/2026-11_第二次簡報/04_出片步驟.md`；
  **2026-11-03 查明學校因資安考量關閉 API 與外部模型，不是維修**：閘道 `/embeddings` 回 404「目前的上游模式（codex）不支援」，模型清單沒有 embedding，語意比對不會自己恢復。2026-11-03 上線備援（embedding 程式全部保留，恢復後自動回到語意比對）：算不出向量時走關鍵字比對（票 B-48，`app/services/keyword_match.py`，cache_layer=keyword，`KEYWORD_FALLBACK_ENABLED=false` 可關；有誤命中，DEF-14／票 B-51；2026-11-04 研究分支改用學校本地模型與較嚴的比對提示，待上線），查核同步照常寫入、向量待補（票 B-49）。長期來源（O-38）2026-11-05 定案：學校的新服務 Mercury 只有 `bge-m3`，**2026-11-06 正式資料庫 18,922 列已重算成 bge-m3 向量**（舊向量改名保留在 `content_vector_te3s`），門檻依實測校準改成 0.84（票 B-52）；**2026-11-07 上線（main 2ee9977），正式站改寫句命中 `vector` 層、`/api/health` 的 embedding `ok:true`**；同一次也上線 Ray 的判讀模型斷路器（`app/services/model_breaker.py`：主模型 2 分鐘內滿載 3 次就先用 `gpt-6-luna`，每 5 分鐘試探，`/api/health` 的 `ai_model_breaker`）。關鍵字比對仍是算不出向量時的備援。煮蛋的網站畫面 `site_egg` 是貼知識庫原文錄的（`video/hf-scenario/raw/site_egg_text.txt` 不進 git）；查核中心的豬肉報告已進知識庫，負責人同日決定不錄 Threads 錄螢幕 T1，影片的 Threads 段維持標明的示意畫面，OP-10 維持未執行（票 O-39）。
- **期末成果展 2026-12-03**：資料在 `presentations/2026-12_期末成果展/`（系統介紹稿、評審可能提問與回答稿、必背數字、前一晚檢查清單；成果展簡報 16 張 `02_成果展簡報.pdf`／`.pptx`，PPTX 是整張圖片＋備忘稿，不能改字）。
  注意：11-16、11-23 的每週評測分別有 19／23、26／30 題「AI 服務不可用」，11-30 的報告沒有進 repo，展前要先看 `/api/health`。
- **日常實作照 `docs/rebuild/03_tickets.md` 的票做**。上游文件：`00_consensus.md`（共識）→ `01_spec.md`（規格 v1.4）；
  測試項目、實測結果與未結缺陷在 `docs/test/TP-FNV-2026-01.md`（**v2.1 完整版**，2026-11-03 回填，6.10 整體判定未達成、DEF-13 語意比對停用：學校因資安考量關閉 API 與外部模型，閘道沒有 embedding（2026-11-03 上線備援，embedding 程式保留：算不出向量時走關鍵字比對，票 B-48，有誤命中 DEF-14／票 B-51；查核同步照常寫入、向量待補，票 B-49）；6.7 為 2026-09-30 換模型後重測，6.8、6.9 為 2026-10 判定校準後重測，
  **3.6 與 6.10 為第二次簡報輪次**，附錄 A 為需求追溯矩陣；PDF 以 `node presentations/tools/build_testplan_pdf.mjs --full` 產生）。

---

## 1. 這個專案是什麼

**全民查證公社 — AI 假訊息與詐騙查證系統**（學生專題 / 論文；GitHub repo 是公開的）。
使用者到網站貼上**文字或網址**，系統判定 **詐騙(SCAM) / 假訊息(MISINFO) / 安全(SAFE)**（查不了 = `UNVERIFIABLE`：網址讀不到，或 2026-10-15 起 AI 判讀後無法確認），
以紅黃綠燈呈現並附上**已做出判定的查核來源**；每筆結果有可分享的獨立網址 `/r/{id}`。
信心等級依「和查核機構已證實內容的相似度（夾角）」決定，結果頁列出「知識庫中的相似查證」（FR-22，見第 3 節）。
另有熱門頁（「查核機構最新」＝MyGoPen／TFC RSS＋Cofacts；「本站熱門查證」＝最近 7 天大家查最多的已證實內容）、知識庫搜尋、
三層快取＋向量檢索、Threads 查核機器人（2026-10-01 起在雲端執行；Meta 開發模式，只回覆測試人員）。

- **使用方式**：直接開線上網站。`start.bat` / `start.sh` 只供**本機開發**（後端 8000 + React dev server 5173，用本機資料）。
- **輸入**：網頁 UI 只開放文字與網址。圖片端點 `/api/analyze/image` 後端已有（檔頭檢查、10 MB 上限），上傳 UI 尚未開放。
  影片與 Facebook／Instagram 連結不支援（回 `UNVERIFIABLE`，請使用者改貼文字）。
- **前端**：React 是唯一介面（`code/frontend`：React 19 + Vite 8.3.0 + Tailwind 4 + react-router，不加 UI 套件）。
  舊單檔查核儀封存在 `legacy/`，不再維護；啟動腳本不會開啟它。
- **後端**：FastAPI + Uvicorn（`code/backend`；2026-07 已從 `factcheck_system` 子目錄攤平）。
- **資料**：本機預設 `STORAGE_BACKEND=local` = SQLite（熱門、每日 AI 次數）+ Parquet（知識庫／任務／回饋）；
  雲端 `STORAGE_BACKEND=supabase` = Supabase Postgres + pgvector。

---

## 2. AI 引擎（CGU AIR 為唯一 provider，不直連官方）

**現行只有學校 CGU AIR 閘道**（OpenAI 相容 Responses API）：`AI_PROVIDER=cgu`，provider 鏈實際是 `['cgu']`，**沒有備援**。

| 用途 | base_url | 模型 | 設定鍵 |
|------|----------|------|--------|
| 分析（文字／網址／圖片） | `https://air.cgu.edu.tw/cgullmapi/v1` | `gpt-5.6-luna`（備援 `gpt-6-luna`） | `CGU_API_KEY` / `CGU_BASE_URL` / `CGU_MODEL` / `CGU_FALLBACK_MODEL` / `CGU_REASONING_EFFORT`（預設 `medium`） |
| 向量 embedding | `https://air.cgu.edu.tw/mercuryapi/v1`（Mercury，2026-11-06 起；舊閘道 2026-11-03 關了 `/embeddings`） | `bge-m3`（1024 維；學校本地模型，免費、不計額度；之前是 `text-embedding-3-small` 1536 維） | `EMBED_RELAY_URL` / `EMBED_MODEL` / `VECTOR_DIMENSION` / `EMBED_API_KEY`（空時退用 `CGU_API_KEY`；同一把就能用 Mercury） |

- **閘道會無預警下架模型**：2026-09-30 發現 `gpt-5.4-mini` 已下架（HTTP 404 `model_not_found`），網站新內容的判讀全部變成
  fallback 卻沒有人發現。現在 `_cgu_analyze` 遇到 404 會自動改用 `CGU_FALLBACK_MODEL`；`factcheck-sync` 每次執行都讀模型清單
  （`ai_service.gateway_models()` = `GET {CGU_BASE_URL}/models`，不花額度），設定的模型不在清單上時 workflow 變紅並寄信。
  換模型要重跑評測（第 6 節），選型比較見 `docs/test/results/model_switch_2026-09-30.md`；模型名稱寫在 `render.yaml`。
- **閘道模型清單（2026-10-28 負責人截圖的閘道頁面）**：OpenAI 相容的對話模型有 `gpt-5.6-luna`／`-sol`／`-terra`、`gpt-6-luna`／`-sol`、
  `gpt-6.1-sol`，embedding 有 `text-embedding-3-small`／`-large`；本地 Ollama 有 `bge-m3:latest`、`gpt-oss:20b`；學校算力池（Spark）有
  `gemma-4-26b-a4b-it`、`gpt-oss-120b`、`nemotron-3-super-120b-a12b`、`nemotron-3.5-bolt-74b-a9b`（後兩類不花 OpenAI 額度）。
  閘道標示「測試階段」鎖定較貴的模型，並建議改用 `gpt-6-luna`＋reasoning effort `high`（費率是 `gpt-5.6-luna` 的一半）。
  2026-09-30 只比過 `gpt-6-luna`＋`medium`（本週新查核漏判 10 則，`gpt-5.6-luna` 5 則），`high` 還沒測，**換之前要重跑評測**。
- **額度**：OpenAI 成本額度**每週 USD 10**（負責人確認），用不完不累積；**週四重置**（2026-10-08 那次落在台灣時間週四 03:00～週五 03:00 之間，由每次同步的 embedding 用量反推）。閘道 `/me/usage` 的 `quota_usd` 在 2026-10-15 也是 10；10-04～10-14 那兩週曾顯示 20（原因不明，不是先前推測的「扣款是牌價 2 倍」）。程式裡的護欄一律讀閘道帳上的剩餘額度。另有本地模型的 token 額度（目前沒用到）。用量查 `GET {CGU_BASE_URL}/me/usage`
  （寫法見 `scripts/batch_verify_pending.py` 的 `cgu_cost_usd()`）。閘道教學頁：`https://air.cgu.edu.tw/workspace4/LLMAPI/api_call.html`。
- **myai168（OpenAI／Claude 中繼）已停用**：`.env.example` 把它註解在「已停用」區，雲端只設 CGU 金鑰。舊碼留著供日後切回
  （`ai_service.py` 的 `_openai_analyze`／`_claude_analyze`；`config.py` 的 `MYAI_API_KEY`、`OPENAI_*`、`CLAUDE_*`，且 `AI_PROVIDER`
  的程式預設值仍是 `openai`）。`AIService` 只把金鑰與 base_url 都有設的 provider 放進鏈，所以沒有 `MYAI_API_KEY` 時鏈裡只會有 `cgu`。
  切回前要知道的舊教訓：402 `insufficient_credits` = 點數用完；400 `no_pricing_info` = 模型在中繼下架；anthropic 中繼不支援
  hosted web_search（`_claude_analyze` 一律不帶）。沒有 Gemini。
- 2026-09 已移除、不要再引用：Serper、Google News 抓取、Playwright、yt-dlp、影片語音轉文字。
- **金鑰命名刻意避開標準名**（`CGU_API_KEY`、`MYAI_API_KEY`、`OPENAI_RELAY_URL`、`SUPABASE_DB_URL`…）：**不要**用 `OPENAI_API_KEY`／
  `ANTHROPIC_BASE_URL`／`DATABASE_URL`，系統或主機平台既有的同名環境變數會蓋掉 `.env`（pydantic 環境變數優先序高於 .env）。
- `DEMO_MODE=true` 會讓分析端點直接回固定的假結果（不呼叫 AI）；本機與雲端都應該是 `false`。

### 💰 額度與成本（最常踩雷）
- 量級：`gpt-5.6-luna` 每次未命中快取的查證約 **USD 0.0014**、150 筆評測約 USD 0.2（2026-09-30 實測；
  舊 `gpt-5.4-mini` 約 USD 0.0064）。後端 log 的 `usd` 欄以 CGU 閘道實際計價估算（`MODEL_PRICING_PER_1M`；
  luna 兩個模型的單價由 /me/usage 實扣反推），對帳仍以 `/me/usage` 為準。
- **每週額度的用法**：`weekly-eval` 每週日 21:17 用剩下的額度做準確率測驗（`app/services/weekly_eval.py`，第 6 節）：
  可用額 = min(`WEEKLY_EVAL_MAX_USD`=6, 剩餘 − `WEEKLY_EVAL_RESERVE_USD`=3)，保留額留給網站使用者；每 100 題重讀一次用量。
- `web_search` 工具讓每次呼叫**貴 3–7 倍**，由 `USE_WEB_SEARCH` 控制（`config.py` 與 `.env.example` 預設 true；**雲端設 false**；
  `evaluate.py` 固定不帶、`batch_verify_pending.py` 預設關）。CGU 閘道是否支援 `web_search` 尚未驗證（spec §12 R1）；
  帶了失敗時 `_run_analysis_chain` 會關掉 web_search 再試一次。
- ⚠️ **`minimal` 推理與 web_search 不相容**（gpt-5 系列帶了會 HTTP 400）：`_responses_analyze` 在 effort 為 `minimal` 時自動不帶。
  CGU 讀的是 `CGU_REASONING_EFFORT`；`OPENAI_REASONING_EFFORT` 只影響已停用的 myai168 OpenAI provider。
  第 6 節的評測數字是在 `medium` 量到的，改推理強度要重跑評測。
- 一次分析（含重試）共用 `AI_TIMEOUT_SECONDS=60` 的 wall-clock 預算（`ai_service._run_analysis`）。
  判讀呼叫的連線另外最多等 `AI_CONNECT_TIMEOUT_SECONDS`（5），連線卡住換新連線重試 `AI_CONNECT_RETRIES`（1）次，
  再不行才算這個模型失敗、換備援模型（票 B-54）；讀取逾時不重試。
- **每日 AI 次數上限** `DAILY_AI_CALL_CAP=300`（`app/services/ai_budget.py`；台灣時間 00:00 歸零）：達上限後沒查過的內容回
  429 `daily_cap_reached`，快取命中照常。評測與批次腳本不經過這個計數。
- 排程預設關閉（`ENABLE_SCHEDULER=false`，雲端也關），避免背景持續燒額度。`scripts/batch_verify_pending.py` 的 `--budget-cap`
  （本週累計花費護欄）預設 5 美元；週日的每週評測最多用 6 美元，跑批次前先查本週剩餘額度。

### 🚨 AI 壞掉時的排查（單一 provider，沒有備援）
**症狀**：結果頁出現灰色「AI 服務暫時無法使用」卡片；API 回 `ai_unavailable: true`（`risk_type=SAFE`、`confidence_score=0`、
`summary` 以「AI 分析暫時無法使用」開頭）。這種結果不寫知識庫、不提供分享、Threads 機器人不回覆也不標記。

1. `curl.exe -s https://fakenewsverify.vercel.app/api/health`（本機：`http://localhost:8000/api/health`）：
   - `"ai_available": false` → 後端沒讀到 `CGU_API_KEY`（雲端：Render 後台 Environment 頁；本機：`code/backend/.env`）。
     `true` 只代表金鑰有設，**不代表金鑰有效或額度還夠**。
   - `"ai_last_call": {"ok": false, "error": "HTTP 401"}` → 最近一次判讀真的失敗（金鑰被刪或被重置；2026-11-03 深夜就是這樣，`ai_available` 還是 true）。
     重啟後還沒判讀過時 `ok` 是 `null`。這個欄位要等 2026-11-04 這批程式上線才有（票 B-53）。
   - `"embedding": {"ok": false, "error": "HTTP 401"}`（或 403）→ 金鑰被學校重置，或 Render 還留著舊的 `EMBED_API_KEY`（判讀照常，但語意快取、相似查證、
     信心「中」全部停用）。這是**最近一次實際呼叫**的結果，重啟後還沒人查過時 `ok` 是 `null`。2026-10-28 負責人在 CGU 換了金鑰、
     Render 沒跟著改，停用約 11 小時沒人發現；之後 `factcheck-sync` 每次都實際算一次，失敗就變紅寄信（票 B-46）。
   - `"daily_ai_calls": {"used": N, "cap": 300}`：`used` 到頂是每日上限用完（429 `daily_cap_reached`，不是 AI 壞掉），隔日自動恢復。
   - 逾時或 502／504 → Render 免費主機正在喚醒（約 1 分鐘）或部署中。
2. 後端 log 找 `[AI] cgu HTTP <碼>`（雲端：Render 服務頁的 Logs；本機：後端視窗）。401 = 金鑰錯或被重置；
   404 `model_not_found` = 閘道下架了模型（主模型與備援都不在才會變成 fallback；查 `gateway_models()`，改 `render.yaml` 的
   `CGU_MODEL`／`CGU_FALLBACK_MODEL`）；其餘對照
   `ai_service._classify_upstream_error`（402 → 額度、429／503 → 限流）。額度另查 `/me/usage`。
3. 本機低成本驗證（一次 AI 呼叫＋一次 embedding，印出 `risk_type` 或 HTTP 錯誤碼）：
   `cd code\backend` 後執行 `.\venv\Scripts\python scripts\test_ai_provider.py --provider cgu`。
   要分辨 401／403 的原因（金鑰重置、`EMBED_API_KEY` 和 `CGU_API_KEY` 不同、閘道拒絕）：`.\venv\Scripts\python scripts\cgu_diagnose.py`
   （印出每個端點的狀態碼與閘道的錯誤訊息、兩把金鑰相不相同，不印金鑰；2026-11-02 正式站 embedding 連續回 403 時寫的）。
   懷疑閘道擋校外主機時，手動觸發 GitHub Actions 的 `cgu-reachability`（不帶金鑰；回 401／403 = 連得到）。

**恢復**：金鑰或額度問題要找學校；拿到新值後**本機 `.env` 與 Render 後台兩邊都要更新**（Render：Environment → Save and deploy；
本機：重啟後端）。更多雲端症狀見 `docs/rebuild/runbook_cloud_deploy.md` 附錄 2。熱門、知識庫、快取命中都不呼叫 AI，不受影響。
**學校會強制重置金鑰**：2026-10-29 約 04:00 因資安理由重置所有人的金鑰，之後每個請求都回 401，訊息寫「已強制重置所有人的
API 金鑰，請至 https://air.cgu.edu.tw/workspace4/LLMAPI/index.php 複製新的金鑰」（和週四的額度重置是兩回事）。2026-11-01 又重置一次，
這次 embedding 回 **403**、判讀時好時壞（factcheck-sync 連續失敗、每週評測 20 題有 11 題 AI 不可用）。
2026-11-03 深夜舊金鑰被刪除，每個請求回 401「這把金鑰已經刪除」，正式站新訊息都是「AI 分析暫時無法使用」；領新金鑰的頁面改成 `https://air.cgu.edu.tw/mercuryapi/me`。
閘道限制（負責人 2026-11-04 截圖）：付費模型每週 USD 10、每分鐘 30 次、同時 2 個；本地模型（`gemma-4-26b-a4b-it`、`gpt-oss-120b`、`nemotron-3-super-120b-a12b`）免費、不計額度、不受次數限制。
**2026-11-05 學校說向量回來了，但是換成新的服務 Mercury**（`https://air.cgu.edu.tw/mercuryapi/v1`）；同日正式站的 embedding 從 404 變成 401（Render 上舊的 `EMBED_API_KEY`）。
2026-11-06 `scripts/mercury_check.py` 實測：**現在的 `CGU_API_KEY` 就能用 Mercury**（不用另一把），向量模型只有 `bge-m3`（1024 維、已正規化，一句 0.2 秒、一批 8 筆 3 秒），沒有 `text-embedding-3-small`（404）。
所以整庫重算（票 B-52）：`scripts/migrate_vector_dim.py --dim 1024 --apply`（舊欄位改名 `content_vector_te3s` 保留、新增 1024 維欄位，可 `--rollback`）→ `scripts/reembed_vectors.py --target cloud --apply`（18,922 列，資料庫 225 → 321 MB）。上線時 Render 的 `EMBED_API_KEY` 那一列要刪掉（不然會拿舊金鑰打 Mercury，回 401）。
**學校主機對校外連線偶爾卡住**（2026-11-06 實測：GitHub 機房同一分鐘內有的 0.5 秒回、有的 40 秒連不上；正式站 ReadTimeout；台灣本機 0.4 秒）：
`generate_embedding` 連線最多等 `EMBED_CONNECT_TIMEOUT_SECONDS`（3）、回應最多 `EMBED_TIMEOUT_SECONDS`（6），卡住就換新連線重試
`EMBED_NETWORK_RETRIES`（1）次，都失敗才冷卻 5 分鐘。`/health` 的 embedding 是 `ReadTimeout`／`ConnectTimeout` 就是這個情況。
**2026-11-02 起只剩一把金鑰**：`EMBED_API_KEY` 不設（空的時候 embedding 用 `CGU_API_KEY`），`render.yaml` 也拿掉了這一項。
換新金鑰只要一行：本機 `code\backend` 執行 `.\venv\Scripts\python scripts\rotate_cgu_key.py`，貼上新金鑰（不顯示）→ 先試新金鑰能不能用（模型清單與判讀；embedding 不通只提醒，學校關著也換得上去），
再換本機 `.env` 的 `CGU_API_KEY`、清空 `EMBED_API_KEY`；`.env` 有 `RENDER_API_KEY`（Render → Account Settings → API Keys，只放本機）時
順便用 Render API 換掉正式站的 `CGU_API_KEY`、刪掉 `EMBED_API_KEY` 並重新部署，沒有就印出 Render 手動步驟。GitHub secrets 沒有 CGU 金鑰。
負責人 2026-11-04 換金鑰時決定先留著 Render 的 `EMBED_API_KEY` 這一列；學校恢復 embedding 後如果 `/api/health` 的 embedding 還是 401，就是這把舊金鑰，刪掉那一列就好（embedding 會改用 `CGU_API_KEY`，功能不會消失）。

> **fallback 契約（改字樣前先看）**：AI 失敗時端點仍回 **HTTP 200**。唯一產生處是 `ai_service._default_fallback_result()`
> （`ai_unavailable: true`＋`summary` 前綴「AI 分析暫時無法使用」）；後端唯一判斷點是 `app/utils/verdict.py` 的 `is_fallback()`；
> 前端畫面只讀 `ai_unavailable` 布林，前綴字串只定義在 `src/lib/api.js` 的 `FALLBACK_PREFIX`（舊資料相容用）。
> 封存的 `legacy/` 查核儀也靠這個前綴。

---

## 3. 三層快取（省最貴的 AI 呼叫）

```
文字輸入 → L1: 內容 Hash → L2: 向量（以「使用者原文」比對）→ L3: AI（分析對象就是使用者原文；不爬、不送搜尋引擎）
網址輸入 → L0: URL 快取 → L1: Hash → 爬蟲（爬不到 → UNVERIFIABLE，不呼叫 AI）→ L2: 向量（以爬到的內文比對）→ L3: AI
圖片輸入 → 沒有快取層，直接 L3（不寫知識庫）
L3 之後  → 剔除與被查網址同網域的來源 → 過濾死連結 → 來源分級 → 回填知識庫（AI 失敗的 fallback 不寫）
L0／L1 命中「未證實」列 → 查核結果回補：以該列向量到向量層找已證實列（和 Layer 2 同規則；2026-11-08 起不再只限 rule／gold／admin，票 B-55），對得上就改回那一筆（spec FR-20）
```
- 實作：`app/workers/pandas_task_processor.py`（主流程）。快取存取經 `store_factory.get_knowledge_store()`：本機
  `pandas_store.PandasStore`（Parquet、numpy 矩陣化 cosine），雲端 `pg_store.PgKnowledgeStore.find_similar_by_vector`（pgvector）。
- **文字輸入永不爬取、永不送搜尋引擎（FR-01）**：AI 分析的與向量層比對的都是使用者原文
  （2026-07 教訓：拿爬完的網頁全文比對，長文對短句過不了門檻，向量層形同虛設——勿改回）。
  向量層與證據信心的近鄰查詢在算向量前先去掉「網傳」「聽說」「請問」這類開頭詞與「是真的嗎？」這類結尾
  （`app/utils/claim_text.matching_text`，票 B-45；2026-10-28 實測「網傳吃香蕉配優格會中毒」0.597 → 0.663）；
  AI 判讀、hash 層與存進知識庫的 raw_content 仍是原文。
- **向量層只比對 `verified=true` 的列（FR-17）**；URL／Hash 層不過濾。知識庫頁 `/api/knowledge` 也只回 verified 列。
  寫入門檻見第 9 節。維度不是 `VECTOR_DIMENSION` 的向量不參與比對（本機只比同維度；雲端存成 NULL；資料庫欄位維度和設定不同時，
  `pg_store` 直接略過向量查詢與寫入，不報錯、照樣存列，啟動 log 會警告）。
- Layer 2 門檻 `SIMILARITY_THRESHOLD`：**實測校準**，換 embedding 模型一定要重量（`scripts/embedding_calibration.py`）。
  - `text-embedding-3-small`（2026-07）：0.75。改寫版同一謠言 0.79~0.82、不同支謠言 ≤0.68、不同主題 ≤0.52；舊值 0.88 會把改寫版全擋掉。
  - `bge-m3`（2026-11-06，`docs/test/results/bge_m3_calibration_2026-11-06.md`，負責人同意）：**0.84**。規則是「噪音帶上緣（安全題最近鄰最高、
    不同謠言對 99 百分位）與改寫帶中位數的中點」；同一規則用舊模型算出 0.76，對得上 0.75。0.84 時 PF-2 40 句命中 28 句（舊模型 0.75 是 27 句）、
    安全題誤命中 0／50。bge-m3 的相似度整體比舊模型高約 0.08，舊數字不能沿用。
  改門檻改 config（兩個 store 都讀 `settings`；上線值寫在 `render.yaml`）；不要為了讓 PF-2 過關而調低（第 8 節）。
- 回應帶 `cached` / `cache_layer`（url/hash/vector）：結果頁顯示「快取命中・相同網址／相同內容／語意相似」chip。
  快取命中不呼叫 AI、不耗每日 AI 次數。
- 實測：L1 命中 p50 213 ms、L2 向量命中 p50 3.06 s（2026-09-16 本機，測試計畫書 6.4）；
  線上新內容 AI 判讀 9–27 秒、語意快取命中約 3 秒（2026-09-19）。
- embedding 沒有可用金鑰或呼叫失敗時 Layer 2 自動停用，URL/Hash 仍正常（`/health` 的 `embedding` 看得出來）。
  那段時間存下的 AI 結果沒有向量證據（最近相似度與話術差距都是空的）；之後 URL／hash 命中這種列時重新比對知識庫，
  回傳現在的信心與相似查證（`_refresh_evidence`，不改存下的資料、不呼叫判讀模型；票 B-46）。
- **查核結果回補（FR-20，2026-09-22）**：URL／Hash 層不過濾 verified，一字不差的重複查詢原本會一直拿到當初「尚無查核機構證實」。
  命中未證實列時，處理器以該列向量（Postgres 版沒載入向量時以原文算一次 embedding）呼叫
  `find_similar_by_vector(..., label_sources=DETERMINISTIC_LABEL_SOURCES)`，**只讓 rule／gold／admin 列取代舊結果**
  （一般 AI 判定＋來源的列可能只是長得像的另一則訊息）。查核機構的新結論主要由下面的查核結論同步寫入；熱門牆抓取也會以 `rule` 寫入：
  `POST /api/trending/refresh?analyze=false&per_feed=25&cofacts=false` 只抓 MyGoPen／TFC 的 RSS 與寫入結論、不呼叫判讀模型
  （Cofacts 的 RUMOR 文章常是對話片段，寫進知識庫前要另外審閱）。抓取時擋下徵才、闢謠 TOP10、小考題等非查核文章；
  `_cleanup_legacy_strings` 不再把 Cofacts 已查核的謠言退回未查證（它的判定來自回覆、標題沒有【錯誤】標籤）。
  盤點用 `scripts/recheck_unverified.py [--cloud]`（唯讀）：2026-09-22 正式資料 86 筆可比對、0 筆達 0.75。
- **查核機構資料批次入庫（2026-09-23，`scripts/ingest_factchecks.py`）**：MyGoPen 全站（Blogger feed）、台灣事實查核中心
  全部查核報告（WordPress REST 的「查核結果」分類＋「謠言原文」）、Cofacts 文字訊息（RUMOR 回覆獲正面評價、至少 3 人回報、
  沒有 NOT_RUMOR 回覆）→ 可入庫 18,469 筆（MISINFO／SCAM，`label_source=rule`、`origin=factcheck_batch`），
  另 1,813 筆「查核結果為真」只供分析、**永不寫入**（仿冒官方通知的詐騙若命中 SAFE 列會拿到綠燈）。
  收錄規則在 `app/services/factcheck_corpus.py`（腳本與伺服器上的同步共用）。
  主張只收看得出被查核說法者（`news_fetcher._claim_for_index`：標籤問句標題取結論以外的所有問句段落，或「網傳「…」」引號內）；台灣事實查核中心
  新版標題寫的是結論，直接當謠言會把正確說法標成假訊息（2026-09-24 排除 120 筆）。
  步驟 fetch → embed（2026-09-23 實測 609 萬 tokens、CGU 扣 USD 0.24）→ apply（預設 dry-run；`--target cloud --apply`
  要負責人核准）→ 需要時 `rollback`。正式資料庫改由下一段的同步寫入（第一次同步自動完整回填），不必手動 apply。
- **查核結論同步（FR-23，2026-09-30，`app/services/factcheck_sync.py`）**：後端背景工作，以同一套收錄規則抓三個來源、
  只寫 MISINFO／SCAM（`label_source=rule`、`origin=factcheck_batch`），只耗 embedding。`recent`＝各來源最新一批（MyGoPen 150 篇、
  TFC 100 篇報告＋300 則謠言原文、Cofacts 最近有新回覆的 300 則）；`full`＝全部掃過。知識庫還沒有 `factcheck_batch` 列時
  `recent` 自動改跑 `full`（約 1.85 萬筆、30～40 分鐘、embedding 約 USD 0.25）。已有同文字的已證實列或 `factcheck_batch` 列就略過
  （`existing_hashes`），可重跑、中斷後續做；一個來源失敗不擋其他來源；同時只跑一輪。管理端點 `POST /api/admin/factcheck-sync?mode=`
  （202／409）與 `GET` 同網址看進度。GitHub Actions `factcheck-sync`：台灣 08:07、20:07 recent，週日 03:37 full，做完再更新熱門牆；
  失敗、來源抓不到或模型下架時變紅並寄信。本機實抓 recent 候選 493 筆、18 秒。
- **證據信心研究（`scripts/evidence_confidence_study.py`，報告 `docs/test/results/evidence_confidence_2026-09-24.md`）**：
  評測 50 題安全訊息對 18,469 筆可入庫列的最近相似度最高 0.70（沒有一題會被語意快取誤判）；最近鄰相似度越高、
  題目真的有風險的比例越高（≥0.75：3／3、0.70～0.75：93%、0.65～0.70：85%、<0.55：36%）。話術原型（KMeans 40 群，
  中心向量存 `data/claim_prototypes.npz`）單獨判斷會把 25／50 題安全訊息當成可疑，只能當輔助（差距 ≥0.10 時 27／29 題有風險）。
- **證據信心（FR-22，2026-09-23，`app/services/evidence.py`）**：`confidence_level` 不再由 AI 自評分數換算，改依規則表
  （確定性標記→高；有風險＋最近已證實不實內容 ≥0.65 或話術差距 ≥0.10 或有 Tier 1／2 來源→中；安全但近鄰是不實內容→低並提醒；
  AI 判無法查證→低（`ai_unverifiable`，近鄰是不實內容時同樣提醒）；其餘→低）。近鄰查詢 `nearest_verified` 與 AI 判讀同時跑，結果存進 `ai_analysis.evidence` 供快取命中沿用；回應多
  `confidence_basis`、`evidence`，`similar_news` 列出最多 3 筆 ≥0.60 的已證實近鄰（連到查核機構原文）。燈號規則不變
  （綠燈仍讀 `confidence_score`）。說明文件 `docs/rebuild/信心程度的產生方式.md`；舊結果沒有 `confidence_basis`，前端沿用舊說明。
  0.65／0.10／0.60（相似查證下限）與話術原型檔都是設定（`EVIDENCE_MID_SIMILARITY`、`EVIDENCE_PATTERN_MARGIN`、`SIMILAR_NEWS_MIN`、
  `CLAIM_PROTOTYPES_FILE`）。**bge-m3 用 0.74／0.055／0.69 與 `data/claim_prototypes_bge-m3.npz`**（分位數換算，
  `docs/test/results/bge_m3_calibration_2026-11-06.md`；原型由 `evidence_confidence_study.py` 以 bge-m3 重產，
  報告 `evidence_confidence_bge-m3_2026-11-06.md`），上線後用每週評測驗證。

---

## 4. 主要檔案地圖

```
code/backend/
├── app/
│   ├── main.py                 FastAPI 入口；lifespan（資料層初始化、護欄、排程 opt-in）；/health = /api/health
│   ├── config.py               所有設定（pydantic Settings；.env 以 UTF-8 讀、extra=ignore）
│   ├── database_sql.py         SQL engine：本機 SQLite／雲端 Supabase Postgres（錯誤訊息遮蔽連線字串）
│   ├── api/analyze.py          /api/analyze/{text,url,sync,image}、task/{id}、task/{id}/status（限速→SSRF→每日上限→建任務）
│   ├── api/result.py           /api/result/{id} 結果頁資料（讀任務 store；含分享文案）
│   ├── api/knowledge.py        /api/knowledge、/stats、/hot（熱門查證；三者都只回 verified 列）
│   ├── api/trending.py         /api/trending（查核機構優先、Cofacts ≤3 筆排最後）；POST /refresh 需管理 token
│   │                            （?analyze=false 只抓查核文章寫入知識庫、不呼叫判讀模型；?per_feed=1..25；
│   │                            ?cofacts=false 只抓 MyGoPen／TFC）
│   ├── api/threads.py          /api/threads/{status,replies} 公開唯讀；POST /poll 需管理 token
│   ├── api/admin.py            /api/admin/tasks/{id}/override 管理者覆寫（X-Admin-Token；label_source=admin）；
│   │                            /api/admin/factcheck-sync（FR-23）、/api/admin/weekly-eval＋report.md／results.csv（FR-24）
│   ├── api/feedback.py         /api/feedback/tasks/{id} 使用者回饋
│   ├── models/fact_check_record.py  熱門記錄（唯一的 SQLAlchemy model）
│   ├── services/
│   │   ├── ai_service.py       ★AI 呼叫、系統 prompt（含 FR-19 來源規則、2026-10 判定校準）、fallback 契約、embedding
│   │   ├── model_breaker.py    判讀模型斷路器（2026-11-07，Ray）：滿載類錯誤 2 分鐘 3 次就先用備援模型、每 5 分鐘試探（/health 的 ai_model_breaker）
│   │   ├── ai_budget.py        每日 AI 次數上限（FR-14；SQL 表 ai_usage_daily、原子扣額度）
│   │   ├── store_factory.py    ★取得 store 的唯一入口：依 settings.use_supabase 回傳本機檔案版或 Postgres 版
│   │   ├── pandas_store.py     本機知識庫 Parquet：三層快取查詢＋寫入門檻 compute_write_gate（雲端版共用）
│   │   ├── pg_store.py         ★雲端 store：PgKnowledgeStore／PgTaskStore／PgAuditStore（介面與行為對齊本機版）
│   │   ├── task_store.py       本機任務＝結果頁 Parquet（上限 5,000 筆，只修剪已結束的）
│   │   ├── audit_store.py      本機覆寫／回饋紀錄 Parquet
│   │   ├── crawler.py          網址爬取（safe_url + trafilatura）；影音與 FB／IG 回 unsupported_platform；非 HTML／純文字（PDF、圖片）回 unsupported_content
│   │   ├── news_fetcher.py     熱門牆流程＋第 9 節標記規則；search_service.py = MyGoPen／TFC RSS＋Cofacts
│   │   ├── hot_claims.py       熱門查證排行：查證紀錄 tasks.kb_id × 半衰期 3 小時的時間衰減、7 天視窗（FR-21）
│   │   ├── evidence.py         ★證據信心（FR-22）：信心規則表 assess、相似查證 similar_news、話術差距 pattern_margin
│   │   ├── factcheck_corpus.py ★查核機構資料的收錄規則（抓取、標記、主張、去重、寫入內容）；批次腳本與同步共用
│   │   ├── factcheck_sync.py   查核結論同步（FR-23）：recent／full、第一次自動回填、模型清單檢查
│   │   ├── weekly_eval.py      每週新查核自動評測（FR-24）：本週新查核＋歷史輪替、額度護欄、報告／CSV
│   │   ├── cache_service.py / vector_service.py   內容 SHA-256 hash／embedding 包裝
│   │   ├── threads_service.py  Threads Graph API 客戶端（live）、ThreadsClient 介面、token（資料庫＞檔案＞.env；剩 10 天自動續期）
│   │   ├── threads_pg.py       雲端機器人狀態：Supabase 的 threads_kv（狀態、token、輪詢鎖）、threads_replies（回覆紀錄）
│   │   └── threads_sim.py / threads_state.py / threads_reply.py   模擬模式／狀態與回覆紀錄（本機原子寫入；雲端 live 轉存 threads_pg）／回覆模板
│   ├── utils/
│   │   ├── verdict.py          ★紅黃綠單一權威 frame_of（8 列規則）＋ is_fallback（fallback 唯一判斷點）
│   │   ├── claim_text.py       語意比對用的文字：去掉「網傳／聽說／請問」開頭詞與「是真的嗎？」結尾（只影響算向量的文字）
│   │   ├── source_tier.py      ★來源分級 Tier 1/2/3（tier_of、grade_sources；offline 時不發請求）
│   │   ├── safe_url.py         SSRF 防護（check_url／safe_get；兩個解析器看法不一致的網址一律拒絕、連線固定到檢查過的 IP）；
│   │   │                        url_validator.py 經它過濾 AI 幻覺出的死連結
│   │   ├── admin_auth.py       require_admin（X-Admin-Token；ADMIN_TOKEN 空字串 = 403 停用）
│   │   ├── rate_limit.py / body_limit.py   每 IP 限速（429）／請求大小上限（413；一般 1 MB、圖片 10 MB）
│   │   └── labels.py / share.py / parquet_io.py   分類中文化／分享文案與結果頁網址／Parquet 原子寫入＋行程內鎖
│   └── workers/
│       ├── pandas_task_processor.py  ★三層快取＋AI 主流程（阻塞呼叫一律 to_thread，不卡 event loop）
│       ├── task_queue.py        enqueue = 直接呼叫處理器（沒有外部佇列）
│       └── threads_bot.py       機器人輪詢（流程與防呆寫在檔頭 docstring）
├── scripts/
│   ├── evaluate.py             ★評測（--seed-db、--report-only、--resume、--limit）
│   ├── test_ai_provider.py     低成本測 AI＋embedding
│   ├── batch_verify_pending.py 批次查證熱門 PENDING（以 CGU 用量當護欄）
│   ├── check_db.py / check_supabase.py   本機資料分佈（唯讀）／Supabase 連線檢查（不印連線字串）
│   ├── migrate_to_supabase.py  本機 Parquet／SQLite → Supabase（預設 dry-run；--apply、--insert-only）
│   ├── clean_sources_2026_09.py  FR-18 資料清洗（預設 dry-run、冪等、--apply 前自動備份；2026-09-16 已套用）
│   ├── recheck_unverified.py   FR-20 唯讀盤點：未證實列 vs 已證實列／最新查核文章／Cofacts 新回覆（輸出含原文，gitignored）
│   ├── ingest_factchecks.py    查核機構已證實資料批次入庫：fetch／embed／stats／apply／rollback（apply 預設 dry-run）
│   ├── fix_title_claims.py     2026-10 一次性：標籤標題的舊主張（只取第一個問號前）改成新規則；預設 dry-run、--apply 前自動備份、--restore
│   ├── evidence_confidence_study.py  證據信心研究（夾角 vs 判定、誤命中檢查、話術原型）→ docs/test/results/evidence_confidence_*.md
│   ├── confidence_validation.py  信心程度驗證＋嵌入模型比較：fetch／embed／analyze（在 GitHub Actions research workflow 跑；
│   │                            原文與向量在 data/research/，gitignored）→ docs/test/results/confidence_validation_*.md
│   ├── model_benchmark.py      純模型比較：freeze（2,000 題凍結題庫）／run（每個模型）／report → docs/test/results/model_benchmark*
│   ├── research_common.py      上面兩支共用：額度護欄 Budget（保留 USD 3、每 100 題讀 /me/usage、週日不跑）、時間切分最近鄰、分群
│   ├── research_run.py         一鍵執行（負責人電腦）：confidence／benchmark／update（每三天重抓查核資料＋補向量）／report（只重算報告、不花錢）；
│   │                            --commit 推回研究分支；--short-cofacts 30＝報告另附「排除 Cofacts 短訊息」參考表
│   ├── rotate_cgu_key.py       學校重置 CGU 金鑰時一行換好：試新金鑰 → 換本機 .env → （有 RENDER_API_KEY 時）換 Render 並重新部署
│   ├── create_vector_index.py  建知識庫的向量索引（票 B-50）：半精度 HNSW、只收已證實列（約多 50 MB）；預設只看，--apply 才建（CONCURRENTLY），--drop 拿掉；建好後重新部署一次
│   │                            （2026-11-06 換 bge-m3 後資料庫 321 MB，建了會超過 90% 護欄，腳本會拒絕；要先清掉舊向量欄位）
│   ├── mercury_check.py        學校新的向量服務 Mercury（`https://air.cgu.edu.tw/mercuryapi/v1`）能不能直接接上：從 .env 讀金鑰（兩把都試、不印）、
│   │                            模型清單、各 embedding 模型的維度、批次耗時
│   ├── migrate_vector_dim.py   換 embedding 模型時改 pgvector 欄位維度（票 B-52）：預設只看；--apply 舊欄位改名 content_vector_te3s 保留、
│   │                            新增空的新維度欄位；--rollback 退回。2026-11-06 已套用（1536 → 1024）
│   ├── reembed_vectors.py      重算知識庫向量（DEF-05 維度不對的列；換模型時整庫）：--target local／cloud／both，預設只看，
│   │                            --embed 只算進本機快取，--apply 寫入；批次、可續跑、每 20 批檢查資料庫大小
│   ├── embed_cache.py          上面與校準共用的本機向量快取 data/embed_cache/<模型>.parquet（只存雜湊與向量，gitignored）
│   ├── embedding_calibration.py  換模型時重新校準語意門檻與證據信心數字（改寫帶 vs 噪音帶、分位數換算；只讀、不寫資料庫）
│   │                            → docs/test/results/<模型>_calibration_<日期>.md
│   ├── cgu_diagnose.py         CGU 閘道診斷：/models、/me/usage、embedding（兩把金鑰各試）、短判讀的狀態碼與閘道訊息（不印金鑰）
│   ├── research_env_check.py   研究批次的環境檢查（只用標準函式庫）：secret 有沒有設、四個網域、CGU 剩餘額度與模型清單
│   ├── audit_cofacts_sources.py  盤點以 Cofacts 當 Tier 1 來源的已證實列（有無判定、方向是否一致；預設只讀）
│   ├── llm_second_opinion.py / fix_factcheck_labels.py   清洗審閱輔助（CGU 本地模型）／2026-07 一次性標籤修復
│   ├── ensure_admin_token.py   啟動腳本每次呼叫：.env 的 ADMIN_TOKEN 空就補亂數（不印出）
│   ├── threads_auth.py         Threads OAuth 取得／續期 token → data/threads_token.json
│   ├── threads_cloud_setup.py  機器人狀態、回覆紀錄、token 搬上 Supabase（預設 dry-run；重新授權後 --token-only --apply）
│   ├── supabase_keepalive.py   Supabase pg_cron 每 5 分鐘呼叫 Render /health（不加參數只看狀態；--apply 建立、--remove 刪除）
│   ├── test_threads_bot.py     機器人乾跑／--live／--reset-sim／--poll
│   └── threads_sim_mentions.example.json、threads_sim_seed.json   模擬模式的範例 mentions 與 gold 種子
├── tests/                      ★pytest **1,105 個**離線測試（零 AI 點數，CI 每次 push 跑）＋ test_pg_store.py **34 個** Postgres
│                                契約測試（要 RUN_PG_TESTS=1，平常略過）；conftest.py 預設關閉上線護欄。
│                                test_marking_rules 守第 9 節；test_verdict／test_ai_service_contract 守燈號與 fallback 契約
├── data/
│   ├── knowledge_base.parquet  ★已提交的種子（清洗後 218 筆、verified 128）。平常執行的變動不用 commit；**例外**：FR-18
│   │                            清洗後的版本提交過一次作新種子（commit db8c62d），以後重做清洗／重建種子才再提交
│   ├── eval_set.csv、eval_*.csv、eval_archive_*/   評測題庫、最新結果（gpt-5.6-luna＋判定校準 v4）、前幾版結果封存
│   │                            （gpt5mini_2026-06、gpt54mini_2026-09、gpt56luna_2026-09、calibration_v2_2026-10-12）
│   ├── claim_prototypes.npz     話術原型（40 群）與正常訊息原型（12 群）的中心向量（evidence_confidence_study.py 產生）
│   ├── SCHEMA.md               資料結構說明
│   └── （runtime，已 gitignore）factcheck.db、tasks.parquet、回饋／覆寫 Parquet、threads_*、uploads/、*.bak-*、clean_sources_*、
│                                factcheck_raw/（抓取快取）、factcheck_corpus.parquet（語料＋向量，約 20 MB）、evidence_study_*
├── .env                        ★真實金鑰，已 gitignore；AI 助理不讀、不印、不提交。範本是 .env.example
├── requirements.txt / requirements-prod.txt   本機＋CI／雲端（Render）；app/ 新增 import 時兩個檔都要加
├── _run_backend.bat、Dockerfile、docker-compose.yml   本機啟動檔／2026-07 留下的容器設定（雲端不用，Render 走 render.yaml）
└── venv/（本機建立，不進 git）
code/frontend/                  React 19 + Vite 8.3.0 + Tailwind 4
├── vercel.json                 ★全專案唯一一份：/api/* 同源代理到 Render；其餘走 SPA fallback（排除 *.html）
├── vite.config.js              dev proxy：/api → http://localhost:8000
├── public/                     privacy.html、data-deletion.html、deauthorize.html（Meta Threads use case 要求的靜態頁）、og.png、
│                                demo/demo_v0.4.0.mp4（網站上可直接播放的 demo 影片）
└── src/
    ├── main.jsx、routes.jsx    路由：/、/r/:id、/trending、/knowledge、/bot（目前是佔位頁）、/oauth/callback、*（404）
    ├── i18n.js                 ★所有使用者看得到的文案（元件內不寫中文字串）
    ├── index.css               ★設計 token：淺色預設＋深色（data-theme）；紅黃綠只用於判定；強調色只有 --c-accent
    ├── pages/                  Home、Result、Trending、Knowledge、Bot、OAuthCallback、NotFound
    │                            ＋ home/ result/ trending/ knowledge/（各頁的子元件、hook、model）
    ├── components/             通用元件（InputCard、VerdictBlock、SourceRow、Banner…）＋ shell/（AppShell、導覽、useBackendStatus）
    ├── lib/                    api.js（★所有後端呼叫的唯一入口、FALLBACK_PREFIX）、fixtures.js、verdict.js、history.js、
    │                            validateInput.js、httpUrl.js、theme.js、useDocumentTitle.js
    ├── dev/fixtures/           開發用假回應（VITE_FIXTURES=1 才生效，production build 會剔除；用法看該資料夾 README）
    └── **/*.test.js            單元測試（node --test，**413 個**）
legacy/                         已封存、不再維護：舊單檔查核儀 fake-news-detector.html、_run_detector.bat、README.md
render.yaml                     Render Blueprint（後端雲端部署設定；金鑰只在 Render 後台輸入，檔案裡只有鍵名）
.github/workflows/ci.yml        push／PR：test（後端 pytest）＋ frontend（build、單元測試）
.github/workflows/keepalive.yml 每 10 分鐘叫醒 Render 後端＋讀一次資料庫（網址取自 repository variable BACKEND_BASE_URL）
.github/workflows/cgu-reachability.yml   手動觸發：確認校外雲端主機連不連得到 CGU 閘道（不帶金鑰）
.github/workflows/factcheck-sync.yml     查核結論同步（每天兩次 recent、每週 full）＋更新熱門牆；需 secret ADMIN_TOKEN
.github/workflows/weekly-eval.yml        每週新查核自動評測，報告 commit 到 docs/test/results/weekly/；需 secret ADMIN_TOKEN
.github/workflows/research.yml           信心驗證與模型比較的批次（手動、選研究分支；task 選步驟；原文只在 actions/cache；
                                         結果 commit 回該分支）；花錢的步驟需 secret CGU_API_KEY（目前沒設，改在負責人電腦上跑）
.github/workflows/research-env-check.yml 研究批次的環境檢查（零成本；推到研究分支時自動跑）
start.bat / start.sh            本機開發用一鍵啟動：後端 8000 + React 5173（本機資料）；start-debug.bat 逐步診斷
docs/rebuild/                   ★2026-09 重做的文件：00_consensus、01_spec（v1.3）、02_mockup_brief＋mockup/（.dc.html 設計畫布）、
                                03_tickets（109 張票）、owner_decisions_day0、runbook_cloud_deploy、runbook_tunnel（退路）
docs/test/                      測試計畫書 TP-FNV-2026-01.md（v2.1）、短版測試報告書 TP-FNV-2026-01_v2.1_報告版.md（改了結果兩份一起改）、results/（原始紀錄；weekly/ = 每週自動評測）、screens/（截圖）、ui_checklist.csv、
                                pf2_paraphrases.csv、clean_sources_review.md（清洗審閱紀錄）、
                                上線後準確率驗證計畫.md（上線後怎麼量準確率與信心校準）
docs/demo/                      demo 影片的分鏡、素材紀錄、貼文腳本與字幕（.srt）；mp4 原檔不進 git
video/hf-demo/                  demo 影片 v0.4.0 的 HyperFrames 專案原始碼（有自己的 CLAUDE.md；只在本機 render）。
video/hf-scenario/              第二次簡報的情境劇《轉傳之前》（storyboard.json → build.mjs；劇本 `presentations/2026-11_第二次簡報/01_真人劇本.md`；raw/ 放負責人和同學拍的 4 個鏡頭、Threads 錄影 T1 與選做的旁白錄音，不進 git；`npm run render` 固定 `--sdr`，因為實拍是手機 HDR；見其 README）。
                                配樂與音效取自 Mixkit（`tools/mixkit.py` 從使用者層級的 video-shotcraft skill 轉檔；授權不准單獨散布原檔，所以不進 git）
                                video/ 其餘是未採用的 Remotion 試作，不進 git
presentations/                  簡報與報告資料；`2026-09_進度報告/` = 這次進度報告的全部檔案（投影片、報告內容說明、demo 影片網址、
                                測試計畫書 PDF、分工表），檔名用中文、前面有編號，組員一看就懂；先看該資料夾的 README。
                                影片檔在 code/frontend/public/demo/（網站上可直接播放；GitHub 網頁不能播 mp4，所以報告資料夾只放網址）。
                                負責人不要逐張講稿：只放「報告內容說明」，投影片的備忘稿已清空。
                                `2026-10_專題海報/` = 兩張 A1 專題介紹海報（交影印店的 PDF＋300 dpi PNG；HTML 原始檔在 src/，
                                以 `presentations/tools/build_posters.py` 輸出，會檢查有沒有區塊被切掉）
assets/                         PlantUML 圖 + confusion_matrix.png（最新評測的混淆矩陣）
└── 期末專題文件/                OOSE 期末繳交文件(詞彙表/使用案例圖/情節/活動圖/類別圖+README)
graphify-out/                   `code/` 的程式碼關係圖（graphify，本機 tree-sitter 解析、不花 token）：GRAPH_REPORT.md（模組分群、
                                最多連線的類別）、graph.json（可用 `graphify query`／`path`／`explain` 查）。只提交這兩個檔，
                                graph.html 與快取在本機。程式大改後重建：裝了 graphify 的電腦在 Claude Code 打 `/graphify code`
                                （範圍只選程式碼；docs、圖片的語意分析要派 AI 讀，很花 token）。2026-10-30 以 main 建立，之後不會自動更新
```

**設定鍵**都定義在 `app/config.py`（範本 `.env.example`；雲端的值寫在 `render.yaml`）。站台相關：`PUBLIC_BASE_URL`（分享連結、Threads
回覆、OAuth redirect 都用它；雲端 = `https://fakenewsverify.vercel.app`）、`ADMIN_TOKEN`（管理端點的 `X-Admin-Token`；空字串 =
管理功能停用）、`CORS_ORIGINS`；`BRAND_NAME`、`CONTACT_EMAIL` 目前程式沒有讀取（靜態頁的品牌名與信箱直接寫在 `public/*.html`）。
每週評測：`WEEKLY_EVAL_MAX_USD`（6）、`WEEKLY_EVAL_RESERVE_USD`（3）。
資料層與護欄見第 7、12 節；AI 見第 2 節；Threads（`THREADS_MODE`、`BOT_HANDLE`…）見第 11 節。

---

## 5. 常用指令

PowerShell 5.1 寫法；venv 一律用 `python -m ...`（理由見第 7 節）。

```powershell
# ── 線上網站 ──（PowerShell 5.1 的 curl 是 Invoke-WebRequest 的別名，要打 curl.exe）
curl.exe -s https://fakenewsverify.vercel.app/api/health
#   正常："storage_backend":"supabase"、"ai_available":true、"daily_ai_calls":{"used":N,"cap":300}；學校關閉 embedding 期間 "embedding" 是 ok:false（HTTP 404 或逾時）
#   逾時或 502／504：Render 免費主機正在喚醒，等 1 分鐘再試

# ── 本機開發一鍵啟動（專案根目錄）：後端 8000 + React 5173，用的是本機資料 ──
.\start.bat

# ── 後端：以下都先 cd code\backend ──
.\venv\Scripts\python -m pip install -r requirements.txt
.\venv\Scripts\python -m uvicorn app.main:app --reload --port 8000    # API 文件 http://localhost:8000/docs（正式站 EXPOSE_API_DOCS=false 不公開）
.\venv\Scripts\python -m pytest tests -q                              # 1,105 個，離線、零點數
.\venv\Scripts\python scripts\check_db.py                             # 本機知識庫／熱門的資料分佈（唯讀）
.\venv\Scripts\python scripts\test_ai_provider.py --provider cgu      # 低成本測 AI＋embedding（各一次呼叫）
.\venv\Scripts\python scripts\evaluate.py --report-only               # 只重算評測報告（不呼叫 AI、零點數）
.\venv\Scripts\python scripts\evaluate.py --timing --delay 0       # 150 筆＋逐筆延遲（PF-1／QA-2；約 13 分鐘、約 USD 1）
.\venv\Scripts\python scripts\reembed_vectors.py                     # 列出維度不對的向量；--apply [--target both] 才重算（DEF-05）
.\venv\Scripts\python scripts\reembed_vectors.py --target cloud      # 正式庫還缺幾列向量（只看；--apply 要負責人同意，票 B-52）
.\venv\Scripts\python scripts\evaluate.py --delay 0                   # 重跑 150 筆評測（約 USD 1）；加 --seed-db 會把判對的寫進知識庫
.\venv\Scripts\python scripts\clean_sources_2026_09.py                # 資料清洗 dry-run（預設）；--apply 要負責人核准
.\venv\Scripts\python scripts\recheck_unverified.py                   # 未證實資料能否由查核結果回補（唯讀；--cloud 讀正式資料）
.\venv\Scripts\python scripts\ingest_factchecks.py fetch               # 抓查核機構資料（快取在 data/factcheck_raw/；--refresh 重抓）
.\venv\Scripts\python scripts\ingest_factchecks.py embed               # 算向量（只補缺的；全量約 USD 0.24）
.\venv\Scripts\python scripts\ingest_factchecks.py apply --target cloud # dry-run；加 --apply 才寫正式資料庫（要負責人核准）
.\venv\Scripts\python scripts\evidence_confidence_study.py            # 證據信心研究報告（只為題目本身算 embedding）

# Threads 機器人（模式說明見第 11 節）
.\venv\Scripts\python scripts\test_threads_bot.py                # 乾跑：檢查設定＋產生範例回覆（免 token、零點數）
.\venv\Scripts\python scripts\test_threads_bot.py --reset-sim    # 模擬模式重播：清模擬回覆與游標、離線預熱快取
.\venv\Scripts\python scripts\test_threads_bot.py --poll         # 觸發一輪輪詢並印結果（live 模式會真的回覆、花額度）
.\venv\Scripts\python scripts\test_threads_bot.py --live         # 有 token 時驗證憑證＋讀 mentions 筆數
.\venv\Scripts\python scripts\threads_auth.py                    # Threads OAuth 取得 60 天 token；--refresh 續期
.\venv\Scripts\python scripts\threads_cloud_setup.py             # 本機與雲端的機器人狀態（dry-run）；重新授權後加 --token-only --apply
.\venv\Scripts\python scripts\supabase_keepalive.py              # Supabase 叫醒排程的狀態與最近幾次 HTTP 結果（唯讀）

# 管理端點要帶 X-Admin-Token（值 = .env 的 ADMIN_TOKEN；不要貼進聊天、issue 或 commit）
curl.exe -s -X POST http://localhost:8000/api/trending/refresh -H "X-Admin-Token: <ADMIN_TOKEN>"    # 會抓 RSS 並呼叫 AI
curl.exe -s -X POST "http://localhost:8000/api/admin/factcheck-sync?mode=recent" -H "X-Admin-Token: <ADMIN_TOKEN>"  # 查核結論同步（背景）
curl.exe -s http://localhost:8000/api/admin/factcheck-sync -H "X-Admin-Token: <ADMIN_TOKEN>"                        # 同步進度
curl.exe -s -X POST "http://localhost:8000/api/admin/weekly-eval?plan_only=true" -H "X-Admin-Token: <ADMIN_TOKEN>" # 評測只規劃（零成本）

# 雲端資料層：檢查連線／搬資料（預設 dry-run）／對真的 Supabase 跑契約測試（拋棄式 schema，不碰 public）
.\venv\Scripts\python scripts\check_supabase.py
.\venv\Scripts\python scripts\migrate_to_supabase.py            # 加 --apply 才真的寫；--insert-only 不覆寫雲端既有列
$env:RUN_PG_TESTS='1'; .\venv\Scripts\python -m pytest tests\test_pg_store.py -q; Remove-Item Env:RUN_PG_TESTS

# ── 前端：以下都先 cd code\frontend ──
npm ci                 # 依 package-lock.json 安裝
npm run dev            # http://localhost:5173，/api 由 vite 代理到 localhost:8000
npm run test:unit      # node --test，413 個
npm run lint
npm run build          # 輸出 dist\；CI 的 frontend job 跑 build＋test:unit
```

---

## 6. 評測現況（論文數據）

- 資料集 `data/eval_set.csv`：150 筆（SCAM/MISINFO/SAFE 各 50），含刻意設計的「像詐騙的合法官方訊息」當難題。
- **最新結果（2026-10-15，CGU `gpt-5.6-luna`＋判定校準 v4：AI 可以回「無法查證」，票 B-43）**：風險題 100 題全判對、
  **FN=0、FP=0**；安全題 50 題中 18 題判 SAFE、**32 題判「無法查證」**（黃燈，全是官方公告類）。三類 accuracy 78.7%
  （無法查證算錯）；換成「作答率」看：作答 118／150（78.7%），作答的全對。未命中延遲 p50 4.82 s、p90 6.30 s。
  結果檔在 `data/eval_*.csv`（`eval_binary.csv` 多一欄 `UNV_無法查證`）與 `assets/confusion_matrix.png`（只畫三類）。
  判定校準＝系統提示的「Calibration」段落：判 MISINFO 要有具體不實跡象；出處清楚的新聞與具名公告查不到時判 UNVERIFIABLE；
  轉傳片段、照片影片說明、政治言論有疑點仍判 MISINFO；詐騙開場白判 SCAM。開發組 306 題（每週評測的歷史抽樣）：
  風險題漏判 16 → 2、紅燈 90% → 85%（其餘變黃燈「無法查證」）、安全題誤報 94 → 69（`docs/test/results/prompt_calibration_2026-10-12.md` 第 6 節）。
- 2026-10-12 的判定校準 v2（查不到判 SAFE 0.5～0.7）：150 題兩次都 100%，但每週評測的歷史風險題漏判率 10.4% → 12.8%，
  所以改成 v4；結果封存在 `data/eval_archive_calibration_v2_2026-10-12/`。
- 校準前（2026-09-30）：accuracy 96.7%、macro-F1 0.967、FN=0、FP=5（全是官方公告被判成 MISINFO；同日另一次 98.7%、FP=2），
  未命中延遲 p50 5.87 s、p90 8.31 s，封存在 `data/eval_archive_gpt56luna_2026-09/`；選型比較見 `docs/test/results/model_switch_2026-09-30.md`。
- 2026-09-16 的 CGU `gpt-5.4-mini`（2026-09-30 已被閘道下架）：accuracy 100%、FN=0、FP=0，封存在 `data/eval_archive_gpt54mini_2026-09/`；
  換成新模型後 5 筆由對變錯、0 筆由錯變對（McNemar 精確檢定 p = 0.0625）。
- 更早（2026-06，myai168 `gpt-5-mini`）：accuracy 96.0%、macro-F1 0.960、FN=0、FP=5（把反詐宣導、政府補助公告誤判成 SCAM）；
  封存在 `data/eval_archive_gpt5mini_2026-06/`。
- **誠實的限制**：`gpt-5.4-mini` 曾 150 筆全對，代表這組題庫偏簡單、分不太出模型之間的差異；題庫從 2026-06 起就公開在 repo，
  也無法排除模型看過。所以這組數字**不能解讀成「系統不會出錯」**，對外要連同這個限制一起講；下一步是擴充題庫再比（第 8 節）。
  模型沒看過的題目看每週新查核自動評測（M5，`docs/test/results/weekly/`）。
  **上線後的準確率不用這組題庫量**：方法、真值來源、信心校準與判定準則寫在 `docs/test/上線後準確率驗證計畫.md`
  （新題庫不公開、只把雜湊進 git；線上抽樣雙人獨立覆核；查核結論回溯比對；使用者回饋只作抽樣導引）。
- 重跑評測會呼叫真實 AI；`--report-only` 只重算報告、零點數。

---

## 7. 慣例與注意事項

- **Windows 主控台是 cp950**：`print()` **不要放 emoji / ✓✗**（會 `UnicodeEncodeError` 崩潰）。中文可以（Big5）。要輸出給人看的結果，寫成 UTF-8 檔再讀。
- **給負責人的指令一律 PowerShell 5.1 相容**：不用 `&&`／`||`（用 `;` 或 `if ($?) { ... }`）、打 `curl.exe` 不打 `curl`、
  環境變數用 `$env:NAME='值'`、路徑用 `.\venv\Scripts\python`。
- **`requirements.txt` 與 `requirements-prod.txt` 都只能放 ASCII**：pip 讀 requirements 用系統編碼（cp950），
  放中文註解會讓 `pip install -r` 直接 UnicodeDecodeError（start.bat 就炸在這，2026-07 踩過）。
  `.env` 可以有中文，因為 config 已指定 `env_file_encoding="utf-8"`。
- **repo 是公開的，金鑰只存在兩個地方**：本機 `code/backend/.env`（已 gitignore）與 Render 後台的 Environment 頁
  （例外：`ADMIN_TOKEN` 另存為 GitHub repository secret，給 factcheck-sync／weekly-eval workflow 用）。
  不要把金鑰寫進任何檔案、commit、issue、聊天或截圖；AI 助理不要讀取或印出 `.env`。改設定改 `.env`；範本改 `.env.example`。
  Settings 已設 `extra="ignore"`：.env 有多餘舊變數不會炸，但也**不會警告拼錯的變數名**。
- **專案資料夾搬家後**（2026-09-19 發生過）：venv 的 `.exe` 啟動器（`pip.exe`、`uvicorn.exe`、`activate`）寫死建立時的路徑會失效，
  所以一律 `python -m pip`／`python -m uvicorn`／`python -m pytest`（啟動腳本已這樣寫）。複製過來的 `venv/`、`node_modules/` 可能缺檔
  （症狀：`import pandas` 失敗、`npm run lint` 找不到模組），而 `pip install -r` 會以為都裝好了 → 刪掉重建
  （`python -m venv venv` 再 `python -m pip install -r requirements.txt`；前端 `npm ci`）。
- **async 端點內不要直接呼叫 requests / 檔案或資料庫 IO**：會卡死整個 event loop（AI 呼叫最長 `AI_TIMEOUT_SECONDS`＝60 秒）。
  照 `pandas_task_processor.py` 的做法包 `asyncio.to_thread`；store 的方法（Parquet 與 Postgres 版）都是阻塞 IO。
- **使用者或 AI 給的網址，對外請求一律走 `app/utils/safe_url.py`**（SSRF 防護），不要直接 `requests.get`。
  不要改回「用 `urlparse` 檢查、再把原字串交給 requests」：兩者對反斜線的解讀不同，`http://127.0.0.1:10000\@example.com/`
  會讓檢查器看到 example.com、實際連到 127.0.0.1:10000（安全審計 V-01，2026-11）。`safe_get` 連線固定到 `check_url_target`
  檢查過的 IP（V-03）；測試要 mock 連線時替換 `safe_url._pinned_request`。
- **AI 的輸出不能直接決定信任等級**（安全審計 V-02）：使用者貼的文字與被爬的網頁會進 AI 的提示，可被提示注入。
  AI 給的來源一律 `grade_sources(..., untrusted=True)`（拿掉 AI 自帶的 verdict／tier、標題不能升 Tier 2）；第 9 節 ④。
- **燈號與文案各只有一個來源**：燈號只讀 `frame_type`／`frame_label`（`verdict.frame_of`），前端與 Threads 回覆不自行由
  `risk_type` 推顏色；前端使用者看得到的字一律放 `src/i18n.js`。
- **runtime 資料不要提交**（`factcheck.db`、`tasks.parquet`、`data/threads_*`… 已 gitignore）。`knowledge_base.parquet` 是已提交的種子，
  平常執行造成的變動不用 commit；例外只有 FR-18 清洗後提交過一次的新種子（第 4 節）。
- commit 訊息結尾加 `Co-Authored-By: <model> <noreply@anthropic.com>`。
- 大檔不進 git（GitHub 單檔上限 100MB）：`docs/demo/*.mp4` 原檔、plantuml jar、舊報告影片（895MB，放雲端硬碟）；
  網站播放用的 12 MB demo 影片例外，放在 `code/frontend/public/demo/`。
- **資料層有兩種後端**（2026-09）：預設 `STORAGE_BACKEND=local` = SQLite（熱門）+ Parquet（快取/任務/回饋）；
  `STORAGE_BACKEND=supabase` 且有 `SUPABASE_DB_URL` = Supabase Postgres + pgvector（`app/services/pg_store.py`）。
  **取得 store 一律走 `app/services/store_factory.py`**，不要在新程式直接 `PandasStore()`／`TaskStore()`；
  改 store 行為時本機版與 Postgres 版要一起改（`tests/test_pg_store.py` 是兩邊行為一致的契約測試）。
  本機預設讀寫的是本機檔案，**不是線上那一份**；本機 `.env` 設成 supabase 就是直接讀寫線上正式資料（小心）。
  2026-07 移除的舊 PG 死碼（`app/database.py`、舊 PG models）與現在的 pg_store 無關，不要復活它們。
- **新增公開端點時要想到上線護欄**：會花 AI 點數的走 `ai_budget`、會寫資料庫的加欄位長度上限與
  `rate_limited_response(request, scope)`；測試中護欄預設關閉（`tests/conftest.py`）。
- **單機單寫者假設（只限本機檔案版）**：`parquet_io` 的原子寫入與鎖只保護同一個行程；Parquet/SQLite 沒有跨行程鎖。
  batch_verify_pending.py 與後端伺服器同時「寫入」有機率互相蓋掉（讀取無妨）。跑批次或評測 `--seed-db` 時避免同時做大量查證。

---

## 8. 待辦 / 進行中（更新時請維護這段）

### 未完成（現況）
- [ ] **安全修補上線**（分支 `security/audit-fixes-2026-11`，2026-11-26；審計報告與進度只在負責人電腦 `docs/security/`，不進 git）：
      負責人說「推」才合併。上線後：① 用 `GET /api/admin/client-ip-debug`（經 Vercel 與直接打 Render 各一次）決定 `TRUSTED_PROXY_HOPS`
      並寫進 render.yaml（V-04，預設 0 仍可被偽造）；② 前端 CSP 觀察一週沒問題後把 `Content-Security-Policy-Report-Only` 改成
      `Content-Security-Policy`（V-07）；③ 每週評測的安全題綠燈比例會下降（AI 判 SAFE 改黃燈，V-02），覆核時別當成退步
- [ ] **信心程度驗證（負責人 2026-10-28：這一輪最重要；驗證沒過關就拿掉信心標示）**：計畫在
      `docs/test/信心程度驗證計畫.md`（過關標準 2026-10-28 負責人確認：照草案）。已知：AI 自評分數 `confidence_score` 沒有鑑別力（AUROC 0.53），
      綠燈條件 `GREEN_MIN_CONFIDENCE=0.7` 擋不到任何 SAFE 判定；同一則內容兩週重查，AI 判定 17% 不同。
      以每週評測已判讀的題目＋時間切分＋重複內容分群驗證證據信心（含可靠度圖、ECE、Brier），
      同時比較 `text-embedding-3-small`／`-large`／`bge-m3`；接著做純模型比較（計畫 `docs/test/模型比較計畫.md`：2,000 題凍結題庫，
      `gpt-5.6-luna`、`gpt-6-luna`＋high、Spark 的開源模型，最後一列是「完整系統」），目標 2026-12-03 期末成果展。
      **2026-10-28 腳本已寫好（研究分支 `claude/github-project-relevance-gunvht`，票 O-37）**：負責人決定不在 GitHub 設
      `CGU_API_KEY`，改在自己電腦上跑（本機 `.env`），指令見 `docs/test/研究批次_本機執行.md`（`research_run.py` 一行跑完；
      `update` 每三天更新一次資料，可設 Windows 工作排程器）；隨時可以跑，不必等週四重置。實作細節見兩份計畫的第 7 節。
      GitHub Actions 的 `research` workflow 保留（沒有 secret 時只有不花錢的步驟能跑；不必放 main，以 API 對分支觸發即可）。
      **結果（10-28～10-31 負責人電腦跑完）**：模型比較 `docs/test/results/model_benchmark_2026-10-31.md`——`gpt-5.6-luna` 留用
      （漏判 15、近期新查核 78.5%；`gpt-6-luna` high／medium 漏判 20）、gemma 準確率最高但漏判 99、gpt-oss 與 nemotron-bolt
      約一半格式錯誤、完整系統比單用 AI 多對 12 題（p = 0.017）。信心驗證 `docs/test/results/confidence_validation_2026-10-28.md`
      （只有 small）：四項過三項，**標準 2「高」93.7% < 95% 沒過**；錯的 20 題全是 Cofacts「不是謠言」的訊息與查核機構判為不實的
      內容幾乎一樣（查核來源互相矛盾）。2026-10-31 負責人看過結果後決定另看「排除 Cofacts 短訊息（少於 30 字）」：報告加參考
      分析，過關仍以全部題目為準（兩份計畫第 8 節）。**下一步**：負責人電腦跑 `research_run.py report --commit`（不花錢）與
      嵌入模型比較（bge-m3、large；`研究批次_本機執行.md` 第 4 節），再決定信心標示留不留
- [ ] 雲端知識庫補 demo 用的 gold 列：`scripts/threads_sim_seed.json` 的「健保卡即日起停用」不在搬上雲的資料裡
      （本機測試還原時被蓋掉）；上線驗證時另外產生了 3 筆未證實的測試列（含同 hash 的那一則），
      要先刪掉再以 STORAGE_BACKEND=supabase 執行預熱，否則 hash 層會先命中未證實的那筆
- [ ] Threads：**2026-10-01 已串接並搬上雲端**（票 B-38、B-39；`docs/test/threads_live_log.md`）。剩非測試人員貼文、
      延遲量測與截圖（票 T-16、O-27）、授權約 2026-12-29 到期要重新授權。**Meta App Review 先不送**（2026-10-03 負責人決定
      先用測試版：要試用的人加為 Threads 測試人員、帳號設公開；送審準備清單與表單草稿留在 `docs/rebuild/meta_app_review.md`）；
      步驟見 `docs/rebuild/threads_live_checklist.md`。原本的說明：
      要公開給陌生人用必須通過 Meta App Review（＋企業驗證）。FN-4 的三項行為（HTTP 429 → `backoff_until`、未知 4xx →
      標 failed 不回覆、container `FINISHED` 才 publish／`ERROR` 重建一次）已於 2026-09-20 實作並以模擬與 mock 測過（T-12／T-13）；
      提及分頁（最多 5 頁）與回覆配額護欄（剩不到 10 則本輪不回）已於 2026-09-30 實作（T-14）；
      回應格式尚未對真的 Threads API 驗證（票 T-17）。state 檔新增 `backoff_until`／`backoff_n`／`transient_n`、`failed`、`pending_publish`
- [ ] PF-2 向量快取命中率 **65%（13／20）< 準則 70%**：以組員（姚睿）審定的改寫句題組重測（票 O-11）。DEF-05 已於 2026-09-19 修正
      （`scripts/reembed_vectors.py`，13 筆重算、本機與 Supabase 同步），但離線複查顯示那 20 句的原文向量本來就正常，未命中是相似度真的不夠；
      **不以調低 0.75 門檻來過關**（那是實測校準值，調低會提高誤命中）
- [ ] 測試計畫書 6.3 的未結缺陷（完整原文在 `docs/test/TP-FNV-2026-01.md`）：
      DEF-03 知識庫頁同一主張出現兩張卡且標籤不同（同一 Cofacts 文章分別以 TEXT 與 URL 入庫、各自判定）；
      DEF-04 部分已證實列的「主張」其實是查核機構文章標題卻被標為假訊息（待負責人逐筆人工確認）；
      DEF-05 128 筆已證實列中 11 筆向量維度是 768（5 筆）／3072（6 筆），實際可參與語意命中的是 **102 筆**（不是 113）
      → 用 `text-embedding-3-small` 重算，**已於 2026-09-19 完成**（`scripts/reembed_vectors.py --apply --target both`）；
      DEF-06 價目表低估一半 → **已於 2026-09-24 修正**（改為閘道計價 1.5／9）；
      DEF-07 `pd.concat` 全 NA 欄 FutureWarning → **已於 2026-09-24 修正**（`parquet_io.concat_rows` 先對齊型別；
      全套 pytest 以 `-W error::FutureWarning` 通過）；
      DEF-08 `backend_down` 橫幅與首頁 inline 驗證紅字用了判定色 token，與 spec §8.1「紅黃綠只用於判定」字面衝突（待 6.4 審查裁定）
- [ ] 首頁圖片上傳 UI（票 S-13，P1）：後端端點已有檔頭檢查與 10 MB 上限；票 B-26 的圖片 bytes hash 快取與寫知識庫尚未做
- [ ] `/bot` 機器人狀態頁（票 S-11）：已上線（2026-09-30；模式徽章、上次輪詢、錯誤、最近回覆、2 秒刷新；fixture 可看三種狀態）；截圖檢核未做
- [ ] 上線後準確率量測（計畫已寫：`docs/test/上線後準確率驗證計畫.md`）：先建 90 題的不公開新題庫（M1，約 USD 0.6），
      再開始每週 20 筆的線上抽樣雙人獨立覆核（M2）。現有 150 筆已飽和且公開，不能用來宣稱上線準確率（第 6 節）
- [ ] （選）前端加「評測數據」分頁顯示混淆矩陣/accuracy
- [ ] 第三方實測（陳仁暉教授 2026-09-21 審查意見；HANDOFF 待辦第 4 項）：作業包 2026-10-15 已備妥（`docs/test/第三方實測_說明.md`、題卡、
      記錄表與問卷 CSV；達成＝3 分鐘內查完訊息並說出判定與查核來源）。待組員找 5～8 位非團隊受測者，收齊後由 Claude 計分
- [ ] 覆核 2026-10-19 的每週評測（第一次用判定校準 v4，票 B-43；`docs/test/results/weekly/weekly_eval_2026-10-19.md`）：
      歷史風險題漏判率 12.8% → **2.0%**（40／1,996）、判紅燈 83.5%、無法查證 14.5%；安全題被判紅燈 55.0% → 54.0%、無法查證 33.9%；
      本週新查核 29 題（全是假訊息）紅燈 19、無法查證 9、漏判 1。待覆核：漏判 1 筆與無法查證 9 筆。
      （v2 讓漏判率 10.4% → 12.8%，負責人 2026-10-15 選 B；開發組的比較在 `docs/test/results/prompt_calibration_2026-10-12.md` 第 6 節。
      第一次 `weekly-eval`（2026-10-05）的偽陰性 6 筆已覆核：5 筆是詐騙對話的單句、1 筆是 MyGoPen 主張太短，後者由票 B-41 修正）
- [ ] 專題海報（票 O-32）：兩張 A1 已完成（`presentations/2026-10_專題海報/`，數字出處寫在該資料夾 README）；待送學校影印店輸出
- [ ] 已知限制：Cofacts 的 RUMOR 一律標 MISINFO，其中的詐騙訊息（釣魚、假中獎）命中時燈號是紅色「假訊息」而不是「詐騙警告」
- [ ] 提供查核機構的熱搜名單（FR-21 延伸）：`hot_claims.rank()` 已可用於未證實內容；還缺管理端點、電話／帳號／人名遮蔽、
      隱私政策增列「提供查核機構」用途（現行政策只寫「供後續相同或相似內容快速比對」）
- [ ] 熱門牆標記規則的缺口（第 9 節範圍，改規則需負責人決定）：MyGoPen 的【詐騙】標籤不算確定判定，詐騙警示文章不會寫進知識庫；
      TFC 近期 RSS 標題多半沒有判定標籤（2026-09-22 抽 10 篇只有 1 篇命中），查核結論進庫以 MyGoPen 與 Cofacts 為主

### 已完成（2026-09 重做與上雲）
- [x] CGU 每週額度（2026-10-11 查、10-15 更正）：每週 USD 10、週四重置（台灣時間週四 03:00～週五 03:00 之間）；
      閘道帳上曾有兩週顯示 20，10-15 起是 10。週日的評測在週期中間、先讀剩餘額度再跑（最多 6、保留 3），不必改排程
- [x] AI 模型改為 `gpt-5.6-luna`＋備援 `gpt-6-luna`（2026-09-30，票 B-37）：閘道已下架 `gpt-5.4-mini`，正式站新內容的判讀全數是
      fallback。以 150 題與本週 41 則新查核比較兩個候選模型後選定；遇到 404 `model_not_found` 自動改用備援；同步時檢查模型清單。
      舊評測結果封存在 `data/eval_archive_gpt54mini_2026-09/`
- [x] 查核結論同步（FR-23，票 B-35）與每週新查核自動評測（FR-24，票 B-36）＋兩個 workflow（票 O-30，取代 factcheck-daily）；
      2026-09-30 設好 `ADMIN_TOKEN` 後第一次同步完成（18,453 筆，正式知識庫已證實 18,604 筆；知識庫頁列表 0.5 秒、搜尋 2.2 秒）。
      實測改寫過的謠言與查核報告相似度 0.738（未達 0.75 快取門檻），AI 判讀後結果頁列出該報告、信心「中」（similar_case）
- [x] 證據信心（FR-22）上線（2026-09-24 推送；正式站快取命中查核機構列時顯示「信心 高」）
- [x] 查核結果回補與本站熱門查證（2026-09-22，spec v1.4 FR-20／FR-21，票 D-06、B-27～B-29、S-15）：
      URL／hash 命中未證實列時只讓 rule／gold／admin 列取代；`/api/trending/refresh?analyze=false`；
      `recheck_unverified.py` 唯讀盤點；`GET /api/knowledge/hot` 與熱門頁「本站熱門查證」分頁。pytest 718、Postgres 契約 26、前端 390
- [x] 2026-09 重做流程啟動：`docs/rebuild/` 依序為 00_consensus（grill 共識）→ 01_spec（功能+UX v1.3）
      → 02_mockup_brief + mockup/（設計畫布 .dc.html）→ 03_tickets（109 張票，依賴/排程/驗收指令）。
      **之後的實作一律照 03_tickets.md 的票做**；來源分級規則見共識 §9（只有已判定的查核來源才算來源）
- [x] 票 P-01／B-01／B-12 完成：Vite 釘 8.3.0 穩定版＋plugin-react ^5.2.0（移除 overrides）；
      ai_service 系統 prompt 加 FR-19 來源規則；新增 `app/utils/source_tier.py`（Tier 1/2/3、
      Cofacts 回覆查詢、離線模式不發請求）＋ tests/test_source_tier.py；pytest 65 passed
- [x] 票第二批（B-04/05/07/08/10/11/13/14、T-07、P-02/03/04/05/06）：`app/utils/verdict.py`（紅黃綠 8 列
      單一權威 + `is_fallback` 唯一判斷點）；PandasStore 寫入門檻（verified/source_tier，向量層只比對
      verified=true）；news_fetcher 阻塞呼叫全改 to_thread；移除 Serper/Google News/Playwright/yt-dlp；
      tasks.parquet 擴欄＋上限 5000；threads_state 原子寫入；CI 加前端 job；`public/` 三個靜態頁；
      `vercel.json`；`src/i18n.js` 文案表；舊查核儀移到 `legacy/`。pytest 133、前端 unit 156 全過
      （當時的過渡狀態——種子全為 verified=false、SAFE 一律黃燈——已隨下一項 D-05 套用與票 B-15 完成而結束）
- [x] D-05 資料清洗已套用（2026-09-16，負責人核准）：知識庫 218 筆（verified 128，113 筆帶向量；其中可用的 1536 維是 102 筆，見 DEF-05）、
      熱門 24 筆全 verified；Google News 與徵才/小考題/TOP10/聊天碎片等髒資料已刪。
      向量快取恢復命中（只比對 verified=true）。審閱紀錄 `docs/test/clean_sources_review.md`
- [x] 後端上雲（2026-09-19）：Supabase 資料層（pg_store + store_factory + migrate_to_supabase，已搬
      knowledge_base 218／fact_check_records 24／tasks 37）；上線護欄（每日 AI 300 次、每 IP 30/分 200/時、
      請求 1 MB／圖片 10 MB、圖片檔頭檢查、回饋欄位長度上限）；Render Blueprint + keepalive + runbook；
      前端「連不到後端」橫幅自動重試。pytest 553 passed（另 24 個 Postgres 契約測試需 RUN_PG_TESTS=1）
- [x] 雲端正式上線（2026-09-19）：Render 服務 `https://fakenewsverify-api.onrender.com`（Blueprint）；
      `code/frontend/vercel.json` 的 /api 代理已指向它；`BACKEND_BASE_URL` 已設、keepalive 每 10 分鐘執行。
      實測：`/api/health` 回 `storage_backend=supabase`、AI 即時判讀 9–27 秒、語意快取命中 3 秒且不耗每日額度

### 已完成（2026-07 以前；歷史紀錄）
> 以下保留當時的原文。其中提到的單檔查核儀、myai168／多 provider、Google News、yt-dlp、`App.jsx`／`mockData`、深色預設等，
> 已在 2026-09 重做時移除、封存或取代——**現況以第 1～4 節為準**。
- [x] 評測系統 + 150 筆資料集 + FP/FN 分析（accuracy 96%、FN=0）
- [x] 改用學校中繼 API（gpt-5-mini 主 / Claude 備援）+ CGU embedding
- [x] 新增 CGU AIR Gateway provider（AI_PROVIDER=cgu），保留 myai168 OpenAI/Claude 舊方案
- [x] 前端：移除測試卡片、加「資料庫」分頁（瀏覽/搜尋/篩選快取內容）
- [x] 前端 CSS 美化（漸層導覽、柔和背景、風險色卡、空狀態）
- [x] 省點數開關（ENABLE_SCHEDULER 預設關、USE_WEB_SEARCH、gpt-5-mini+minimal）
- [x] 修正熱門/資料庫誤標：只在「確定不實」才標假訊息（Cofacts RUMOR 判定 /
      MyGoPen·TFC【錯誤/誤導/假】標籤）；Cofacts 改抓 RUMOR-verified；其餘標 PENDING
- [x] 統一卡片風格 InfoCard：今日熱門/資料庫同款卡片；PENDING 顯示「未查證」；
      /api/trending 已查證優先
- [x] 目錄攤平：`code/backend/factcheck_system/*` → `code/backend/`；刪死檔/alembic/inner pkg
- [x] 修正熱門「全是 Cofacts 個人對話」：`api/trending.py` 改真新聞(MyGoPen/TFC/Google)
      優先、Cofacts 個人投稿限量(≤3)排到最後，避免單一來源洗版
- [x] 新增單檔查核儀 `fake-news-detector.html`：設計token系統+環形儀表盤+掃描動畫+三視圖；
      熱門/資料庫接真後端、離線 fallback；分類中文化、198筆顯示前60；localStorage 歷史
- [x] React 前端深色化：改採查核儀設計語言(深色青綠+語意色)，改 index.css/mockData/App.jsx；邏輯不變
- [x] 一鍵啟動改版：`start.bat`/`start.sh` 路徑修正(攤平後 `code\backend`)、改啟動後端+查核儀；
      新增 `_run_detector.bat`(http.server 8090)
- [x] 一鍵啟動加 React：`start.bat`/`start.sh` 同時開後端 + 查核儀(8090) + React(5173)
- [x] 查核儀檢測接後端：改接 `/api/analyze/sync`(同步真 AI)、信心度→可信度換算、
      失敗自動 fallback 前端啟發式、標「即時 AI／離線」；後端 AI 額度用盡時仍不壞
- [x] 深/淺色主題切換：查核儀 + React 都加(data-theme + localStorage、深色預設)、
      新增 `--c-topbar-bg` token 讓頂欄跟著主題變
- [x] claude 引擎跳過 web_search（myai168 anthropic 中繼不支援 hosted 工具）
- [x] 修 bug：AI 額度用盡時 `/sync` 回 200 fallback，查核儀誤換算成「可信度 2/高風險/即時 AI」
      → 查核儀與 React 都改為辨識 fallback（summary 前綴）後轉離線/分析失敗顯示
- [x] 效能：阻塞呼叫（AI/embedding/爬蟲/來源驗證/yt-dlp）改 `asyncio.to_thread`；
      向量搜尋 numpy 矩陣化；`CRAWL_WITH_SCREENSHOT` 預設關（截圖無下游使用者）
- [x] 大掃除：刪 PG 死碼（app/database.py、4 個 PG models、pgvector 方法、5 個 emoji 舊 scripts）、
      requirements 刪 redis/rq/openai/aiohttp/Pillow、前端刪 axios、docker-compose 精簡為 backend-only、
      `.env.example` CORS 補 8090、`start-debug.bat` 修攤平後路徑
- [x] 修 start.bat pip 報錯：requirements.txt 中文註解 → cp950 UnicodeDecodeError；
      改純 ASCII + config 加 env_file_encoding="utf-8" + 清 venv 殘破 ~andas
- [x] Threads 查核機器人（延伸功能，模式 2）：threads_service + threads_bot + /api/threads；
      @機器人回覆可疑貼文 → 三層快取+AI 分析 → 自動回覆紅黃綠+來源；預設關、缺 token 全自動停用
- [x] 修「同一謠言兩種標籤」bug：查核報導判定對象統一為被查核的主張（見第 9 節三道防線）；
      RSS 標題 &nbsp; entities 清乾淨（_strip_html 解 entities + fix_factcheck_labels.py 修舊資料）
- [x] 單元測試 + CI：tests/ 當時 31 個 pytest（快取/標記規則/fallback契約/API冒煙/URL過濾，
      離線零點數；現在的數量見第 4 節）＋ .github/workflows/ci.yml（push/PR 自動跑，對應專題「測試驗證/品質保證」）
- [x] React 前端現代簡約化：token 精修（低對比邊框、主題感知陰影 --shadow-card/pop、
      柔和光暈）、裝飾 emoji 換幾何記號（✕/!/✓ 語意色）、標題列 accent bar；深淺色皆保留
- [x] 修「向量檢索沒真正發揮」：文字輸入改為先以原文查向量（舊版拿爬完全文比對，
      永遠過不了門檻）；門檻 0.88→0.75（實測校準，見第 3 節）；回應加 cached/cache_layer
      欄位＋雙前端顯示命中層；實測改寫版謠言命中 vector 層（6s、零 AI 點數）
- [x] 自主掃描優化第二輪（2026-07-12）：修「文字輸入分析對象被爬到的網頁偷換」
      （AI 一律分析使用者原文，爬到的頁面降級 similar_news；含 mock 回歸測試）；
      news_fetcher print 外部文字 cp950 崩潰 → _print 安全輸出；TaskStore 修剪(500筆)；
      /api/analyze 輸入驗證；README 全面更新
- [x] 批次查證腳本 batch_verify_pending.py（抓 RSS + 清 PENDING、CGU 預算護欄、
      預設關 web_search、零進展自動停）；跑完：熱門 63 筆 PENDING 歸零
      （MISINFO 30/SAFE 13/SCAM 8/UNVERIFIABLE 12）、知識庫 236 筆(200 帶向量)、
      三輪批次總花費 $0.127（CGU $20 額度）
- [x] 修 retry 空轉三連 bug：內容不足標 UNVERIFIABLE 終態（不再無限重試）；
      AI 暫時失敗與內容不足分開處理；`.in_([...,None])` 比不中 SQL NULL
      → 15 筆 NULL 記錄對 retry 隱形，改 or_(is_(None), in_([...]))
- [x] 前端整合決策：React 為唯一主介面（start.bat/start.sh 只開後端+React）；
      查核儀降級為離線備援（雙擊 = 純離線模式；_run_detector.bat = 接後端模式）
- [x] 文件一致性大掃描（2026-07-12）：根 README 全面重寫（原本還在講 factcheck_system
      路徑/PG+Redis 部署/0.88 門檻、結構樹有不存在的目錄）＋ CI/評測徽章；
      SCHEMA.md 修 768→1536 維、快取流程圖、UNVERIFIABLE 狀態、單寫者注意；
      前端 README 補 Knowledge/主題/token；React 補 UNVERIFIABLE 樣式（原誤顯示「待分析」）

## 9. 標記規則（重要，勿退回舊邏輯）
- **只有「確定不實」才標 MISINFO**：Cofacts 文章需有 `RUMOR` 回覆；MyGoPen/TFC
  標題需帶【錯誤/誤導/謠言/不實/易誤解/假】。其餘一律 `PENDING`（未查證），不要因為
  「來自查核網站」就整批標成假訊息（這是先前的 bug）。
- **主流媒體「查核報導」判定對象是被查核的主張，不是報導本身**（2026-07 修的 bug：
  同一 SIM 卡謠言，ETtoday 報導被標 MISINFO、華視報導被標 SAFE）。三道防線：
  ① `_title_indicates_debunk()`：標題同時含查核語境詞(查核/闢謠/澄清/網傳…)＋不實判定詞
  (不實/假的/過度誇大/打臉…) → 確定性標 MISINFO（可覆寫 AI 誤標的 SAFE，零 AI 成本）；
  ② AI 分析新聞時帶 `_NEWS_ANALYSIS_GUIDANCE` 補充指示（判主張不判報導）；
  ③ 既有資料修復：`scripts/fix_factcheck_labels.py`（冪等、支援 --dry-run，
  同時清 RSS 殘留的 &nbsp; 等 HTML entities；`_strip_html` 已改為會解 entities）。
- `_is_real_claim()`：純網址 / 無中文 / 標籤雲 / 太短 → 不索引進 knowledge_base。
- **台灣事實查核中心的判定取自「查核結果」分類**（2026-09-24，`app/services/tfc_client.py`；熱門牆抓取與批次入庫共用）：
  錯誤、部分錯誤 → 確定不實（`verdict="FALSE"`，與 Cofacts 的 RUMOR 同等）；事實釐清、證據不足不算判定。新版標題沒有
  【錯誤】標籤，所以 `_cleanup_legacy_strings` 對 `/fact-check-reports/` 網址與 Cofacts 一樣不以標題退回未查證。
- **寫進知識庫的主張只收看得出被查核說法者**（`_claim_for_index`）：標籤問句標題（【錯誤】網傳XXX？YYY？結論）取**最後一段結論以外的
  所有問句段落**，以「，」相接、最多 3 段；第二段以後若是查核者的評語（謠言、假新聞、還在傳…）不收。2026-10-12 以前只取第一個
  問號前，MyGoPen「【謠言】日月同輝照片？用16部相機等62天捕捉？錯誤描述」只存了「日月同輝照片」，被查核的說法不在知識庫裡
  （每週評測覆核 `docs/test/results/weekly/review_2026-10-05.md`）；舊列由 `scripts/fix_title_claims.py` 就地改寫（id 不變）。
  沒有標籤的標題只收「網傳／流傳…「主張」」引號內的主張；台灣事實查核中心新版的**結論句標題不收**（「健保署不會用 LINE
  通知健保卡異常」當成謠言會把正確說法標成假訊息）。熱門牆上這類報告改以「網傳「主張」」呈現。
- **否定的判定不算不實**（2026-09-23）：【非謠言】【非詐騙】【不是謠言】與標題中的「並非謠言」結論是「不是假的」，
  `_NEGATED_VERDICT_RE` 讓 `_title_says_false`／`_title_indicates_debunk` 不因含「謠言」二字就標 MISINFO
  （批次抓 MyGoPen 全站時發現 7 篇【非謠言】被標成假訊息）。
- **來源分級三條規則**（共識 §9、FR-16／FR-17；負責人明確要求：還沒被查證的東西不能當來源，那是髒資料）：
  ① **Tier 定義**（`app/utils/source_tier.py`）：Tier 1「查核機構」= TFC、MyGoPen、`*.gov.tw`、WHO、CDC，以及**有 RUMOR／NOT_RUMOR
  回覆**的 Cofacts 文章；Tier 2「媒體查核報導」= 其他網域但標題命中 `_title_indicates_debunk`；Tier 3「相關討論（未查證）」= 其餘
  （含求證平台上還沒人回覆的貼文、Google News 轉址、社群平台）。網域一律精確尾綴比對（`gov.tw.evil.com` 是 Tier 3）。
  ② **只有 Tier 1／2 能顯示為「查核來源」**（結果頁、Threads 回覆、分享文案、知識庫頁皆同）；Tier 3 放 `related_discussions`。
  沒有任何 Tier 1／2 來源 → 顯示「尚無查核機構證實」，而且**不給綠燈**。
  ③ **知識庫寫入門檻**（`pandas_store.compute_write_gate`，雲端版共用）：`verified=true` 的條件是至少一個通過 `url_validator` 的
  Tier 1／2 來源，或確定性標記（`label_source` 為 rule／gold／admin）；否則以 `verified=false` 保存——不參與向量命中、不出現在知識庫頁。
  ④ **AI 自己給的來源不能自我升級**（安全審計 V-02，2026-11）：Tier 2 的「標題命中查核語境」只採用伺服器自己抓到的標題（RSS），
  AI 寫的標題不算；AI 在來源附的 verdict／tier 欄位一律拿掉，Cofacts 一律實際查。`AI_SAFE_REQUIRES_FACTCHECK=true`（預設）時，
  **AI 判 SAFE 一律不算已證實**：AI 引用的網頁改列相關討論、黃燈「尚無查核機構證實」、知識庫列存 `verified=false`（快取命中的舊列一樣）；
  綠燈只留給查核機構規則列與管理者覆寫。理由：Tier 1 只看網域，只能證明「網址存在」，不能證明該頁支持 AI 的判定。
  **2026-12 起再加一道：AI 自己引用的來源，網域要在 `source_tier.PUBLIC_FACTCHECK_DOMAINS`（TFC、MyGoPen、Cofacts）才能 `verified=true` 公開**；
  who.int、cdc.gov、gov.tw 與媒體查核報導（Tier 2）仍可在結果頁當來源顯示，但 AI 判定不進公開知識庫與熱門（提示注入污染事件）。
  使用者貼的查核機構網址、`factcheck_sync`（rule）、gold、admin 覆寫不受影響。提示注入樣式的輸入（`news_guard.looks_like_prompt_injection`）一律 `verified=false`。
  **無來源 MISINFO 護欄**（`app/utils/news_guard.py`，`_finish_ai` 內）：AI 判 MISINFO 又沒有 Tier 1／2 來源時，內容像近期事件新聞
  （事件動詞＋具名機構或日期、無謠言用語與詐騙特徵）改判 UNVERIFIABLE，其餘信心上限 0.85（燈號不變；讀到護欄上線前存下的快取列也同樣套用）。每次判讀的 prompt 最前面另加
  台北時區的「今天日期」前言（`ai_service._current_date_preamble`）。**太短輸入**（去標點後 <4 字或只有「這是真的嗎」之類，
  `app/utils/input_check.py`）：處理器直接回固定 UNVERIFIABLE，不送 AI、不耗額度、不寫庫（Threads 機器人另有自己的 8 字規則，未合併）。
- **紅黃綠燈號只有一個權威**：`app/utils/verdict.py` 的 `frame_of()`（8 列規則表寫在該檔開頭）。AI 的系統 prompt 也要求
  `sources` 只列已做出判定的來源、找不到就回 `[]`（FR-19，`ai_service.SYSTEM_PROMPT_V41`）。

## 10. 查證紀錄儲存 & 是否需要登入

| 資料 | 本機（`STORAGE_BACKEND=local`） | 雲端（Supabase） | 說明 |
|------|------|------|------|
| 查證任務＝結果頁 `/r/{id}` | `tasks.parquet` | `tasks` 表 | ✅ 持久、匿名；上限 5,000 筆，只修剪已結束的任務；知道網址的人都能看（分享用） |
| AI 判定快取（知識庫） | `knowledge_base.parquet` | `knowledge_base` 表（pgvector） | ✅ 持久，**全站共用、匿名**（非個人歷史） |
| 熱門牆 | `factcheck.db`（SQLite） | `fact_check_records` 表 | ✅ 持久 |
| 每日 AI 次數 | `factcheck.db` 的 `ai_usage_daily` | `ai_usage_daily` 表 | ✅ 重啟不歸零 |
| 管理者覆寫／使用者回饋 | `admin_overrides.parquet`／`user_feedback.parquet` | 同名資料表 | ✅ 持久 |
| 個人查證歷史（首頁「最近查證」） | 瀏覽器 `localStorage`（key `fcc_history_v1`） | 同左 | 只存在那台瀏覽器、沒有伺服器副本；最多 50 筆、首頁顯示最近 5 筆（`src/lib/history.js`） |
| Threads 機器人狀態、回覆紀錄、token | `data/threads_*` 本機檔案（模擬模式與測試） | `threads_kv`、`threads_replies` 表（live 模式） | ✅ 持久，雲端重啟不會重複回覆；見第 11 節 |
| 每 IP 限速計數 | 行程內記憶體 | 同左 | 重啟歸零（守預算的是每日 AI 次數） |

- **沒有使用者帳號 / 登入系統**，也不做（共識 §2；過度設計、牽涉帳密安全）。「重整後還看得到自己查過什麼」已用 `localStorage` 解決；
  `/history` 全頁是 P2、未排（票 S-14）。只有要「跨裝置看個人歷史」才需要會員系統。

## 11. Threads 查核機器人（2026-10-01 起在雲端以 live 執行；開發模式，只收測試人員的提及）

**功能**：使用者在 Threads 上「回覆一則可疑貼文並 @機器人」（或直接 @機器人貼可疑文字）→ 機器人讀原貼文 → 走與網站相同的
三層快取＋AI 管線 → 回覆燈號＋摘要＋查核來源（只列 Tier 1／2，沒有就寫「尚無查核機構證實」）＋結果頁連結 `{PUBLIC_BASE_URL}/r/{id}`
＋「AI 自動判讀，請自行查證。」（≤500 字，模板在 `threads_reply.py`）。機器人帳號：`BOT_HANDLE=factcheck_tw_bot`。

**三種模式**：`THREADS_MODE=off | live | sim`（程式一律讀 `settings.threads_mode_effective`；舊的布林開關鍵已被它取代）。
- `off`（程式預設）：排程不啟動，`POST /api/threads/poll` 回 `threads_disabled`。**雲端（render.yaml）是 `live`**。
- `sim`（**進度報告與 demo 影片用的就是這個**）：`FakeThreadsService` 不打 Threads API、不需要 token——讀 `data/threads_sim/mentions.json`
  （格式範例 `scripts/threads_sim_mentions.example.json`）、回覆寫到 `data/threads_sim/replies.jsonl`。
  `test_threads_bot.py --reset-sim` 會清模擬紀錄，並用 `scripts/threads_sim_seed.json` 以 `label_source="gold"` 預熱知識庫，
  poll 時 L1 hash 命中、不呼叫 AI、斷網也能回覆。
- `live`：真的讀 mentions 並回覆。**2026-10-01 已串接並實測**：Meta App「全民查證公社」、token 屬於 `@factcheck_tw_bot`
  （到期 2026-11-29）；負責人帳號直接 @機器人 → 回覆成功、結果頁在正式站打得開、不重複回覆（`docs/test/threads_live_log.md`）。
  **在負責人電腦上以 live 執行時要同時設 `STORAGE_BACKEND=supabase`**，查證結果才會寫進正式資料庫、回覆裡的 `/r/{id}` 才打得開：
  `$env:THREADS_MODE='live'; $env:STORAGE_BACKEND='supabase'; .\venv\Scripts\python -m uvicorn app.main:app --port 8000`。
  「在貼文底下回覆 @機器人」也已實測成功（機器人讀原貼文判讀）。這需要第五個權限 `threads_read_replies`：沒有它，提及列表要求
  `replied_to` 會回 500（程式仍保留退路：讀不到原貼文時，本文夠長就查本文、太短就回「讀不到原貼文」）。
  私人帳號的回覆收不到（實測：朋友改公開後才收到；Meta 官方文件也寫只通知公開貼文）。需要 Meta App（Threads use case）的五個權限：
  `threads_basic`、`threads_content_publish`、`threads_manage_replies`、`threads_manage_mentions`、`threads_read_replies`。
  通過 **Meta App Review（＋企業驗證）** 之前是開發模式：只收得到被加為 Threads Tester 的帳號的提及，不能公開給陌生人用。
  **2026-10-03 負責人決定先不送審**，維持測試版；送審準備資料留在 `docs/rebuild/meta_app_review.md`。
  token：`scripts/threads_auth.py`（需 `THREADS_APP_ID`／`THREADS_APP_SECRET`／`PUBLIC_BASE_URL`；授權後導回網站的 `/oauth/callback` 顯示 code）
  → 寫出 `data/threads_token.json`（60 天，`--refresh` 續期；存在時優先於 `.env` 的 `THREADS_ACCESS_TOKEN`／`THREADS_USER_ID`）。
  驗證：`test_threads_bot.py --live`（只驗憑證）→ `--poll`（會真的回覆貼文、花額度）。

**在雲端執行（2026-10-01）**：Render 上 `THREADS_MODE=live`、`THREADS_POLL_SECONDS=30`（每 30 秒檢查一次；開發模式收不到
webhook，這是最接近即時的做法）。`STORAGE_BACKEND=supabase` 且 live 時（`threads_state.use_db()`），狀態、回覆紀錄、token、輪詢鎖都存在
Supabase 的 `threads_kv`／`threads_replies`（`app/services/threads_pg.py`），雲端重啟不會忘記回過誰；本機若也要跑 live，一樣設
`STORAGE_BACKEND=supabase`，就會和雲端共用狀態與鎖、不會重複回覆（**不要**用本機檔案狀態跑 live）。
- 搬遷：`scripts/threads_cloud_setup.py`（預設 dry-run；`--apply` 把本機 `data/threads_state.json`、`threads_replies.jsonl`、
  `threads_token.json` 寫進 Supabase；雲端已有狀態時不覆蓋）。資料庫還沒有狀態時機器人一律略過（`threads_state_not_initialized`），
  避免全新的雲端機器人把所有舊提及當成新的回一遍。
- token：剩不到 10 天自動續期並寫回資料庫（`ThreadsService.refresh_if_due`）；授權 90 天到期要重跑 `scripts/threads_auth.py`，
  再 `threads_cloud_setup.py --token-only --apply`。
- 不休眠：Supabase pg_cron＋pg_net 每 5 分鐘呼叫 Render `/health`（`scripts/supabase_keepalive.py`；`--remove` 刪除）。
- 模擬模式（sim）與測試仍用 `data/` 下的檔案：`data/threads_sim/`、`data/threads_state.json` 等，全部 gitignored。

**端點**：`GET /api/threads/status`、`GET /api/threads/replies`（公開唯讀、不含 token）；`POST /api/threads/poll`（需 `X-Admin-Token`；
202 背景執行，已有一輪在跑回 409）。排程間隔 `THREADS_POLL_MINUTES`（預設 5）；上限 `THREADS_MAX_REPLIES_PER_POLL=5`、
`THREADS_MAX_REPLIES_PER_DAY=50`；Threads 的 24 小時回覆配額剩不到 10 則時本輪不回覆（`last_error=reply_quota_near_limit`，T-14）。

**引用貼文（2026-10-29）**：常見用法是第 1 則「.」引用別人的貼文、第 2 則回覆它並 @機器人，原貼文文字只有「.」。
原貼文或提及本身文字 <8 字時，`threads_bot._resolve_quoted` 以 `ThreadsService.get_quoted_post_id`（另開一次查詢取 `quoted_post`，
不併進 `get_post`，欄位失敗不影響原流程）找出被引用的貼文並改查它；讀不到（401／403／404，開發模式下原作者不是測試人員就會這樣）
回 `reply_cannot_read_quoted` 固定文案。**尚未對真的 Threads API 驗證**：`quoted_post` 的回傳形狀依官方文件（media id，也容許物件形狀）。

**防呆設計（改 code 前先看 `app/workers/threads_bot.py` 檔頭的 docstring）**：回覆成功後先原子寫 state 再寫 jsonl，不重複回；
不回機器人自己的貼文；只有圖片／影片、讀不到、太短 → 回固定文案、不經 AI；**AI 不可用（fallback）時不回覆、不標記**，下輪自動補回；
token 不進 log（`redact_token`）。Threads API 端點如有改版只需改 `threads_service.py`
（依 2026-01 官方文件：https://developers.facebook.com/docs/threads）。

---

## 12. 雲端部署（Render + Supabase + Vercel）

```
瀏覽器 → https://fakenewsverify.vercel.app（Vercel：React 靜態檔）
           └─ /api/* 由 vercel.json rewrite 同源代理 → Render 免費 web service（FastAPI，render.yaml）
                                                         ├─ Supabase Postgres + pgvector（資料）
                                                         └─ CGU AIR 閘道（AI / embedding）
GitHub Actions keepalive（每 10 分鐘）→ Render /health + /api/knowledge/stats
GitHub Actions factcheck-sync（每天兩次）／weekly-eval（每週日）→ Render /api/admin/*（X-Admin-Token = secret ADMIN_TOKEN）
```

- **金鑰只存在兩個地方**：本機 `code/backend/.env` 與 Render 後台的 Environment 頁
  （`CGU_API_KEY`、`SUPABASE_DB_URL`、`ADMIN_TOKEN`；embedding 也用 `CGU_API_KEY`）。repo 是公開的，`render.yaml` 只有鍵名。
  Supabase 只當資料庫用；不把 AI 金鑰放在 Supabase。
- **操作手冊**：`docs/rebuild/runbook_cloud_deploy.md`（負責人 Part A、驗證 Part B、免費方案限制、退回本機 + tunnel 的方法）。
- **確認雲端真的接上資料庫**：`/health` 的 `"storage_backend":"supabase"`。`SUPABASE_DB_URL` 沒設時後端會
  默默退回暫時硬碟上的本機檔案（看起來正常，但主機一休眠資料就消失）。
- **免費方案行為**：Render 15 分鐘沒流量休眠、喚醒約 1 分鐘（前端橫幅每 10 秒重試 `/api/health`；熱門、知識庫、結果頁的內容
  在後端回應後自動重抓，見 `useBackendStatus.js` 的 `useRetryWhenBackendUp`）；硬碟是暫時的；
  Supabase 免費專案 7 天沒活動會被暫停（keepalive 會讀資料庫）。
- **上線護欄數值寫在 `render.yaml`**（後台手動改的值，下次 Blueprint 同步會被檔案蓋回去）：
  `DAILY_AI_CALL_CAP=300`、`RATE_LIMIT_PER_MINUTE=30`、`RATE_LIMIT_PER_HOUR=200`；用量看 `/health.daily_ai_calls`。
  AI 模型 `CGU_MODEL`／`CGU_FALLBACK_MODEL` 與每週評測的 `WEEKLY_EVAL_MAX_USD`／`WEEKLY_EVAL_RESERVE_USD` 也寫在 `render.yaml`。
- **雲端刻意關閉**：`ENABLE_SCHEDULER=false`、`USE_WEB_SEARCH=false`、`EXPOSE_API_DOCS=false`（/docs、/redoc、/openapi.json 回 404）。
- **安全設定（2026-11 安全審計）**：`TRUSTED_PROXY_HOPS`（限速取 X-Forwarded-For 從右邊數第 N 段；0 = 最左段，可偽造）、
  `ADMIN_AUTH_FAIL_LIMIT`（管理 token 10 分鐘內同一用戶端 IP、同一代理段各最多錯 10 次，全站合計 100 次；獨立計數器，不會被公開端點的流量洗掉；某個代理段錯滿 10 次後，從那段來的請求連正確 token 也回 429、不比對，其他來源不受影響；全站桶滿了不擋正確 token）、`AI_SAFE_REQUIRES_FACTCHECK`（第 9 節 ④）。
  分享網址只用 `PUBLIC_BASE_URL`，沒設時退用請求本身的網址、不採用 X-Forwarded-Host。前端安全標頭在 `code/frontend/vercel.json`
  （CSP 以雜湊允許 index.html 的主題 script；改那段 script 要更新雜湊，`src/lib/vercelHeaders.test.js` 會擋）。
- **Threads 機器人在雲端執行**（`THREADS_MODE=live`、每 30 秒檢查；狀態在 Supabase，見第 11 節）。Render 免費主機靠
  Supabase pg_cron 每 5 分鐘叫醒（`scripts/supabase_keepalive.py`），不再依賴 GitHub Actions keepalive 的時間。
- 只有 `code/backend` 底下的變更會觸發 Render 自動部署（`rootDir`）。
- **知識庫規模**：`/api/knowledge`、`/stats`、`/hot` 由 store 在資料庫裡篩選、計數與分頁（`list_verified`、`verified_counts`、
  `get_verified_by_ids`），不要改回 `get_all_records()` 整表載入。語意比對的向量索引：完整精度的 HNSW 索引約多 150 MB，
  會超過免費方案 500 MB 的 90% 護欄，所以用半精度（halfvec）、只收已證實列的索引（`ix_knowledge_base_vector_hnsw`），
  2026-11-08 已在正式資料庫建好（322 → 370 MB；`scripts/create_vector_index.py`，建時不平行、64 MB，平行建會要不到共享記憶體）。
  `pg_store` 啟動時偵測到可用的索引才改用索引的排序式（`distance_sql`），相似度仍用完整精度算；所以建好或拿掉索引後都要重新部署一次。
  抽樣 80 筆查詢，索引和全表掃描找到的最近已證實列全部相同。2026-11-10 部署後 PF-7 未證實列 p50 5.81 → 2.14 秒，通過（DEF-11 修復）。
- Render 出問題時的退路：負責人電腦 + cloudflared tunnel，見 `docs/rebuild/runbook_tunnel.md` 與雲端 runbook 的 C2。

---

*提醒：改完任何東西，回來更新本檔對應段落（特別是第 2、6、8、9、12 段）。*
