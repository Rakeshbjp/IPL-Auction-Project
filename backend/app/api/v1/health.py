"""Health & Readiness Probes verifying Async PostgreSQL/SQLite and Redis."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.redis import redis_manager
from app.db.session import get_db
from app.schemas import HealthResponse

router = APIRouter(tags=["Operations & Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)):
    db_status = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"error: {exc}"

    redis_status = "ok"
    try:
        r = await redis_manager.connect()
        await r.ping()
        if redis_manager._is_fake:
            redis_status = "fallback_memory"
    except Exception as exc:
        redis_status = f"error: {exc}"

    return HealthResponse(
        status="healthy" if db_status == "ok" else "degraded",
        version=settings.APP_VERSION,
        database=f"{'Supabase PostgreSQL (PgBouncer)' if settings.is_postgres else 'SQLite Async'} - {db_status}",
        redis=redis_status,
        timestamp=datetime.now(timezone.utc),
    )
