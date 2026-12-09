"""Authentication & Dual-Token JWT Management APIs (Access + Refresh + Logout + RBAC Profile)."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, Cookie, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import jwt

from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.rbac import TokenUser, get_current_user
from app.core.redis import redis_manager
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.db.models import RefreshToken, Team, User
from app.db.session import get_db
from app.schemas import LoginRequest, RefreshRequest, TokenPairResponse, UserProfile

router = APIRouter(prefix="/auth", tags=["Authentication & Security"])


@router.post("/login", response_model=TokenPairResponse)
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User).where(User.email == payload.email.strip().lower())
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    team_code = None
    if user.team_id:
        team = (await db.execute(select(Team).where(Team.team_id == user.team_id))).scalar_one_or_none()
        team_code = team.short_code if team else None

    access_token = create_access_token(
        subject=str(user.user_id),
        role=user.role,
        team_id=user.team_id,
        team_code=team_code,
    )
    refresh_token, jti, expires_at = create_refresh_token(
        subject=str(user.user_id),
        role=user.role,
        team_id=user.team_id,
        team_code=team_code,
    )

    db.add(RefreshToken(user_id=user.user_id, jti=jti, expires_at=expires_at))
    await db.commit()

    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )

    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserProfile(
            user_id=user.user_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            team_id=user.team_id,
            team_code=team_code,
            is_active=user.is_active,
        ),
    )


@router.post("/refresh", response_model=TokenPairResponse)
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def refresh_tokens(
    request: Request,
    response: Response,
    body: RefreshRequest | None = None,
    refresh_cookie: str | None = Cookie(default=None, alias="refresh_token"),
    db: AsyncSession = Depends(get_db),
):
    token_str = (body.refresh_token if body and body.refresh_token else None) or refresh_cookie
    if not token_str:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing")

    try:
        decoded = decode_token(token_str, expected_type="refresh")
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid refresh token: {exc}")

    jti = decoded.get("jti", "")
    rt_row = (await db.execute(select(RefreshToken).where(RefreshToken.jti == jti))).scalar_one_or_none()
    if not rt_row or rt_row.revoked_at is not None or await redis_manager.is_token_revoked(jti):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has been revoked")

    user = (await db.execute(select(User).where(User.user_id == int(decoded["sub"])))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer active")

    # Rotate refresh token (revoke old JTI, issue fresh pair)
    rt_row.revoked_at = datetime.now(timezone.utc)
    await redis_manager.revoke_token(jti)

    team_code = None
    if user.team_id:
        team = (await db.execute(select(Team).where(Team.team_id == user.team_id))).scalar_one_or_none()
        team_code = team.short_code if team else None

    new_access = create_access_token(str(user.user_id), user.role, user.team_id, team_code)
    new_refresh, new_jti, new_exp = create_refresh_token(str(user.user_id), user.role, user.team_id, team_code)
    db.add(RefreshToken(user_id=user.user_id, jti=new_jti, expires_at=new_exp))
    await db.commit()

    response.set_cookie(
        key="refresh_token",
        value=new_refresh,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )

    return TokenPairResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserProfile(
            user_id=user.user_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            team_id=user.team_id,
            team_code=team_code,
            is_active=user.is_active,
        ),
    )


@router.post("/logout")
async def logout(
    response: Response,
    body: RefreshRequest | None = None,
    refresh_cookie: str | None = Cookie(default=None, alias="refresh_token"),
    user: TokenUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if user.jti:
        await redis_manager.revoke_token(user.jti, ttl_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)

    token_str = (body.refresh_token if body and body.refresh_token else None) or refresh_cookie
    if token_str:
        try:
            decoded = decode_token(token_str, expected_type="refresh")
            jti = decoded.get("jti", "")
            rt_row = (await db.execute(select(RefreshToken).where(RefreshToken.jti == jti))).scalar_one_or_none()
            if rt_row:
                rt_row.revoked_at = datetime.now(timezone.utc)
                await db.commit()
            await redis_manager.revoke_token(jti)
        except jwt.PyJWTError:
            pass

    response.delete_cookie("refresh_token")
    return {"success": True, "message": "Logged out safely"}


@router.get("/me", response_model=UserProfile)
async def get_me(
    user: TokenUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    u = (await db.execute(select(User).where(User.user_id == user.user_id))).scalar_one_or_none()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    return UserProfile(
        user_id=u.user_id,
        email=u.email,
        full_name=u.full_name,
        role=u.role,
        team_id=u.team_id,
        team_code=user.team_code,
        is_active=u.is_active,
    )
