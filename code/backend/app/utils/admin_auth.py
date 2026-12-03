"""
管理端點授權（spec §5.6、§5.7；測試 FN-9）。

- 標頭 X-Admin-Token 與 settings.ADMIN_TOKEN 以 hmac.compare_digest 比對（固定時間）。
- ADMIN_TOKEN 為空字串 → 403 {"code": "admin_disabled"}（避免忘記設定而全開）。
- 缺少或錯誤 → 401 {"code": "unauthorized"}；10 分鐘內同一用戶端 IP、同一代理段各錯超過 ADMIN_AUTH_FAIL_LIMIT 次，
  或全站合計錯超過 ×10 次 → 429（見 _record_failure）。
- token 本體不寫進 log、也不出現在回應。

用法：Depends(require_admin)（router 層或單一端點）。錯誤格式 {detail, code} 由 main.py
註冊的 admin_auth_error_handler 輸出；AdminAuthError 繼承 HTTPException，未註冊時仍回正確狀態碼。
"""
import hmac
import logging
from typing import Optional

from fastapi import Header, HTTPException, Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.utils.rate_limit import SlidingWindowLimiter, client_ip, forwarded_chain, normalize_ip

logger = logging.getLogger(__name__)

MSG_UNAUTHORIZED = "需要管理權限：請在 X-Admin-Token 標頭提供正確的管理 token。"
MSG_ADMIN_DISABLED = "管理功能未啟用：伺服器未設定 ADMIN_TOKEN。"
MSG_TOO_MANY_FAILURES = "管理 token 錯誤次數太多，請 {n} 秒後再試。"
FAIL_WINDOW_SECONDS = 600.0
MIN_RECOMMENDED_TOKEN_LEN = 32     # scripts/ensure_admin_token.py 產生的是 32 個十六進位字元


class AdminAuthError(HTTPException):
    def __init__(self, status_code: int, detail: str, code: str):
        super().__init__(status_code=status_code, detail=detail)
        self.code = code


def require_admin(request: Request, x_admin_token: Optional[str] = Header(default=None)) -> None:
    check_admin_token(x_admin_token, request)


def check_admin_token(x_admin_token: Optional[str], request: Optional[Request] = None) -> None:
    """
    驗證管理 token（安全審計 V-05：原本可以無限猜）。
    - 這個代理段（用戶端改不到的那段 IP）10 分鐘內已錯滿 → 直接 429，連 token 都不比對。
    - 錯誤時記一次失敗；超過 _record_failure 的任一上限 → 429。
    - 全站桶滿了不擋正確 token：不讓攻擊者癱瘓管理功能。
    """
    expected = (settings.ADMIN_TOKEN or "").strip()
    if not expected:
        raise AdminAuthError(403, MSG_ADMIN_DISABLED, "admin_disabled")
    limit = int(getattr(settings, "ADMIN_AUTH_FAIL_LIMIT", 0) or 0)
    if limit > 0 and request is not None:
        # 第三輪驗收：被鎖住的來源若照樣比對，攻擊者看 200／429 就知道猜對沒，鎖定形同虛設。
        # 所以「代理段」（用戶端改不到的那段）已鎖 → 直接 429、不比對。全站桶鎖了照常比對，
        # 避免攻擊者把整個管理功能癱瘓；client 桶可偽造（能拿來鎖別人），也不在這裡擋。
        wait = _FAIL_LIMITER.peek(f"edge:{_edge_ip(request)}", [(limit, FAIL_WINDOW_SECONDS)])
        if wait:
            raise AdminAuthError(429, MSG_TOO_MANY_FAILURES.format(n=wait), "rate_limited")
    provided = (x_admin_token or "").strip()
    if provided and hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        return
    if limit > 0 and request is not None:
        wait = _record_failure(request, limit)
        if wait:
            logger.warning("admin auth: too many failures, locked for %ss", wait)
            raise AdminAuthError(429, MSG_TOO_MANY_FAILURES.format(n=wait), "rate_limited")
    raise AdminAuthError(401, MSG_UNAUTHORIZED, "unauthorized")


# 管理失敗專用的計數器，不和公開端點的限速共用（安全審計 V-05 第二輪驗收）：
# 共用的 limiter 在 key 塞滿時會整個清空，攻擊者打公開端點、每次換 IP 就能把失敗紀錄洗掉。
# - _FAIL_LIMITER：client／edge 兩種桶；就算被塞滿清空，總量仍由 _TOTAL_LIMITER 守住
# - _TOTAL_LIMITER：只有一個 key（全站共用），永遠到不了 max_keys，不會被清空
# 載入時就建好（第三輪驗收：延遲建立時兩個執行緒同時進來會各建一份）。
_FAIL_LIMITER = SlidingWindowLimiter()
_TOTAL_LIMITER = SlidingWindowLimiter(max_keys=4)


def reset_failure_counters() -> None:
    """測試用：清掉管理失敗紀錄。"""
    _FAIL_LIMITER.reset()
    _TOTAL_LIMITER.reset()


def _edge_ip(request: Request) -> str:
    """X-Forwarded-For 最右段（沒有就是連線來源），正規化成 IP（IPv6 以 /64）：用戶端改不到的那段。"""
    chain = forwarded_chain(request)
    return normalize_ip(chain[-1] if chain else (request.client.host if request.client else ""))


def _record_failure(request: Request, limit: int) -> int:
    """
    記一次失敗並回傳要等幾秒（0 = 還沒超過）。三個桶都要計：
    - client：client_ip（受 TRUSTED_PROXY_HOPS 影響；預設取最左段，可偽造）
    - edge：X-Forwarded-For 最右段（沒有就是連線來源），正規化成 IP（IPv6 以 /64 歸桶）：用戶端改不到
    - total：全站共用一桶（limit × 10），獨立計數器、不會被清空：就算以上都被繞過，10 分鐘內總猜測次數仍有上限
    正確的 token 不經過這裡，所以全站桶滿了也不會把管理者鎖在外面。
    """
    window = [(limit, FAIL_WINDOW_SECONDS)]
    waits = (
        _FAIL_LIMITER.check(f"client:{client_ip(request)}", window),
        _FAIL_LIMITER.check(f"edge:{_edge_ip(request)}", window),
        _TOTAL_LIMITER.check("all", [(limit * 10, FAIL_WINDOW_SECONDS)]),
    )
    return max(waits)


def warn_if_admin_token_weak() -> None:
    """啟動時檢查：ADMIN_TOKEN 太短只記警告（不擋：正式站與 GitHub secret 要一起換，見 CLAUDE.md 第 2 節）。"""
    token = (settings.ADMIN_TOKEN or "").strip()
    if token and len(token) < MIN_RECOMMENDED_TOKEN_LEN:
        logger.warning("ADMIN_TOKEN is shorter than %d characters; regenerate it with scripts/ensure_admin_token.py",
                       MIN_RECOMMENDED_TOKEN_LEN)


async def admin_auth_error_handler(request: Request, exc: AdminAuthError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code})
