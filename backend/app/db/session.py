"""
Async SQLAlchemy 2.0 Database Engine & Session Management.
Configured for Supabase PostgreSQL behind PgBouncer Transaction Pooling
(statement_cache_size=0 & prepared_statement_cache_size=0) as well as async SQLite
in local fallback tests.
"""

from typing import AsyncIterator, Dict, Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def _validate_database_url() -> str:
    url = settings.DATABASE_URL.strip()
    if not url:
        raise RuntimeError(
            "Supabase PostgreSQL DATABASE_URL is not configured in .env. "
            "Add DATABASE_URL=postgresql+asyncpg://postgres.xglcxxcluntkwfsuhfqx:<DB_PASSWORD>@<POOLER_HOST>:6543/postgres "
            "from Supabase Dashboard -> Project Settings -> Database."
        )
    if not settings.TESTING and not url.startswith("postgresql"):
        raise RuntimeError(
            "Local SQLite databases are disabled in runtime. Configure Supabase PostgreSQL DATABASE_URL in .env."
        )
    return url


def _build_engine_kwargs() -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {
        "echo": settings.DB_ECHO,
        "future": True,
    }
    if settings.is_postgres:
        # Critical for PgBouncer (Supabase port 6543 Transaction Mode)
        kwargs["connect_args"] = {
            "statement_cache_size": 0,
            "prepared_statement_cache_size": 0,
        }
        kwargs["pool_size"] = settings.DB_POOL_SIZE
        kwargs["max_overflow"] = settings.DB_MAX_OVERFLOW
        kwargs["pool_pre_ping"] = True
        kwargs["pool_recycle"] = 1800
    return kwargs


engine: AsyncEngine = create_async_engine(_validate_database_url(), **_build_engine_kwargs())

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an async transactional session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
