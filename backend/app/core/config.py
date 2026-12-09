"""
Application Configuration via Pydantic v2 Settings.
Supports Supabase PostgreSQL via PgBouncer (runtime asyncpg) and Direct URI (Alembic DDL),
Redis caching/PubSub/Celery broker, JWT security, CORS, and HTTPS headers.
"""

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "TATA IPL 2026 Auction Simulation & Analytics API"
    APP_VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"  # development | staging | production
    DEBUG: bool = False
    TESTING: bool = False

    # Supabase PostgreSQL Database URLs (MANDATORY for app runtime; SQLite fallback disabled):
    # Runtime uses PgBouncer transaction pooler (Supabase port 6543).
    # Migrations use Direct PostgreSQL connection (Supabase port 5432).
    DATABASE_URL: str = ""
    DIRECT_DATABASE_URL: str = ""
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_ECHO: bool = False

    # Legacy Supabase REST reference (kept for optional verification/migration scripts)
    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""

    # Redis Cache / Distributed Bid Locks / PubSub / Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    CACHE_TTL_SECONDS: int = 120

    # Security: JWT Access + Refresh & HTTPS Cookies
    JWT_SECRET_KEY: str = "change-this-256bit-production-secret-in-env-immediately"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False  # Set True behind HTTPS/TLS in production

    # CORS Origins (comma-separated or JSON list)
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,https://ipl-auction-project.onrender.com,https://ipl-auction.local"

    # Rate Limiting
    RATE_LIMIT_DEFAULT: str = "120/minute"
    RATE_LIMIT_AUTH: str = "10/minute"
    RATE_LIMIT_BID: str = "60/minute"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def alembic_database_url(self) -> str:
        """
        Alembic DDL requires direct PostgreSQL (bypassing PgBouncer transaction pooling)
        if DIRECT_DATABASE_URL is configured; otherwise falls back to DATABASE_URL.
        """
        return self.DIRECT_DATABASE_URL.strip() or self.DATABASE_URL


settings = Settings()


def format_currency(amount: float | None) -> str:
    """Formats Indian Rupee amounts into Crore / Lakh broadcast display strings."""
    val = float(amount or 0.0)
    if val >= 10_000_000:
        return f"₹{val / 10_000_000:.2f} Cr"
    if val >= 100_000:
        return f"₹{val / 100_000:.2f} L"
    if val > 0:
        return f"₹{val:,.0f}"
    return "₹0"
