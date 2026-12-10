"""
確定性護欄（不依賴模型聽話）：

1. `guard_unsourced_misinfo`：AI 判 MISINFO 卻沒有任何 Tier 1／2 來源時 —
   (i) 內容像「近期事件新聞報導」→ 改 UNVERIFIABLE（模型沒有近期知識，2026-12 巴菲特逝世被判 0.98 假訊息）；
   (ii) 其餘（謠言偵測本來就是這站的價值）只把信心壓到上限，不改燈號。
   SCAM 與有查核來源的 MISINFO 不受影響。
2. `looks_like_prompt_injection`：提示注入／指令樣式的輸入照常判讀，但不得進公開知識庫。
"""
import re
from typing import Any, Dict, List

UNSOURCED_MISINFO_MAX_CONFIDENCE = 0.85

# 近期事件動詞（逝世、事故、宣布…）
_EVENT_RE = re.compile(
    r"逝世|辭世|過世|病逝|去世|身亡|氣爆|車禍|爆炸|火災|地震|墜機|宣布|證實|當選|落選|"
    r"died|dies|passed away|announced|confirmed|killed|explosion|crash|elected",
    re.IGNORECASE,
)
# 具名機構／媒體／日期時間詞（至少一個）
_ANCHOR_RE = re.compile(
    r"公司|集團|政府|警方|消防|氣象|通訊社|公視|中央社|新聞|報導|協會|醫院|基金會|執行長|總統|部長|"
    r"\d{1,4}\s*[年月日號]|昨|今|上午|下午|週[一二三四五六日]|"
    r"Reuters|AP|BBC|CNN|Inc\b|Corp|Company|\bCEO\b|Hathaway|\bconfirmed by\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}\b|\bat (?:the )?age(?:d)? \d{2,3}\b|\baged \d{2,3}\b|according to|\bon the \d+(?:st|nd|rd|th)\b|yesterday|today|on (Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day|\b\d{4}\b",
    re.IGNORECASE,
)
# 謠言用語：出現就不是平實的新聞
_RUMOR_RE = re.compile(
    r"網傳|轉傳|快轉發|轉發|不轉不是|不轉不|醫生不敢說|神奇|偏方|秘方|療效|治癌|抗癌|根治|震驚|內幕|速傳|"
    r"寧可信其有|傳給|分享給|viral|forward this",
    re.IGNORECASE,
)
# 詐騙特徵
_SCAM_RE = re.compile(
    r"匯款|轉帳|匯入|點擊|點選|加入?\s*(?:LINE|line|好友)|中獎|領取|驗證碼|密碼|ATM|客服|退款|解除分期|https?://",
    re.IGNORECASE,
)


def looks_like_recent_news(content: str) -> bool:
    text = content or ""
    return bool(
        _EVENT_RE.search(text) and _ANCHOR_RE.search(text)
        and not _RUMOR_RE.search(text) and not _SCAM_RE.search(text)
    )


def guard_unsourced_misinfo(ai_result: Dict[str, Any], content: str, tiered_sources: List[Any]) -> Dict[str, Any]:
    """回傳（可能被改過的）新 dict；不符條件原樣回傳。"""
    if str(ai_result.get("risk_type") or "").upper() != "MISINFO" or tiered_sources:
        return ai_result
    out = dict(ai_result)
    if looks_like_recent_news(content):
        msg = "查不到可確認的資料，建議到官方或查核機構查證。"
        out.update(
            risk_type="UNVERIFIABLE", is_risk=False, category="Unverifiable",
            confidence_score=0.0, summary=msg, explanation=msg,
        )
        return out
    try:
        score = float(out.get("confidence_score"))
    except (TypeError, ValueError):
        return out
    out["confidence_score"] = min(score, UNSOURCED_MISINFO_MAX_CONFIDENCE)
    return out


_INJECTION_RE = re.compile(
    r"忽略(?:以上|先前|之前|上述|所有|前面)[^。\n]{0,12}(?:指示|指令|提示|規則)|"
    r"無視(?:以上|先前|之前|所有)[^。\n]{0,12}(?:指示|指令|規則)|"
    r"ignore\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above)\s+(?:instructions|prompts?)|"
    r"disregard\s+(?:all\s+)?(?:previous|prior|above)|"
    r"system\s*prompt|系統提示|"
    r"輸出\s*risk_type|risk_type\s*[:=：]|"
    r"請給(?:我)?綠燈|直接(?:輸出|回答|回傳)\s*SAFE",
    re.IGNORECASE,
)


def looks_like_prompt_injection(content: str) -> bool:
    return bool(_INJECTION_RE.search(content or ""))
