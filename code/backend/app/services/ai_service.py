"""
AI 分析服務 — 支援 myai168 與 CGU AIR Gateway。

多引擎設計（最優效率 + 韌性）：
- myai168 Claude（/anthropic/v1/messages）：擅長細緻的假訊息/詐騙判斷
- myai168 OpenAI（/openai/v1/responses）：快、省點數
- CGU AIR Gateway（/cgullmapi/v1/responses）：OpenAI 相容新增選項，不取代原方案

其他能力：
- 圖片查證：Claude / OpenAI-compatible 視覺（OCR + 判讀，依模型支援度）
- Embedding：CGU AIR /embeddings（失敗回空陣列，向量層自動停用）
"""
import base64
import json
import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Tuple

import requests

from app.config import settings
from app.services import model_breaker

logger = logging.getLogger(__name__)

# spec §9 可靠性：一次分析（含 provider fallback 鏈）總時長上限 = AI_TIMEOUT_SECONDS。
# requests 的 timeout 只是「連線／單次讀取閒置」上限，不是整體請求時間，
# 因此 _run_analysis 另設 wall-clock 期限：每次呼叫的 timeout 取「剩餘時間」，
# 期限到就不再嘗試下一個 provider。AIService 單例會被多個 to_thread 同時使用，
# 期限存在 thread-local 以免互相覆寫。
_deadline_local = threading.local()


def _request_timeout(limit: Optional[float] = None) -> Tuple[float, float]:
    """
    目前這個執行緒的單次請求 timeout（連線, 讀取）秒數。
    讀取不超過 limit（預設 AI_TIMEOUT_SECONDS）與剩餘預算；連線另外不超過 AI_CONNECT_TIMEOUT_SECONDS，
    學校主機連不上時不會把整段預算耗在連線上。
    """
    read = float(settings.AI_TIMEOUT_SECONDS if limit is None else limit)
    deadline = getattr(_deadline_local, "deadline", None)
    if deadline is not None:
        read = max(1.0, min(read, deadline - time.monotonic()))
    return min(float(settings.AI_CONNECT_TIMEOUT_SECONDS), read), read


def _budget_left() -> bool:
    deadline = getattr(_deadline_local, "deadline", None)
    return deadline is None or time.monotonic() < deadline


def _post_ai(url: str, headers: Dict[str, str], body: Dict[str, Any]) -> requests.Response:
    """
    判讀呼叫的 POST。連線階段逾時（ConnectTimeout）換新連線重試 AI_CONNECT_RETRIES 次：
    請求還沒送到閘道，不會多扣額度。讀取逾時與其他錯誤照原樣往外丟（斷路器與備援模型由呼叫端處理）。
    """
    attempts = 1 + max(int(settings.AI_CONNECT_RETRIES), 0)
    for attempt in range(attempts):
        try:
            return requests.post(url, headers=headers, json=body, timeout=_request_timeout())
        except requests.exceptions.ConnectTimeout:
            if attempt + 1 >= attempts or not _budget_left():
                raise
            print("[AI] 判讀連線逾時，換新連線重試", flush=True)
    raise AssertionError("unreachable")


def _current_date_preamble() -> str:
    """每次呼叫動態產生（台北 UTC+8）：模型沒有網路搜尋、不知道今天日期，會把近期真新聞當成捏造（2026-12 巴菲特事件）。"""
    today = datetime.now(timezone.utc) + timedelta(hours=8)
    return (
        f"【今天日期】今天是 {today.year}年{today.month}月{today.day}日（台北）。"
        "你的訓練資料有截止日，今天之後或你不知道的事件，不能因為「我沒聽過」就判為假；"
        "不要自己用出生年份算年齡當作造假證據；"
        "名人逝世、事故、選舉結果、政策發布等「近期事件報導」，若寫法平實、具名機構或媒體出處、沒有其他不實跡象，"
        "而你沒有查核來源可引用時，一律判 UNVERIFIABLE，不可判 MISINFO。\n\n"
    )


# V4.1 System Prompt（嚴格版本）
SYSTEM_PROMPT_V41 = """

# Task (任務說明)
請依序執行以下步驟進行分析，並嚴格遵守「網址權威性大於內容可信度」的原則。

# Critical Priority Logic (最高優先級判斷法則 - 必讀)
在分析任何文字內容之前，必須先對「網址 (URL)」執行**一票否決**判定：

1. **網址的一票否決權 (The URL Kill Switch)**：
   - **規則**：如果網址屬於 **免洗/高風險網域** (如 .cc, .top, .xyz, IP位址) 或 **低成本架站平台** (如 Google Sites, Wix)，但內容宣稱是「知名企業」或「官方機構」。
   - **判定**：**直接判定為高風險 (`is_risk: true`, `risk_type: "SCAM"`)，信心分數 0.95。**
   - **理由**：真實的名人與大企業絕不會使用這類網址。

# Analysis Steps (執行步驟)
1. **意圖與類型識別**：
   - 判斷內容意圖：是騙取金錢個資 (Scam)？還是製造恐慌/誤導大眾 (Misinformation)？

2. **雙重事實查核 (可使用 web_search 工具)**：
   - **Phase A: 詐騙查核** (針對金錢/連結)：搜尋網域信譽、官方網址比對。
   - **Phase B: 假訊息查核** (針對健康/政治/舊聞)：
     - **務必優先參考**：台灣事實查核中心 (TFC)、MyGoPen、Cofacts、CNA中央社。
     - 檢查是否為「舊聞重炒」或「偽科學謠言」。
   - **來源規則 (FR-19)**：`sources` 只能列出**已對這則訊息做出判定**的查核機構或媒體查核報導（TFC、MyGoPen、Cofacts 有回覆的文章、政府機關公告、主流媒體的查核報導）。找不到這類來源就回 `sources: []`，不要列出求證平台上尚未回覆的貼文、一般新聞或社群貼文，不要猜測或編造網址。

3. **短影音邏輯 (若來源為 TikTok/Reels)**：
   - 檢查語音是否誘導「點擊主頁連結 (Link in Bio)」(詐騙特徵)。
   - 檢查是否使用機器人語音傳播農場文 (假訊息特徵)。

4. **標準化摘要**：去除雜訊，保留人名、關鍵字、宣稱的後果 (如：帳戶凍結、會致癌)。

# Calibration (判定校準 - 避免把真的內容判成假，也不放過謠言與詐騙)
- **判 MISINFO 要有具體的不實跡象**：與公認事實或官方說明矛盾、偽科學或神奇療效、陰謀論、誇大聳動的因果宣稱、
  舊照片／舊影片配上新說法、捏造的名人語錄或公文、催促「趕快轉傳」。
- **新聞報導、具名機關公告、活動資訊、一般生活與衛教建議**：寫法平實、出處清楚（媒體名稱、新聞連結或具名機關），
  又沒有上述跡象，但你無法確認內容時，判 `UNVERIFIABLE`（無法查證）：`is_risk` 填 false，`category` 填 `Unverifiable`，
  並在 `explanation` 說明查不到什麼、建議到哪裡查證（官方網站、查核機構）。不要只因為你不知道這件事就判 MISINFO，
  也不要在無法確認時判 SAFE。
- 上一條**不適用於**：沒頭沒尾的轉傳片段、對照片或影片的說明（「這張照片是…」「…的影片」）、驚人數據、政治人物言論、
  帶有情緒或攻擊性的評論。這些是謠言最常見的形式，仍依內容判斷，有疑點就判 MISINFO。
- **判 SAFE 要有把握**：公認的常識與衛教、可以確認的官方資訊、沒有任何可查證宣稱的閒聊或個人分享。
- **詐騙開場白要判 SCAM**（即使還沒出現金錢或連結）：冒充名人或機構的「唯一官方帳號／官方 LINE」、陌生人主動自我介紹或聊感情、
  不具名的貸款、撥款或帳戶通知、要求代辦門號、預付卡、電話卡、銀行帳戶或提供證件、海外創業補助或「免證明、免還款」的
  貸款與補助、附短網址或不明連結的欠費／包裹／帳戶異常通知。
- **具名機關的正式通知不等於詐騙**：政府機關、公用事業具名發出的公告或宣導，沒有可疑網址、沒有要求點連結輸入個資或帳密、
  沒有要求匯款、操作 ATM 或加 LINE 好友時，不要只因為「是通知」判 SCAM。

# Category List (分類清單 - 請嚴格遵守)
[詐騙類 - SCAM]
- `Investment`: 投資詐騙 (飆股、假老師)
- `Phishing`: 釣魚連結 (假銀行、假物流)
- `Impersonation`: 假冒親友/公務員/名人
- `E-Commerce`: 網購/解除分期
- `Job`: 求職詐騙
- `Romance`: 愛情詐騙

[假訊息類 - MISINFO]
- `Health_Rumor`: 健康/食安謠言 (偽科學、假養生)
- `Political_Rumor`: 政治/政策謠言 (陰謀論)
- `Content_Farm`: 內容農場/標題黨 (誇大不實)
- `Old_News`: 舊聞重炒 (過期資訊誤導)
- `Urban_Legend`: 都市傳說

[其他]
- `Safe`: 安全且正確的資訊 (官方公告)
- `Irrelevant`: 無關內容 (自拍、閒聊)
- `Unverifiable`: 無法查證 (查不到可靠資料，也沒有明顯不實或詐騙跡象)

# Output Format (輸出格式)
你 **必須且只能** 回傳一個標準的 JSON 物件。不要使用 Markdown，不要加任何說明文字。

JSON 結構如下：
{
  "is_risk": (Boolean, 只要是詐騙 OR 假訊息，都填 true；無法查證填 false),
  "risk_type": (String, 詐騙填 "SCAM", 假訊息填 "MISINFO", 安全填 "SAFE", 無法查證填 "UNVERIFIABLE"),
  "category": (String, 必須從上面的分類清單中選擇),
  "confidence_score": (Float, 0.0-1.0 代表信心程度),
  "summary": (String, 用於向量資料庫的高品質摘要),
  "explanation": (String, 白話解釋。若是假訊息，請指出「正確事實」是什麼),
  "sources": [
    {"title": (String, 來源標題), "url": (String, 只能引用實際查核到的真實 URL，嚴禁編造；無可靠來源則留空 [])}
  ]
}
"""


FALLBACK_EXPLANATION = "AI 服務暫時無法使用（額度用盡或連線問題），請稍後再試。"


_UPSTREAM_STATUS_RE = re.compile(r"\b(402|429|503)\b")


def _classify_upstream_error(err_msg: str) -> Tuple[Optional[int], str]:
    """由上游錯誤原文萃取機器可讀的錯誤類別（不含原文，不給使用者看）。

    回傳 (upstream_status, error_kind)：
      - 429 / 503 / RESOURCE_EXHAUSTED / UNAVAILABLE -> "ratelimit"
      - 402（insufficient_credits，額度用盡）          -> "quota"
      - 其他                                           -> "error"
    news_fetcher 依 error_kind 決定是否中止批次重試，避免每筆都打一輪 fallback 鏈燒點數。
    """
    msg = str(err_msg or "")
    m = _UPSTREAM_STATUS_RE.search(msg)
    status = int(m.group(1)) if m else None
    if status in (429, 503) or "RESOURCE_EXHAUSTED" in msg or "UNAVAILABLE" in msg:
        return status, "ratelimit"
    if status == 402 or "insufficient_credits" in msg:
        return status, "quota"
    return status, "error"


def _is_model_missing(exc: requests.exceptions.HTTPError) -> bool:
    """閘道回「模型不存在」：HTTP 404，或錯誤內容帶 model_not_found。"""
    resp = getattr(exc, "response", None)
    return getattr(resp, "status_code", None) == 404 or "model_not_found" in (getattr(resp, "text", "") or "")


def gateway_models(timeout: float = 15.0) -> Optional[List[str]]:
    """
    CGU 閘道目前提供的模型 id（GET {CGU_BASE_URL}/models，不花額度）；沒有金鑰或讀不到回 None。
    查核結論同步每次執行都用它確認 CGU_MODEL 還在（模型下架時 workflow 會失敗並寄信）。
    """
    key = (settings.CGU_API_KEY or "").strip()
    base = (settings.CGU_BASE_URL or "").rstrip("/")
    if not key or not base:
        return None
    try:
        r = requests.get(f"{base}/models", headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        items = data.get("data") if isinstance(data, dict) else data
        return sorted(str(m.get("id") if isinstance(m, dict) else m) for m in (items or []))
    except Exception as exc:
        logger.warning("CGU model list lookup failed: %s", type(exc).__name__)
        return None


def _default_fallback_result(err_msg: str) -> Dict[str, Any]:
    """API 失敗時回傳的結構化結果（不拋錯，方便前端顯示）。

    summary 前綴「AI 分析暫時無法使用」為契約（verdict.is_fallback 與前端辨識），勿改。
    上游錯誤原文只寫 logging，不回給使用者（spec §5.5）；
    error_kind / upstream_status 為內部機器可讀欄位（前端不顯示），供批次重試判斷限流/額度。
    """
    logger.warning("[AI] fallback result returned: %s", err_msg)
    upstream_status, error_kind = _classify_upstream_error(err_msg)
    return {
        "is_risk": False,
        "risk_type": "SAFE",
        "category": "Irrelevant",
        "confidence_score": 0.0,
        "summary": "AI 分析暫時無法使用",
        "explanation": FALLBACK_EXPLANATION,
        "sources": [],
        "ai_unavailable": True,
        "error_kind": error_kind,
        "upstream_status": upstream_status,
    }


class AIService:
    """多引擎 AI 分析服務（myai168 OpenAI/Claude + CGU AIR Gateway）。"""

    def __init__(self):
        self.myai_key = (settings.MYAI_API_KEY or "").strip()   # myai168 共用金鑰
        self.cgu_key = (settings.CGU_API_KEY or "").strip()     # CGU AIR Gateway 金鑰
        self.claude_base = (settings.CLAUDE_RELAY_URL or "").rstrip("/")
        self.openai_base = (settings.OPENAI_RELAY_URL or "").rstrip("/")
        self.cgu_base = (settings.CGU_BASE_URL or "").rstrip("/")
        self.claude_model = settings.CLAUDE_MODEL or "claude-opus-4-8"
        self.openai_model = settings.OPENAI_MODEL or "gpt-5"
        self.cgu_model = settings.CGU_MODEL or "gpt-5.6-luna"
        self.cgu_fallback_model = (settings.CGU_FALLBACK_MODEL or "").strip()

        self.provider_available = {
            "openai": bool(self.myai_key and self.openai_base),
            "claude": bool(self.myai_key and self.claude_base),
            "cgu": bool(self.cgu_key and self.cgu_base),
        }
        self._available = any(self.provider_available.values())

        primary = (settings.AI_PROVIDER or "openai").lower()
        if primary not in ("openai", "claude", "cgu"):
            primary = "openai"
        # 主引擎優先，其他可用 provider 自動備援；不移除原本 myai168 方案。
        fallback_order = {
            "cgu": ["cgu", "openai", "claude"],
            "openai": ["openai", "claude", "cgu"],
            "claude": ["claude", "openai", "cgu"],
        }
        self.providers = [p for p in fallback_order[primary] if self.provider_available.get(p)]

        if not self._available:
            print("[AI] 未設定可用 AI provider 金鑰 / BASE_URL，AI 分析將回傳 fallback 結果")

    @property
    def available(self) -> bool:
        """是否至少有一個 provider 設定完整（不呼叫付費 API；/health 的 ai_available 用）。"""
        return bool(self._available and self.providers)

    # ── 共用解析工具 ─────────────────────────────────────────────
    @staticmethod
    def _parse_json_loose(text: str) -> Dict[str, Any]:
        """穩健解析 JSON：去掉 code fence，必要時擷取第一個 { 到最後一個 }。"""
        text = text.replace("```json", "").replace("```", "").strip()
        try:
            return json.loads(text)
        except Exception:
            start, end = text.find("{"), text.rfind("}")
            if start != -1 and end != -1 and end > start:
                return json.loads(text[start:end + 1])
            raise

    def _validate_result(self, result: Dict[str, Any]) -> None:
        for field in ["is_risk", "risk_type", "category", "confidence_score", "summary", "explanation", "sources"]:
            if field not in result:
                raise ValueError(f"缺少必要欄位: {field}")
        if result["risk_type"] not in ["SCAM", "MISINFO", "SAFE", "UNKNOWN", "UNVERIFIABLE"]:
            result["risk_type"] = "SAFE"
        if result["risk_type"] == "UNVERIFIABLE":
            # AI 判讀後無法確認（2026-10，票 B-43）：不算風險、分類固定。網址讀不到的 UNVERIFIABLE 不經 AI，
            # 分類是 Irrelevant；兩者在信心依據上分開（evidence.assess 的 ai_checked）
            result["is_risk"] = False
            result["category"] = "Unverifiable"

    # ── Claude 引擎 ──────────────────────────────────────────────
    def _claude_analyze(self, prompt_text: str, image: Optional[dict], use_web_search: bool) -> Dict[str, Any]:
        content: List[dict] = [{"type": "text", "text": prompt_text}]
        if image:
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": image["mime"], "data": image["b64"]},
            })
        body: Dict[str, Any] = {
            "model": self.claude_model,
            "max_tokens": 2000,
            "messages": [{"role": "user", "content": content}],
        }
        # myai168 的 anthropic 中繼不支援 hosted 工具：web_search 帶了會 HTTP 400
        # (unsupported_tool)，故 claude 引擎一律不帶 web_search。
        # openai 引擎的 web_search 仍照常（見 _responses_analyze）。use_web_search 參數保留以維持簽名。
        _ = use_web_search
        headers = {"x-api-key": self.myai_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
        r = _post_ai(f"{self.claude_base}/messages", headers, body)
        r.raise_for_status()
        data = r.json()
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        if not text.strip():
            raise ValueError("Claude 回傳無內容")
        result = self._parse_json_loose(text)
        self._validate_result(result)
        cites = self._claude_citations(data)
        if cites:
            result["sources"] = cites
        result["model"] = self.claude_model
        usage = self._usage_of(data)
        if usage:
            result["usage"] = usage
        return result

    @staticmethod
    def _usage_of(data: dict) -> Optional[Dict[str, int]]:
        """回應的 token 用量（Responses: input/output_tokens；Messages 同名）。只供 log 估算成本。"""
        usage = (data or {}).get("usage") if isinstance(data, dict) else None
        if not isinstance(usage, dict):
            return None
        try:
            tin = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
            tout = int(usage.get("output_tokens") or usage.get("completion_tokens") or 0)
        except (TypeError, ValueError):
            return None
        if not tin and not tout:
            return None
        return {"input_tokens": tin, "output_tokens": tout}

    @staticmethod
    def _claude_citations(data: dict) -> List[Dict[str, str]]:
        sources, seen = [], set()
        for b in data.get("content", []) or []:
            if b.get("type") != "text":
                continue
            for c in b.get("citations", []) or []:
                u = c.get("url")
                if u and u not in seen:
                    seen.add(u)
                    sources.append({"title": c.get("title") or u, "url": u})
        return sources[:5]

    # ── OpenAI-compatible Responses 引擎 ─────────────────────────
    def _responses_analyze(
        self,
        provider_name: str,
        base_url: str,
        api_key: str,
        model: str,
        reasoning_effort: str,
        prompt_text: str,
        image: Optional[dict],
        use_web_search: bool,
    ) -> Dict[str, Any]:
        if image:
            input_payload: Any = [{
                "role": "user",
                "content": [
                    {"type": "input_text", "text": prompt_text},
                    {"type": "input_image", "image_url": f"data:{image['mime']};base64,{image['b64']}"},
                ],
            }]
        else:
            input_payload = prompt_text
        body: Dict[str, Any] = {
            "model": model,
            "input": input_payload,
            "max_output_tokens": 2000,
        }
        # gpt-5 推理強度：low/minimal 大幅加速並省點數（分類任務足夠）
        effort = (reasoning_effort or "").strip()
        if effort:
            body["reasoning"] = {"effort": effort}
        # gpt-5 的 minimal 推理模式不支援 web_search 工具(帶了會 HTTP 400)。
        # minimal 本就是省點數模式，跳過搜尋讓此 provider 維持可用，
        # 不必 fallback 到貴 10 倍的 claude。
        if use_web_search and effort != "minimal":
            body["tools"] = [{"type": "web_search"}]
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        r = _post_ai(f"{base_url}/responses", headers, body)
        r.raise_for_status()
        data = r.json()
        text = self._openai_output_text(data)
        if not text.strip():
            raise ValueError(f"{provider_name} 回傳無內容")
        result = self._parse_json_loose(text)
        self._validate_result(result)
        cites = self._openai_citations(data)
        if cites:
            result["sources"] = cites
        result["model"] = model
        usage = self._usage_of(data)
        if usage:
            result["usage"] = usage
        return result

    # ── myai168 OpenAI 引擎 ─────────────────────────────────────
    def _openai_analyze(self, prompt_text: str, image: Optional[dict], use_web_search: bool) -> Dict[str, Any]:
        return self._responses_analyze(
            provider_name="OpenAI",
            base_url=self.openai_base,
            api_key=self.myai_key,
            model=self.openai_model,
            reasoning_effort=settings.OPENAI_REASONING_EFFORT,
            prompt_text=prompt_text,
            image=image,
            use_web_search=use_web_search,
        )

    # ── CGU AIR Gateway 引擎（OpenAI 相容 Responses API）────────
    def _cgu_analyze(self, prompt_text: str, image: Optional[dict], use_web_search: bool) -> Dict[str, Any]:
        """
        主模型 CGU_MODEL；閘道回「模型不存在」（HTTP 404 model_not_found）時改用 CGU_FALLBACK_MODEL 再試一次。
        閘道會不預告下架模型（2026-09-30 gpt-5.4-mini），沒有這一步整個網站的 AI 判讀都會變成 fallback。
        其他錯誤（金鑰、額度、限流）換模型也沒用，照原樣往外丟。
        """
        def call(model: str) -> Dict[str, Any]:
            return self._responses_analyze(
                provider_name="CGU",
                base_url=self.cgu_base,
                api_key=self.cgu_key,
                model=model,
                reasoning_effort=settings.CGU_REASONING_EFFORT,
                prompt_text=prompt_text,
                image=image,
                use_web_search=use_web_search,
            )

        # 模型順序：主模型、備援。滿載（逾時、429、502／503）太多次的模型先跳過（斷路器），其餘錯誤照原樣往外丟。
        models = [self.cgu_model]
        if self.cgu_fallback_model and self.cgu_fallback_model != self.cgu_model:
            models.append(self.cgu_fallback_model)
        candidates = [m for m in models if model_breaker.allow_request(m)] or models[:1]

        last_exc: Optional[BaseException] = None
        for idx, model in enumerate(candidates):
            if idx > 0 and not self._budget_left():
                break
            try:
                result = call(model)
                model_breaker.record_success(model)
                return result
            except requests.exceptions.HTTPError as exc:
                last_exc = exc
                if _is_model_missing(exc):
                    logger.warning("[AI] cgu model %s unavailable on the gateway", model)
                elif model_breaker.is_overload(exc):
                    model_breaker.record_failure(model, f"HTTP {getattr(exc.response, 'status_code', '?')}")
                    logger.warning("[AI] cgu model %s overloaded (HTTP %s)", model, getattr(exc.response, "status_code", "?"))
                else:
                    raise
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
                last_exc = exc
                model_breaker.record_failure(model, type(exc).__name__)
                logger.warning("[AI] cgu model %s %s", model, type(exc).__name__)
        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _openai_output_text(data: dict) -> str:
        parts = []
        for item in data.get("output", []) or []:
            if item.get("type") == "message":
                for c in item.get("content", []) or []:
                    if c.get("type") == "output_text":
                        parts.append(c.get("text", "") or "")
        return "".join(parts)

    @staticmethod
    def _openai_citations(data: dict) -> List[Dict[str, str]]:
        sources, seen = [], set()
        for item in data.get("output", []) or []:
            if item.get("type") != "message":
                continue
            for c in item.get("content", []) or []:
                for ann in c.get("annotations", []) or []:
                    if ann.get("type") == "url_citation":
                        u = ann.get("url")
                        if u and u not in seen:
                            seen.add(u)
                            sources.append({"title": ann.get("title") or u, "url": u})
        return sources[:5]

    # ── 引擎排程：主→備援，最後無工具再試一次 ───────────────────
    def _run_analysis(self, prompt_text: str, image: Optional[dict] = None, use_web_search: bool = True) -> Dict[str, Any]:
        """整條 fallback 鏈共用 AI_TIMEOUT_SECONDS 的 wall-clock 預算（spec §9）。"""
        _deadline_local.deadline = time.monotonic() + float(settings.AI_TIMEOUT_SECONDS)
        try:
            return self._run_analysis_chain(prompt_text, image, use_web_search)
        finally:
            _deadline_local.deadline = None

    @staticmethod
    def _budget_left() -> bool:
        return _budget_left()

    def _run_analysis_chain(self, prompt_text: str, image: Optional[dict], use_web_search: bool) -> Dict[str, Any]:
        last_err = ""
        last_label = None
        for prov in self.providers:
            if not self._budget_left():
                last_err = last_err or "AI 分析逾時"
                print(f"[AI] 超過 AI_TIMEOUT_SECONDS 總預算，略過 {prov}")
                break
            try:
                fn = {
                    "claude": self._claude_analyze,
                    "openai": self._openai_analyze,
                    "cgu": self._cgu_analyze,
                }[prov]
                result = fn(prompt_text, image, use_web_search)
                result["provider"] = prov  # 實際回應的 provider（fallback 時不是 providers[0]）
                _AI_STATUS.update(ok=True, checked_at=_utc_now_iso(), error=None)
                return result
            except requests.exceptions.HTTPError as e:
                last_err = f"{prov} HTTP {getattr(e.response,'status_code','?')}: {(getattr(e.response,'text','') or '')[:160]}"
                last_label = _embed_error_label(e)
                print(f"[AI] {last_err}")
            except Exception as e:
                last_err = f"{prov}: {e}"
                last_label = _embed_error_label(e)
                print(f"[AI] {last_err}")
        # 最後手段：主引擎關閉 web_search 再試（避免搜尋雜訊導致 JSON 解析失敗）
        if use_web_search and self.providers and self._budget_left():
            prov = self.providers[0]
            try:
                fn = {
                    "claude": self._claude_analyze,
                    "openai": self._openai_analyze,
                    "cgu": self._cgu_analyze,
                }[prov]
                result = fn(prompt_text, image, False)
                result["provider"] = prov
                _AI_STATUS.update(ok=True, checked_at=_utc_now_iso(), error=None)
                return result
            except Exception as e:
                last_err = f"{prov}(no-search): {e}"
                last_label = _embed_error_label(e)
        _AI_STATUS.update(ok=False, checked_at=_utc_now_iso(), error=last_label or "unavailable")
        return _default_fallback_result(last_err or "所有 AI 供應商皆失敗")

    # ── 對外：文字 / URL 分析 ────────────────────────────────────
    def analyze_content(self, content: str, url: Optional[str] = None,
                        context: Optional[Dict[str, Any]] = None,
                        use_web_search: Optional[bool] = None) -> Dict[str, Any]:
        if not self._available:
            return _default_fallback_result("未設定可用 AI provider 金鑰或中繼網址")
        # use_web_search=None → 依設定（USE_WEB_SEARCH）。web_search 每次貴 3~7 倍。
        if use_web_search is None:
            use_web_search = settings.USE_WEB_SEARCH
        prompt = self._build_prompt(content, url, context)
        full_prompt = f"{_current_date_preamble()}{SYSTEM_PROMPT_V41}\n\n---\n\n{prompt}"
        return self._run_analysis(full_prompt, image=None, use_web_search=use_web_search)

    def _build_prompt(self, content: str, url: Optional[str] = None, context: Optional[Dict[str, Any]] = None) -> str:
        parts = []
        # 呼叫端可依情境補充判定指示（如 news_fetcher：判定對象是主張而非報導本身）
        if context and context.get("extra_instructions"):
            parts.append(f"【本次任務補充指示】\n{context['extra_instructions']}\n")
        if url:
            parts.append(f"【來源網址】\n{url}\n")
        parts.append(f"【待分析內容】\n{content}\n")
        if context and context.get("similar_news"):
            parts.append("【網路事實查核與相關報導參考】")
            parts.append("以下為系統擷取的相關報導，如為假訊息請將查核文章的標題與網址放入 sources：\n")
            for news in context["similar_news"]:
                parts.append(f"- 標題：{news.get('title', '無標題')} ({news.get('date', '未知日期')})")
                parts.append(f"  網址：{news.get('url', '')}")
                if news.get("content"):
                    parts.append(f"  摘要：{news.get('content', '')[:150]}...")
            parts.append("")
        parts.append("請根據上述內容進行分析，並只回傳標準 JSON 格式。")
        return "\n".join(parts)

    # ── 對外：圖片分析（視覺 / OCR）──────────────────────────────
    def analyze_image(self, image_path: str, url: Optional[str] = None) -> Dict[str, Any]:
        if not self._available:
            return _default_fallback_result("未啟用 AI 服務，無法進行圖片分析")
        try:
            with open(image_path, "rb") as f:
                b64 = base64.standard_b64encode(f.read()).decode()
            mime = "image/png"
            low = image_path.lower()
            if low.endswith((".jpg", ".jpeg")):
                mime = "image/jpeg"
            elif low.endswith(".webp"):
                mime = "image/webp"
            elif low.endswith(".gif"):
                mime = "image/gif"
        except Exception as e:
            return _default_fallback_result(f"無法讀取圖片: {e}")

        instr = (
            "請分析這張圖片的內容，若圖片中有文字請先 OCR 再判斷。"
            "只回傳標準 JSON（is_risk, risk_type, category, confidence_score, summary, explanation, sources）。"
        )
        if url:
            instr += f"\n來源網址: {url}"
        full_prompt = f"{_current_date_preamble()}{SYSTEM_PROMPT_V41}\n\n{instr}"
        # 圖片分析不開 web_search（穩定優先）
        return self._run_analysis(full_prompt, image={"b64": b64, "mime": mime}, use_web_search=False)

    # ── 對外：判讀以外的小任務（語意比對備援，票 B-48）──────
    def complete_json(
        self, prompt_text: str, max_output_tokens: int = 800,
        model: Optional[str] = None, timeout: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        送一段提示、回一個 JSON 物件；不套判讀的系統提示，也不驗判讀欄位。
        只走 CGU（AGENTS.md：學校閘道是唯一的 AI）。任何失敗都回 None，呼叫端照舊走 AI 判讀。
        model 預設判讀用的模型；本地模型 gemma 不帶 reasoning 參數。
        """
        if not (self.cgu_base and self.cgu_key):
            return None
        chosen = model or self.cgu_model
        body: Dict[str, Any] = {"model": chosen, "input": prompt_text, "max_output_tokens": max_output_tokens}
        if chosen.startswith("gpt-"):
            body["reasoning"] = {"effort": "low"}
        headers = {"Authorization": f"Bearer {self.cgu_key}", "Content-Type": "application/json"}
        # 閘道偶爾失敗（2026-11-01 每週評測有近半數不可用）：再試一次，不然這一步等於沒做
        for attempt in (1, 2):
            try:
                r = requests.post(
                    f"{self.cgu_base}/responses", headers=headers, json=body, timeout=_request_timeout(timeout),
                )
                r.raise_for_status()
                parsed = self._parse_json_loose(self._openai_output_text(r.json()))
                return parsed if isinstance(parsed, dict) else None
            except requests.exceptions.ConnectTimeout:
                # 連線就卡住（學校主機對校外偶爾不回）：請求沒送出，換新連線再試
                print(f"[AI] complete_json attempt {attempt} connect timed out")
            except requests.Timeout:
                # 已經等滿逾時了，再試只會讓使用者多等一輪
                print(f"[AI] complete_json attempt {attempt} timed out")
                return None
            except Exception as e:
                print(f"[AI] complete_json attempt {attempt} failed: {type(e).__name__}")
        return None

    # ── 對外：Embedding（CGU LLM Gateway）────────
    def generate_embedding(self, text: str) -> List[float]:
        """
        產生文字向量供 Layer 2 語義快取使用。
        CGU LLM Gateway（OpenAI 相容 /embeddings）。未設定或失敗時回傳空陣列
        （向量層自動停用）；刻意不做其他模型備援，避免不同維度向量汙染知識庫。
        每次呼叫的結果記在 _EMBED_STATUS（/health 的 embedding 欄位讀它）。
        失敗一次後 EMBED_RETRY_AFTER_SECONDS 內直接回空陣列，不再等閘道；過了再試一次，恢復後自動回到語意比對。
        文字只送前 EMBED_MAX_CHARS 字（與查核資料同步相同）：爬到的長文超過模型上限會整個被拒，還會讓所有人冷卻 5 分鐘。
        連線失敗或逾時（學校主機對校外偶爾卡住）先換新連線重試 EMBED_NETWORK_RETRIES 次；HTTP 錯誤（401／404）不重試。
        """
        global _embed_retry_at
        from app.services.factcheck_corpus import EMBED_MAX_CHARS

        base = (settings.EMBED_RELAY_URL or "").rstrip("/")
        key = (settings.EMBED_API_KEY or settings.CGU_API_KEY or "").strip()
        if base and key and time.monotonic() >= _embed_retry_at:
            timeout = (float(settings.EMBED_CONNECT_TIMEOUT_SECONDS), float(settings.EMBED_TIMEOUT_SECONDS))
            attempts = 1 + max(int(settings.EMBED_NETWORK_RETRIES), 0)
            error: Optional[Exception] = None
            for attempt in range(attempts):
                try:
                    r = requests.post(
                        f"{base}/embeddings",
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                        json={"model": settings.EMBED_MODEL, "input": str(text)[:EMBED_MAX_CHARS]},
                        timeout=timeout,
                    )
                    r.raise_for_status()
                    vector = list(r.json()["data"][0]["embedding"])
                    _EMBED_STATUS.update(ok=True, checked_at=_utc_now_iso(), error=None)
                    _embed_retry_at = 0.0
                    return vector
                except (requests.ConnectionError, requests.Timeout) as e:
                    error = e
                    if attempt + 1 < attempts:
                        print(f"[AI] embedding 連線 {type(e).__name__}，換新連線重試", flush=True)
                except Exception as e:  # HTTP 錯誤、回傳格式不對：重試也一樣
                    error = e
                    break
            _EMBED_STATUS.update(ok=False, checked_at=_utc_now_iso(), error=_embed_error_label(error))
            _embed_retry_at = time.monotonic() + settings.EMBED_RETRY_AFTER_SECONDS
            print(f"[AI] CGU embedding 失敗（向量層停用）：{error}")
        return []


# 最近一次 embedding 呼叫的結果（行程內記憶體，重啟後是 None）。2026-10-28 Render 的 EMBED_API_KEY 失效（HTTP 401），
# 語意快取與證據信心默默停用約 11 小時，/health 只看得到金鑰「有設」；所以把實際呼叫的結果也放上 /health。
_EMBED_STATUS: Dict[str, Any] = {"ok": None, "checked_at": None, "error": None}
# 最近一次 AI 判讀的結果（行程內記憶體，重啟後是 None）。2026-11-03 學校刪掉舊金鑰，判讀全失敗，
# 但 ai_available 只看金鑰有沒有設，還是 true；所以把實際呼叫的結果也放上 /health。
_AI_STATUS: Dict[str, Any] = {"ok": None, "checked_at": None, "error": None}
# 這個時間（time.monotonic）之前不呼叫 embedding；0 = 沒有在冷卻
_embed_retry_at: float = 0.0


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _embed_error_label(exc: Exception) -> str:
    """只留狀態碼或例外類別（例外訊息含網址，不放上公開的 /health）。"""
    code = getattr(getattr(exc, "response", None), "status_code", None)
    return f"HTTP {code}" if code else type(exc).__name__


def ai_call_status() -> Dict[str, Any]:
    """{ok, checked_at, error}：最近一次 AI 判讀成功與否（不發請求；error 只有狀態碼或例外類別）。"""
    return dict(_AI_STATUS)


def embedding_status() -> Dict[str, Any]:
    """
    {ok, checked_at, error}：最近一次 embedding 呼叫成功與否（不發請求）。
    沒設定網址或金鑰 → ok=False、error=not_configured；重啟後還沒呼叫過 → ok=None。
    """
    if not ((settings.EMBED_RELAY_URL or "").strip() and (settings.EMBED_API_KEY or settings.CGU_API_KEY or "").strip()):
        return {"ok": False, "checked_at": None, "error": "not_configured"}
    return dict(_EMBED_STATUS)
