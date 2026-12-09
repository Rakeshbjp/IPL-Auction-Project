"""
Franchise Teams, Purse Matrix, Retained/Auction Dossiers, RBAC Retentions &
0/1 Knapsack Dynamic Programming Squad Optimizer APIs.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import TokenUser, require_roles, verify_team_authorization
from app.db.session import get_db
from app.schemas import ReleaseRequest, RetainRequest
from app.services.team_service import (
    get_all_teams,
    get_team_dossier,
    recommend_optimal_squad,
    release_player,
    retain_player,
)

router = APIRouter(prefix="/teams", tags=["Franchises & Squad Strategy"])


@router.get("")
async def list_teams(db: AsyncSession = Depends(get_db)):
    teams = await get_all_teams(db)
    return {"items": teams, "total": len(teams)}


@router.get("/{team_code}/dossier")
async def team_dossier(team_code: str, db: AsyncSession = Depends(get_db)):
    dossier = await get_team_dossier(db, team_code)
    if not dossier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Franchise not found")
    return {"success": True, "data": dossier}


@router.post("/{team_code}/retain")
async def retain_team_player(
    team_code: str,
    payload: RetainRequest,
    user: TokenUser = Depends(require_roles("admin", "auctioneer", "franchise")),
    db: AsyncSession = Depends(get_db),
):
    verify_team_authorization(user, target_team_code=team_code)
    ok, msg = await retain_player(db, team_code, payload.player_id, payload.retention_price)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg}


@router.post("/{team_code}/release")
async def release_team_player(
    team_code: str,
    payload: ReleaseRequest,
    user: TokenUser = Depends(require_roles("admin", "auctioneer", "franchise")),
    db: AsyncSession = Depends(get_db),
):
    verify_team_authorization(user, target_team_code=team_code)
    ok, msg = await release_player(db, team_code, payload.player_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg}


@router.get("/{team_code}/recommend-squad")
async def recommend_squad(
    team_code: str,
    max_slots: int = Query(6, ge=1, le=12),
    preferred_role: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """
    Solves 0/1 Knapsack Dynamic Programming to recommend the highest-impact
    affordable squad additions within purse, open slots, and max-8 overseas limits.
    """
    plan = await recommend_optimal_squad(db, team_code, max_slots=max_slots, preferred_role=preferred_role)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Franchise not found")
    return {"success": True, "data": plan}
