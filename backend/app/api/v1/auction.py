"""
Live Auction Floor REST APIs:
- State overview (Priority Heap & FIFO Queue)
- Distributed-locked Bidding with Idempotency-Key & RBAC
- Hammer SOLD / UNSOLD / RTM Challenge Resolution
"""

from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.rbac import TokenUser, require_roles, verify_team_authorization
from app.db.session import get_db
from app.schemas import AuctionModeRequest, BidRequest, HammerRequest, RTMDecisionRequest
from app.services.auction_service import (
    decide_rtm,
    finalize_hammer,
    get_auction_overview_state,
    nominate_player,
    place_live_bid,
    reset_full_auction,
    simulate_next_player,
    switch_auction_mode,
)

router = APIRouter(prefix="/auction", tags=["Live Auction Engine"])


@router.get("/state")
async def auction_state(db: AsyncSession = Depends(get_db)):
    return await get_auction_overview_state(db)


@router.patch("/mode")
async def update_mode(
    payload: AuctionModeRequest,
    _user: TokenUser = Depends(require_roles("admin", "auctioneer")),
    db: AsyncSession = Depends(get_db),
):
    res = await switch_auction_mode(db, payload.mode)
    return {"success": True, **res}


@router.post("/nominate")
async def nominate(
    player_id: Optional[int] = None,
    set_code: Optional[str] = None,
    _user: TokenUser = Depends(require_roles("admin", "auctioneer")),
    db: AsyncSession = Depends(get_db),
):
    ok, msg, player = await nominate_player(db, player_id=player_id, set_code=set_code)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg, "player": player}


@router.post("/bid")
@limiter.limit(settings.RATE_LIMIT_BID)
async def submit_bid(
    request: Request,
    response: Response,
    payload: BidRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: TokenUser = Depends(require_roles("admin", "auctioneer", "franchise")),
    db: AsyncSession = Depends(get_db),
):
    verify_team_authorization(user, target_team_id=payload.team_id)
    ok, msg, data = await place_live_bid(
        db=db,
        player_id=payload.player_id,
        team_id=payload.team_id,
        requested_amount=payload.bid_amount,
        idempotency_key=idempotency_key,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg, "data": data}


@router.post("/hammer")
async def bang_hammer(
    payload: HammerRequest,
    _user: TokenUser = Depends(require_roles("admin", "auctioneer")),
    db: AsyncSession = Depends(get_db),
):
    ok, msg, data = await finalize_hammer(
        db=db,
        player_id=payload.player_id,
        action=payload.action,
        override_team_id=payload.team_id,
        override_price=payload.sold_price,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg, "data": data}


@router.post("/rtm")
async def resolve_rtm(
    payload: RTMDecisionRequest,
    user: TokenUser = Depends(require_roles("admin", "auctioneer", "franchise")),
    db: AsyncSession = Depends(get_db),
):
    verify_team_authorization(user, target_team_id=payload.former_team_id)
    ok, msg, data = await decide_rtm(
        db=db,
        player_id=payload.player_id,
        former_team_id=payload.former_team_id,
        accept=payload.accept,
        final_price=payload.final_price,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg, "data": data}


@router.post("/simulate_next")
async def simulate_next(
    set_code: Optional[str] = None,
    _user: TokenUser = Depends(require_roles("admin", "auctioneer")),
    db: AsyncSession = Depends(get_db),
):
    ok, msg, data = await simulate_next_player(db, set_code=set_code)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg, "data": data}


@router.post("/reset")
async def reset_auction(
    _user: TokenUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    await reset_full_auction(db)
    return {"success": True, "message": "Entire auction reset to clean pre-auction state"}
