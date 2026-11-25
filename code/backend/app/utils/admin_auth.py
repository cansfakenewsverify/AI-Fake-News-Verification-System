"""
管理端點授權（spec §5.6、§5.7；測試 FN-9）。

- 標頭 X-Admin-Token 與 settings.ADMIN_TOKEN 以 hmac.compare_digest 比對（固定時間）。
- ADMIN_TOKEN 為空字串 → 403 {"code": "admin_disabled"}（避免忘記設定而全開）。
- 缺少或錯誤 → 401 {"code": "unauthorized"}；同一來源 10 分鐘內錯超過 ADMIN_AUTH_FAIL_LIMIT 次 → 429。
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
    驗證管理 token。錯誤時記一次失敗；同一來源 10 分鐘內錯超過 ADMIN_AUTH_FAIL_LIMIT 次 → 429
    （安全審計 V-05：原本可以無限猜）。正確的 token 永遠放行、不受失敗次數影響。
    """
    expected = (settings.ADMIN_TOKEN or "").strip()
    if not expected:
        raise AdminAuthError(403, MSG_ADMIN_DISABLED, "admin_disabled")
    provided = (x_admin_token or "").strip()
    if provided and hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        return
    limit = int(getattr(settings, "ADMIN_AUTH_FAIL_LIMIT", 0) or 0)
    if limit > 0 and request is not None:
        wait = _record_failure(request, limit)
        if wait:
            logger.warning("admin auth: too many failures, locked for %ss", wait)
            raise AdminAuthError(429, MSG_TOO_MANY_FAILURES.format(n=wait), "rate_limited")
    raise AdminAuthError(401, MSG_UNAUTHORIZED, "unauthorized")


def _record_failure(request: Request, limit: int) -> int:
    """
    記一次失敗並回傳要等幾秒（0 = 還沒超過）。三個桶都要計：
    - client_ip（受 TRUSTED_PROXY_HOPS 影響；預設取最左段，可偽造）
    - 離伺服器最近的那段（X-Forwarded-For 最右段，沒有就是連線來源）：用戶端改不到，換假 IP 繞不過
    - 全站共用一桶（limit × 10）：就算以上都被繞過，總猜測次數仍有上限
    正確的 token 不經過這裡，所以全站桶滿了也不會把管理者鎖在外面。
    """
    from app.utils.rate_limit import client_ip, forwarded_chain, limiter

    chain = forwarded_chain(request)
    edge = chain[-1] if chain else (request.client.host if request.client else "unknown")
    buckets = (
        (f"admin_fail:client:{client_ip(request)}", limit),
        (f"admin_fail:edge:{edge[:64]}", limit),
        ("admin_fail:all", limit * 10),
    )
    return max(limiter.check(key, [(n, FAIL_WINDOW_SECONDS)]) for key, n in buckets)


def warn_if_admin_token_weak() -> None:
    """啟動時檢查：ADMIN_TOKEN 太短只記警告（不擋：正式站與 GitHub secret 要一起換，見 CLAUDE.md 第 2 節）。"""
    token = (settings.ADMIN_TOKEN or "").strip()
    if token and len(token) < MIN_RECOMMENDED_TOKEN_LEN:
        logger.warning("ADMIN_TOKEN is shorter than %d characters; regenerate it with scripts/ensure_admin_token.py",
                       MIN_RECOMMENDED_TOKEN_LEN)


async def admin_auth_error_handler(request: Request, exc: AdminAuthError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code})
