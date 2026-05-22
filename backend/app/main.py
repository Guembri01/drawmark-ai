from contextlib import asynccontextmanager
from typing import AsyncGenerator
import uuid
import time
import logging
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from app.config import settings
from app.database import Base, engine
from app.routers import auth, projects, drawings, reviews, annotations, analytics, voice_annotations

logger = logging.getLogger("drawmark")

# ---------------------------------------------------------------------------
# Rate limiter — key by bearer token when present, else by IP
# ---------------------------------------------------------------------------
def _rate_limit_key(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:][:32]  # use token prefix as the key; cheap and effective
    return get_remote_address(request)


limiter = Limiter(
    key_func=_rate_limit_key,
    default_limits=[f"{settings.rate_limit_per_minute}/minute"],
)

# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------
async def _migrate_annotations_for_voice(conn) -> None:
    """Idempotently add the voice-annotation columns to an existing SQLite DB.

    SQLAlchemy's `create_all` only creates missing tables — it never adds new
    columns to existing tables. For dev/SQLite we run an ALTER TABLE if any
    of the new columns is missing.
    """
    from sqlalchemy import text
    result = await conn.execute(text("PRAGMA table_info('annotations')"))
    existing = {row[1] for row in result.fetchall()}
    additions = {
        "voice_file_url": "TEXT",
        "voice_transcript": "TEXT",
        "transcript_status": "VARCHAR(50) DEFAULT 'not_applicable'",
    }
    for col, ddl in additions.items():
        if col not in existing:
            await conn.execute(text(f"ALTER TABLE annotations ADD COLUMN {col} {ddl}"))
            logger.info("added column annotations.%s", col)


async def _migrate_ai_source_columns(conn) -> None:
    """Idempotently add the `ai_source` column to building_projects and
    compliance_reviews on legacy SQLite DBs (Alembic-pre-existence migration).
    """
    from sqlalchemy import text
    for table_name in ("building_projects", "compliance_reviews"):
        result = await conn.execute(text(f"PRAGMA table_info('{table_name}')"))
        existing = {row[1] for row in result.fetchall()}
        if not existing:
            # Table not present in this DB (e.g. fresh test DB right after
            # create_all on PostgreSQL); skip.
            continue
        if "ai_source" not in existing:
            await conn.execute(
                text(f"ALTER TABLE {table_name} ADD COLUMN ai_source VARCHAR(20)")
            )
            logger.info("added column %s.ai_source", table_name)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Voice-annotation columns may pre-date the schema migration; add them
        # in place so existing dev databases keep working without a recreate.
        await _migrate_annotations_for_voice(conn)
        await _migrate_ai_source_columns(conn)
    yield

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title="DrawMark AI", version="1.0.0", docs_url="/api/docs", lifespan=lifespan)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Security headers middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response

# ---------------------------------------------------------------------------
# Request-ID logging middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    start_time = time.time()
    response = await call_next(request)
    duration_ms = (time.time() - start_time) * 1000
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%.1f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    response.headers["X-Request-ID"] = request_id
    return response

# ---------------------------------------------------------------------------
# Global exception handlers
# ---------------------------------------------------------------------------
@app.exception_handler(500)
async def internal_server_error_handler(request: Request, exc: Exception):
    logger.error("Unhandled error request_id=%s: %s", getattr(request.state, "request_id", "-"), exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )

@app.exception_handler(404)
async def not_found_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": "Resource not found"},
    )

@app.exception_handler(405)
async def method_not_allowed_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        content={"detail": "Method not allowed"},
    )

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(drawings.router)
app.include_router(reviews.router)
app.include_router(annotations.router)
app.include_router(voice_annotations.router)
app.include_router(analytics.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "DrawMark AI"}
