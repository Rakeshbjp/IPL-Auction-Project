"""
Role-Based Access Control (RBAC) FastAPI Dependencies.
Roles:
- admin: Full platform control (Player CRUD, Reset, Mode, Retentions, Auctions, ETL)
- auctioneer: Live auction stage host (Nominate, Bid Step, Hammer, Reset, Mode)
- franchise: Franchise table owner (Raise paddle / RTM / Retain / Release for assigned team_id only)
- viewer: Authenticated read-only spectator
"""

from typing import Optional
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_token
from app.core.redis import redis_manager

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class TokenUser:
    user_id: int
    role: str
    team_id: Optional[int] = None
    team_code: Optional[str] = None
    jti: str = ""


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[TokenUser]:
    if not credentials or not credentials.credentials:
        return None
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        jti = payload.get("jti", "")
        if jti and await redis_manager.is_token_revoked(jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Access token has been revoked",
            )
        return TokenUser(
            user_id=int(payload["sub"]),
            role=str(payload["role"]),
            team_id=payload.get("team_id"),
            team_code=payload.get("team_code"),
            jti=jti,
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired credentials: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    user: Optional[TokenUser] = Depends(get_optional_user),
) -> TokenUser:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing RBAC role membership."""

    async def _role_checker(user: TokenUser = Depends(get_current_user)) -> TokenUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' lacks permission. Required: {', '.join(allowed_roles)}",
            )
        return user

    return _role_checker


def verify_team_authorization(user: TokenUser, target_team_id: Optional[int] = None, target_team_code: Optional[str] = None) -> None:
    """
    Ensures 'franchise' role users can only act on their own assigned IPL franchise.
    Admins and auctioneers can act on behalf of any franchise on the podium.
    """
    if user.role in ("admin", "auctioneer"):
        return
    if user.role == "franchise":
        if target_team_id is not None and user.team_id == target_team_id:
            return
        if target_team_code and user.team_code and user.team_code.upper() == target_team_code.upper():
            return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are only authorized to bid or manage retentions for your own franchise.",
    )
