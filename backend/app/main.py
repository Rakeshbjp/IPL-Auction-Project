"""
FastAPI Application Factory with:
- Async Lifespan (DB initialization/seeding + Redis connection + WebSocket PubSub listener)
- Strict Security Headers Middleware (HSTS, X-Content-Type-Options, X-Frame-Options)
- CORS Configuration for Next.js App Router frontend
- SlowAPI Rate Limiting error handling
- Versioned /api/v1 & WebSocket /ws/v1/auction routers
"""

import asyncio
import contextlib
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

# Ensure backend/ and project root (for dsa/ and seed_data.py) are on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.api.v1 import analytics, auction, auth, health, players, teams, ws
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.redis import redis_manager
from app.db.models import Base
from app.db.seed import seed_database_if_needed
from app.db.session import AsyncSessionLocal, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # In TESTING mode, create full isolated test schema.
    # In Supabase PostgreSQL runtime, auto-create only the new v2.0 tables (checkfirst=True)
    # without altering existing teams/players/player_stats/auction_bids tables.
    async with engine.begin() as conn:
        if settings.TESTING and not settings.is_postgres:
            await conn.run_sync(Base.metadata.create_all)
        else:
            new_tables = [
                Base.metadata.tables[name]
                for name in ("auction_state", "users", "refresh_tokens")
            ]
            await conn.run_sync(
                lambda sync_conn: Base.metadata.create_all(
                    sync_conn,
                    tables=new_tables,
                    checkfirst=True,
                )
            )

    async with AsyncSessionLocal() as session:
        await seed_database_if_needed(session)

    await redis_manager.connect()
    pubsub_task = asyncio.create_task(ws.redis_pubsub_listener())

    yield

    pubsub_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await pubsub_task
    await redis_manager.disconnect()
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    app.state.limiter = limiter

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
        return JSONResponse(
            status_code=429,
            content={"detail": f"Rate limit exceeded: {exc.detail}"},
        )

    # Reverse proxy header support (HTTPS X-Forwarded-Proto from Nginx/Load Balancer)
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

    # Rate Limiting Middleware
    app.add_middleware(SlowAPIMiddleware)

    # Strict CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Requested-With"],
    )

    # Security Headers Middleware (HTTPS HSTS, XSS, Frame Protection)
    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if settings.ENVIRONMENT == "production":
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        return response

    # Mount REST v1 & WebSocket routers
    @app.get("/", tags=["Operations & Health"])
    async def root_status():
        return {
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "status": "online",
            "docs": "/api/docs",
            "health": "/api/v1/health",
            "websocket": "/ws/v1/auction",
        }

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon_no_content():
        return Response(status_code=204)

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(players.router, prefix="/api/v1")
    app.include_router(teams.router, prefix="/api/v1")
    app.include_router(auction.router, prefix="/api/v1")
    app.include_router(analytics.router, prefix="/api/v1")
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(ws.router)

    return app


app = create_app()
