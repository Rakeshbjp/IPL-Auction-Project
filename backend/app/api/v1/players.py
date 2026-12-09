"""
Player Pool, Filtering, Trie Autocomplete & Admin CRUD Endpoints.
Supports Merge Sort, Quick Sort, Binary Search price range, and Trie search.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import TokenUser, require_roles
from app.db.session import get_db
from app.schemas import PlayerCreate, PlayerListResponse, PlayerOut, PlayerStatsUpdate
from app.services.player_service import (
    autocomplete_players_trie,
    create_player,
    delete_player_by_id,
    get_player_by_id,
    query_players_with_dsa,
    update_player_stats,
)

router = APIRouter(prefix="/players", tags=["Players & DSA Rankings"])


@router.get("", response_model=PlayerListResponse)
async def list_players(
    cap: str = Query("all", pattern="^(all|capped|uncapped)$"),
    role: str = Query(""),
    player_status: str = Query("", alias="status"),
    q: str = Query(""),
    sort: str = Query(""),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    algo: str = Query("auto", pattern="^(auto|merge_sort|quick_sort)$"),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    page: int = Query(1, ge=1),
    limit: int = Query(260, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    return await query_players_with_dsa(
        db=db,
        cap=cap,
        role=role,
        status=player_status,
        search=q,
        sort_by=sort,
        order=order,
        algo=algo,
        min_price=min_price,
        max_price=max_price,
        page=page,
        limit=limit,
    )


@router.get("/autocomplete")
async def autocomplete_players(
    q: str = Query(..., min_length=1, max_length=60),
    limit: int = Query(10, ge=1, le=25),
    db: AsyncSession = Depends(get_db),
):
    """O(L) Trie Prefix Tree autocomplete lookup."""
    matches = await autocomplete_players_trie(db, prefix=q, limit=limit)
    return {
        "algorithm": "Trie Prefix Tree O(L)",
        "query": q,
        "results": matches,
    }


@router.get("/{player_id}", response_model=PlayerOut)
async def player_detail(player_id: int, db: AsyncSession = Depends(get_db)):
    player = await get_player_by_id(db, player_id)
    if not player:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player not found")
    return player


@router.post("", response_model=PlayerOut, status_code=status.HTTP_201_CREATED)
async def add_player(
    payload: PlayerCreate,
    _user: TokenUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    return await create_player(db, payload)


@router.patch("/{player_id}", response_model=PlayerOut)
async def edit_player_stats(
    player_id: int,
    payload: PlayerStatsUpdate,
    _user: TokenUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    updated = await update_player_stats(db, player_id, payload)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player not found")
    return updated


@router.delete("/{player_id}")
async def remove_player(
    player_id: int,
    _user: TokenUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    deleted = await delete_player_by_id(db, player_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player not found")
    return {"success": True, "message": f"Player #{player_id} deleted"}
