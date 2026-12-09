"""
Async Team Service Layer:
- Franchise purse calculations, squad limits (18-25), overseas limits (max 8)
- Atomic retain & release operations with Redis cache invalidation & WebSocket notification
- Integrates 0/1 Knapsack Dynamic Programming squad optimizer
"""

from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import format_currency, settings
from app.core.redis import redis_manager
from app.db.franchise_tables import (
    remove_player_from_all_franchise_tables,
    sync_player_to_franchise_table,
)
from app.db.models import AuctionBid, AuctionState, Player, Team
from app.services.player_service import _serialize_player, get_all_players_cached
from dsa.knapsack_dp import optimize_squad_dp


TEAMS_CACHE_KEY = "ipl:teams:all:v1"


async def _get_auction_mode(db: AsyncSession) -> str:
    res = await db.execute(select(AuctionState).where(AuctionState.id == 1))
    state = res.scalar_one_or_none()
    return state.mode if state else "mega"


async def get_all_teams(db: AsyncSession) -> List[Dict[str, Any]]:
    cached = await redis_manager.get_json(TEAMS_CACHE_KEY)
    if cached is not None:
        return cached

    res = await db.execute(
        select(Team).options(selectinload(Team.players)).order_by(Team.team_id.asc())
    )
    teams_orm = res.scalars().all()
    mode = await _get_auction_mode(db)

    result: List[Dict[str, Any]] = []
    for t in teams_orm:
        sold_players = [p for p in t.players if p.status == "Sold"]
        retained_players = [p for p in t.players if p.status == "Retained"]
        # Use max between explicit DB retention count and assigned Retained rows for backward parity
        retained_count = max(t.retentions_count, len(retained_players))
        sold_count = len(sold_players)
        total_squad = sold_count + retained_count
        overseas_count = sum(1 for p in t.players if p.status in ("Sold", "Retained") and (p.is_overseas == 1 or p.country != "India"))

        total_b = float(t.total_budget)
        rem_b = float(t.remaining_budget)
        ret_spend = float(t.retention_spend or 0.0)

        result.append({
            "team_id": t.team_id,
            "team_name": t.team_name,
            "short_code": t.short_code,
            "primary_color": t.primary_color,
            "secondary_color": t.secondary_color,
            "total_budget": total_b,
            "remaining_budget": rem_b,
            "spent_budget": max(0.0, total_b - rem_b),
            "retention_spend": ret_spend,
            "retentions_count": retained_count,
            "rtm_cards": t.rtm_cards if mode == "mega" else 0,
            "retained_names": t.retained_names or "",
            "min_squad_size": t.min_squad_size,
            "max_squad_size": t.max_squad_size,
            "max_overseas": t.max_overseas,
            "current_squad_size": sold_count,
            "total_squad_size": total_squad,
            "overseas_count": overseas_count,
            "total_budget_fmt": format_currency(total_b),
            "remaining_budget_fmt": format_currency(rem_b),
            "spent_budget_fmt": format_currency(max(0.0, total_b - rem_b)),
            "retention_spend_fmt": format_currency(ret_spend),
        })

    await redis_manager.set_json(TEAMS_CACHE_KEY, result, ttl=60)
    return result


async def get_team_dossier(db: AsyncSession, short_code: str) -> Optional[Dict[str, Any]]:
    all_teams = await get_all_teams(db)
    team_dict = next((t for t in all_teams if t["short_code"].upper() == short_code.strip().upper()), None)
    if not team_dict:
        return None

    stmt = (
        select(Player)
        .options(selectinload(Player.stats), selectinload(Player.team))
        .where(Player.team_id == team_dict["team_id"])
        .order_by(Player.sold_price.desc())
    )
    res = await db.execute(stmt)
    assigned = [_serialize_player(p) for p in res.scalars().all()]

    retained_names = [n.strip() for n in (team_dict["retained_names"] or "").split(",") if n.strip()]
    retained_players = [p for p in assigned if p["status"] == "Retained" or p["name"] in retained_names]
    auction_picked_players = [p for p in assigned if p not in retained_players]

    all_players = await get_all_players_cached(db)
    available_to_retain = [p for p in all_players if p["status"] == "Available"]

    return {
        "team": team_dict,
        "retained_players": retained_players,
        "auction_picked_players": auction_picked_players,
        "available_to_retain": available_to_retain,
        "total_squad": team_dict["total_squad_size"],
        "overseas_count": team_dict["overseas_count"],
        "remaining_budget_fmt": team_dict["remaining_budget_fmt"],
        "retention_spend_fmt": team_dict["retention_spend_fmt"],
    }


async def retain_player(
    db: AsyncSession,
    team_code: str,
    player_id: int,
    retention_price: Optional[float] = None,
) -> Tuple[bool, str]:
    t_stmt = select(Team).where(func.upper(Team.short_code) == team_code.strip().upper())
    if settings.is_postgres:
        t_stmt = t_stmt.with_for_update()
    team = (await db.execute(t_stmt)).scalar_one_or_none()
    if not team:
        return False, "Franchise not found."

    if team.retentions_count >= 6:
        return False, f"Maximum 6 retentions reached for {team.short_code}."

    p_stmt = select(Player).options(selectinload(Player.stats)).where(Player.player_id == player_id)
    if settings.is_postgres:
        p_stmt = p_stmt.with_for_update()
    player = (await db.execute(p_stmt)).scalar_one_or_none()
    if not player:
        return False, "Player not found."
    if player.status != "Available":
        return False, f"{player.name} is currently '{player.status}' and cannot be retained."

    cost = float(retention_price) if (retention_price and retention_price > 0) else float(player.base_price)
    if float(team.remaining_budget) < cost:
        return False, f"Insufficient purse: {team.short_code} has {format_currency(team.remaining_budget)}."

    mode = await _get_auction_mode(db)
    new_ret_count = team.retentions_count + 1
    team.retentions_count = new_ret_count
    team.retention_spend = float(team.retention_spend or 0.0) + cost
    team.remaining_budget = float(team.remaining_budget) - cost
    team.rtm_cards = max(0, 6 - new_ret_count) if mode == "mega" else 0

    names = [n.strip() for n in (team.retained_names or "").split(",") if n.strip()]
    if player.name not in names:
        names.append(player.name)
    team.retained_names = ", ".join(names)

    player.status = "Retained"
    player.team_id = team.team_id
    player.sold_price = cost

    await sync_player_to_franchise_table(db, team.short_code, player, cost)
    await db.commit()
    await redis_manager.invalidate_auction_caches()
    await redis_manager.publish_auction_event("PURSE_UPDATED", {"team_code": team.short_code})
    return True, f"Retained {player.name} for {team.team_name} at {format_currency(cost)}."


async def release_player(db: AsyncSession, team_code: str, player_id: int) -> Tuple[bool, str]:
    t_stmt = select(Team).where(func.upper(Team.short_code) == team_code.strip().upper())
    if settings.is_postgres:
        t_stmt = t_stmt.with_for_update()
    team = (await db.execute(t_stmt)).scalar_one_or_none()
    if not team:
        return False, "Franchise not found."

    p_stmt = select(Player).where(Player.player_id == player_id, Player.team_id == team.team_id)
    if settings.is_postgres:
        p_stmt = p_stmt.with_for_update()
    player = (await db.execute(p_stmt)).scalar_one_or_none()
    if not player:
        return False, "Player not found under this franchise."

    cost = float(player.sold_price or 0.0)
    names = [n.strip() for n in (team.retained_names or "").split(",") if n.strip()]
    is_retained = player.status == "Retained" or player.name in names

    mode = await _get_auction_mode(db)
    team.remaining_budget = min(float(team.total_budget), float(team.remaining_budget) + cost)
    if is_retained:
        team.retentions_count = max(0, team.retentions_count - 1)
        team.retention_spend = max(0.0, float(team.retention_spend or 0.0) - cost)
        names = [n for n in names if n != player.name]
        team.retained_names = ", ".join(names)
    team.rtm_cards = max(0, 6 - team.retentions_count) if mode == "mega" else 0

    player.status = "Available"
    player.team_id = None
    player.sold_price = 0.0

    # Delete historical auction bids for released player & clean franchise table
    bid_res = await db.execute(
        select(AuctionBid).where(AuctionBid.player_id == player_id, AuctionBid.team_id == team.team_id)
    )
    for b in bid_res.scalars().all():
        await db.delete(b)

    await remove_player_from_all_franchise_tables(db, player_id)
    await db.commit()
    await redis_manager.invalidate_auction_caches()
    await redis_manager.publish_auction_event("PURSE_UPDATED", {"team_code": team.short_code})
    return True, f"Released {player.name} back to Available Pool and refunded {format_currency(cost)}."


async def recommend_optimal_squad(
    db: AsyncSession,
    team_code: str,
    max_slots: int = 6,
    preferred_role: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Executes the 0/1 Knapsack Dynamic Programming algorithm to recommend
    the mathematically best available players for the team's remaining purse & quotas.
    """
    all_teams = await get_all_teams(db)
    team_dict = next((t for t in all_teams if t["short_code"].upper() == team_code.strip().upper()), None)
    if not team_dict:
        return None

    open_slots = max(0, int(team_dict["max_squad_size"]) - int(team_dict["total_squad_size"]))
    slots_to_optimize = min(max_slots, open_slots)
    overseas_left = max(0, int(team_dict["max_overseas"]) - int(team_dict["overseas_count"]))

    all_players = await get_all_players_cached(db)
    available = [p for p in all_players if p["status"] == "Available"]

    plan = optimize_squad_dp(
        available_players=available,
        remaining_budget=float(team_dict["remaining_budget"]),
        max_slots=slots_to_optimize,
        overseas_slots_left=overseas_left,
        preferred_role=preferred_role,
    )
    plan["team"] = team_dict
    return plan
