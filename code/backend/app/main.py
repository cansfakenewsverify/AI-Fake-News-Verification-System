"""
FastAPI main application entry point.
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.openapi.docs import get_swagger_ui_html

from app.config import settings
from app.api import (
    analyze, admin as admin_api, feedback as feedback_api,
    trending as trending_api, knowledge as knowledge_api,
    threads as threads_api, result as result_api,
)
from app.database_sql import init_sql_db
from app.services.ai_budget import ai_budget
from app.services import model_breaker
from app.services.ai_service import AIService, ai_call_status, embedding_status
from app.services.store_factory import storage_backend
from app.utils.admin_auth import AdminAuthError, admin_auth_error_handler
from app.utils.body_limit import BodySizeLimitMiddleware, PayloadTooLarge, payload_too_large_body

APP_VERSION = "0.3.0"

# ── Logging setup ────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("app.main")


def trending_scheduler_enabled() -> bool:
    """熱門新聞排程是否會啟動：lifespan 與 /health 共用同一判斷，S3 文案才不會與實際不符。"""
    return bool(settings.ENABLE_SCHEDULER and not settings.DEMO_MODE)


# ── Lifespan handler (replaces deprecated @app.on_event) ────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize on startup, cleanup on shutdown."""
    # Startup
    if settings.use_supabase:
        # 雲端資料層：連線／建表是阻塞的網路 IO → 丟執行緒。連不上（例如 Supabase 專案被暫停）
        # 只記 log、服務照常啟動：資料庫恢復後端點自動恢復（store 第一次使用時會再確保資料表存在）。
        # 錯誤訊息經 describe_db_error 處理，不含連線字串／密碼。
        from app.database_sql import describe_db_error
        logger.info("Storage backend: supabase (Postgres + pgvector)")
        try:
            await asyncio.to_thread(init_sql_db)
        except Exception as exc:
            logger.error(
                "Supabase init failed; database endpoints will error until it is reachable: %s",
                describe_db_error(exc),
            )
    else:
        if (settings.STORAGE_BACKEND or "").strip().lower() == "supabase":
            logger.warning("STORAGE_BACKEND=supabase but SUPABASE_DB_URL is empty: using local files")
        init_sql_db()

    from app.utils.share import warn_if_public_base_url_missing
    warn_if_public_base_url_missing()
    from app.utils.admin_auth import warn_if_admin_token_weak
    warn_if_admin_token_weak()

    # 上線護欄：先讀一次今日 AI 次數，/health 的 daily_ai_calls 才有數字（讀不到只記 log，不擋啟動）
    if ai_budget.enabled:
        await asyncio.to_thread(ai_budget.calls_today)
    logger.info(
        "Launch guards: daily AI cap=%s, rate limit=%s/min %s/hour per IP (0 = off)",
        settings.DAILY_AI_CALL_CAP, settings.RATE_LIMIT_PER_MINUTE, settings.RATE_LIMIT_PER_HOUR,
    )

    scheduler = None
    # 兩個排程都預設關閉（省 AI 點數）：
    #   ENABLE_SCHEDULER=true    → 自動抓熱門新聞
    #   THREADS_MODE=live|sim    → Threads 查核機器人輪詢 mentions（DEMO_MODE 不影響）
    want_trending = trending_scheduler_enabled()
    threads_mode = settings.threads_mode_effective
    want_threads = threads_mode in ("live", "sim")
    logger.info("Threads mode: %s", threads_mode)
    if want_trending or want_threads:
        try:
            from apscheduler.schedulers.asyncio import AsyncIOScheduler

            scheduler = AsyncIOScheduler(timezone="Asia/Taipei")
            logger.info("Scheduler starting:")

            if want_trending:
                from app.services.news_fetcher import run_trending_fetch, retry_pending_records

                scheduler.add_job(
                    run_trending_fetch, "interval",
                    hours=settings.TRENDING_FETCH_INTERVAL_HOURS,
                    id="trending_fetch", replace_existing=True,
                )
                scheduler.add_job(
                    retry_pending_records, "interval",
                    minutes=30,
                    id="retry_pending", replace_existing=True,
                )
                logger.info("  - Full RSS fetch: every %dh", settings.TRENDING_FETCH_INTERVAL_HOURS)
                logger.info("  - Retry pending : every 30min")

                # First fetch in background after 30s (don't block startup)
                asyncio.get_running_loop().call_later(
                    30, lambda: asyncio.create_task(run_trending_fetch())
                )
                logger.info("First fetch in 30 seconds...")

            if want_threads:
                # 與 POST /api/threads/poll 同一入口、共用輪詢鎖；撞到進行中的一輪
                # （PollInProgress）只留 threads_bot 的一行 warning，不讓 APScheduler 印 traceback
                poll_seconds = int(settings.THREADS_POLL_SECONDS or 0)
                interval = ({"seconds": poll_seconds} if poll_seconds > 0
                            else {"minutes": settings.THREADS_POLL_MINUTES})
                # 上一輪還沒跑完（AI 判讀要十幾秒）就到下一次：APScheduler 預設 max_instances=1，直接略過這一次
                scheduler.add_job(
                    threads_api.run_poll_quietly, "interval",
                    **interval,
                    kwargs={"trigger": "scheduler"},
                    id="threads_poll", replace_existing=True,
                )
                logger.info("  - Threads bot   : poll mentions every %s",
                            f"{poll_seconds}s" if poll_seconds > 0 else f"{settings.THREADS_POLL_MINUTES}min")

            scheduler.start()
            app.state.scheduler = scheduler
        except Exception as e:
            logger.error("Scheduler failed to start: %s", e)

    mode = "DEMO" if settings.DEMO_MODE else "LIVE"
    logger.info("App started [%s] - http://localhost:8000/docs", mode)

    yield  # ── application runs here ──

    # Shutdown
    if scheduler:
        scheduler.shutdown()
        logger.info("Scheduler stopped")


# ── FastAPI app ──────────────────────────────────────────────
# API 文件只在 EXPOSE_API_DOCS=true 時公開（安全審計 V-08：正式站關掉，不把端點清單給攻擊者看）
_API_DOCS_ON = bool(settings.EXPOSE_API_DOCS)
app = FastAPI(
    title=settings.APP_NAME,
    description="AI Fake News Verification System API",
    version=APP_VERSION,
    docs_url=None,
    redoc_url="/redoc" if _API_DOCS_ON else None,
    openapi_url="/openapi.json" if _API_DOCS_ON else None,
    lifespan=lifespan,
)

# 請求大小上限（413 payload_too_large）。先加的在內層：CORS 包在外面，413 回應也會帶 CORS 標頭
app.add_middleware(BodySizeLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    # 無 cookie / 登入：不需要 credentials（spec §9 安全：CORS）
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── 422 錯誤格式（spec §5.7）─────────────────────────────────
_MSG_EMPTY = "請先貼上要查證的內容。"
_MSG_TOO_LONG = "內容超過 20,000 字，請刪減後再試。"
_MSG_INVALID = "輸入格式不正確，請檢查後再試。"


def _validation_message(errors) -> str:
    """把 pydantic 錯誤陣列轉成一句繁中（文案取自 spec §8.7 err_empty／err_too_long）。"""
    for err in errors or []:
        etype = str(err.get("type") or "")
        if etype in ("string_too_short", "missing"):
            return _MSG_EMPTY
        if etype == "string_too_long":
            return _MSG_TOO_LONG
    return _MSG_INVALID


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    # ctx 內可能帶例外物件（無法 JSON 序列化），轉成字串再輸出
    # 只留 type／loc／msg：pydantic 的 input 欄位是使用者原文（過長輸入會整篇回傳），ctx 也不需要
    detail = [{k: e.get(k) for k in ("type", "loc", "msg")} for e in jsonable_encoder(errors, custom_encoder={Exception: str})]
    return JSONResponse(
        status_code=422,
        content={
            "detail": detail,
            "code": "validation_error",
            "message": _validation_message(errors),
        },
    )


# 管理端點 401 unauthorized／403 admin_disabled → {detail, code}（spec §5.6、§5.7）
app.add_exception_handler(AdminAuthError, admin_auth_error_handler)


@app.exception_handler(PayloadTooLarge)
async def payload_too_large_handler(request: Request, exc: PayloadTooLarge):
    # 沒有 Content-Length 的超大請求：BodySizeLimitMiddleware 邊收邊數、超過時拋出
    return JSONResponse(status_code=413, content=payload_too_large_body())


# Routes
app.include_router(analyze.router)
app.include_router(admin_api.router)
app.include_router(feedback_api.router)
app.include_router(trending_api.router)
app.include_router(knowledge_api.router)
app.include_router(threads_api.router)
app.include_router(result_api.router)

# Static
_static_dir = Path(__file__).resolve().parent.parent / "static"
if _static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")


if _API_DOCS_ON:
    @app.get("/docs", include_in_schema=False)
    async def custom_swagger_ui_html():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title=settings.APP_NAME,
            swagger_ui_parameters={"tryItOutEnabled": True},
            swagger_css_url="/static/swagger-custom.css",
        )


@app.get("/")
async def root():
    return {"message": "AI Fake News Verification System", "version": APP_VERSION,
            "docs": "/docs" if _API_DOCS_ON else None}


@app.get("/health")
@app.get("/api/health")
async def health_check():
    """
    健康檢查（spec §5.1）：只讀設定，不呼叫任何付費 API、不發網路請求。
    /api/health 是同一個 handler 的別名：前端 dev proxy 與 Vercel rewrite 只轉 /api（spec §8.2）。
    """
    return {
        "status": "healthy",
        # provider 鏈非空 = 至少一個 provider 設定完整（不代表金鑰還有效、額度還夠，那要看 ai_last_call）
        "ai_available": AIService().available,
        # 最近一次 AI 判讀的結果 {ok, checked_at, error}（不另外發請求；重啟後還沒判讀過時 ok=null）
        "ai_last_call": ai_call_status(),
        # 判讀模型斷路器：哪個模型因閘道滿載被暫時跳過（open=true）、最近失敗次數與原因
        "ai_model_breaker": model_breaker.status([m for m in (settings.CGU_MODEL, settings.CGU_FALLBACK_MODEL) if m]),
        # 最近一次 embedding 呼叫的結果 {ok, checked_at, error}（不另外發請求；重啟後還沒呼叫過時 ok=null）。
        # ok=false 時語意快取與證據信心都停用（2026-10-28 EMBED_API_KEY 失效，error 是 "HTTP 401"）
        "embedding": embedding_status(),
        "threads_mode": settings.threads_mode_effective,
        # S3 trending_sub 的 scheduler_on / scheduler_off 文案來源（FR-06 驗收 3）
        "scheduler": {
            "enabled": trending_scheduler_enabled(),
            "interval_hours": int(settings.TRENDING_FETCH_INTERVAL_HOURS),
        },
        # FR-14 每日 AI 額度護欄：{used, cap}；DAILY_AI_CALL_CAP=0（關閉）時為 null。不讀資料庫
        "daily_ai_calls": ai_budget.snapshot(),
        # local / supabase：雲端沒接上資料庫時會默默退回本機檔案，這裡看得出來
        "storage_backend": storage_backend(),
    }
