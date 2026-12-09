"""
Redis-Backed Rate Limiting via SlowAPI.
Falls back cleanly to in-memory storage if Redis daemon isn't running locally.
"""

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.config import settings


def _build_limiter() -> Limiter:
    storage_uri = settings.REDIS_URL
    try:
        import redis
        r = redis.from_url(storage_uri, socket_connect_timeout=1.0)
        r.ping()
    except Exception:
        storage_uri = "memory://"

    return Limiter(
        key_func=get_remote_address,
        storage_uri=storage_uri,
        default_limits=[settings.RATE_LIMIT_DEFAULT],
        headers_enabled=True,
    )


limiter = _build_limiter()


def rate_limit_key_user_or_ip(request: Request) -> str:
    auth_header = request.headers.get("Authorization", "")
    if auth_header:
        return f"{get_remote_address(request)}:{hash(auth_header)}"
    return get_remote_address(request)
