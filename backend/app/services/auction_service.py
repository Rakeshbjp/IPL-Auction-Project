"""
Async Live Auction Engine Service:
- Persistent AuctionState in PostgreSQL (shared cleanly across all Gunicorn + Uvicorn workers)
- Redis Distributed Locking + Idempotency + SELECT FOR UPDATE race-condition prevention
- Official BCCI increment slabs via Binary Search O(log S)
- Bid History Stack (LIFO) stored in Redis + FIFO Unsold-at-End Queue ordering
- Broadcasts live events via Redis Pub/Sub to WebSockets
"""

import json
import random
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import format_currency, settings
from app.core.redis import redis_manager
from app.db.franchise_tables import (
    clear_all_franchise_tables,
    remove_player_from_all_franchise_tables,
    sync_player_to_franchise_table,
)
from app.db.models import AuctionBid, AuctionState, Player, Team
from app.services.player_service import get_all_players_cached, get_player_by_id
from app.services.team_service import get_all_teams
from dsa.heap_pq import AuctionNominationHeap
from dsa.search import binary_search_bid_slab
from dsa.structures import AuctionPlayerQueue


BID_STACK_KEY_PREFIX = "ipl:auction:bid_stack:"


async def ensure_auction_state(db: AsyncSession) -> AuctionState:
    res = await db.execute(select(AuctionState).where(AuctionState.id == 1))
    state = res.scalar_one_or_none()
    if not state:
        state = AuctionState(id=1, mode="mega", current_bid=0.0)
        db.add(state)
        await db.commit()
        await db.refresh(state)
    return state


async def _get_bid_history(player_id: Optional[int]) -> List[Dict[str, Any]]:
    if not player_id:
        return []
    r = await redis_manager.connect()
    raw_items = await r.lrange(f"{BID_STACK_KEY_PREFIX}{player_id}", 0, 19)
    return [json.loads(x) for x in raw_items]


async def _push_bid_stack(player_id: int, team_id: int, team_code: str, amount: float) -> None:
    r = await redis_manager.connect()
    entry = json.dumps({"team_id": team_id, "team_code": team_code, "bid_amount": amount})
    await r.lpush(f"{BID_STACK_KEY_PREFIX}{player_id}", entry)
    await r.expire(f"{BID_STACK_KEY_PREFIX}{player_id}", 86400)


async def _clear_bid_stack(player_id: int) -> None:
    r = await redis_manager.connect()
    await r.delete(f"{BID_STACK_KEY_PREFIX}{player_id}")


def validate_team_bid_rules(team: Dict[str, Any], player: Dict[str, Any], bid_amount: float) -> Tuple[bool, str]:
    if float(team["remaining_budget"]) < bid_amount:
        return False, f"Insufficient purse (Needs {format_currency(bid_amount)}, Has {team['remaining_budget_fmt']})"

    total_squad = int(team["total_squad_size"])
    if total_squad >= int(team["max_squad_size"]):
        return False, f"Squad cap reached ({team['max_squad_size']} players max)"

    is_os = bool(player.get("is_overseas")) or (player.get("country", "India") != "India")
    if is_os and int(team["overseas_count"]) >= int(team["max_overseas"]):
        return False, f"Overseas quota full ({team['max_overseas']}/8 overseas max)"

    needed_slots = max(0, int(team["min_squad_size"]) - (total_squad + 1))
    required_reserve = needed_slots * 3_000_000.0
    if (float(team["remaining_budget"]) - bid_amount) < required_reserve:
        return False, f"Must preserve {format_currency(required_reserve)} reserve to reach min 18 players"

    return True, "Valid bid"


async def get_auction_overview_state(db: AsyncSession) -> Dict[str, Any]:
    state = await ensure_auction_state(db)
    all_players = await get_all_players_cached(db)
    all_teams = await get_all_teams(db)

    # Queue + Priority Heap ensures Available come strictly first, Unsold at end only
    nom_queue = AuctionPlayerQueue(all_players)

    active_player = None
    if state.active_player_id:
        active_player = await get_player_by_id(db, state.active_player_id)
    if not active_player:
        heap = AuctionNominationHeap([p for p in all_players if p["status"] in ("Available", "Unsold")])
        active_player = heap.pop()

    current_bid = float(state.current_bid or 0.0)
    if current_bid <= 0 and active_player:
        current_bid = float(active_player["base_price"])

    next_increment = binary_search_bid_slab(current_bid)
    next_bid_amount = current_bid + next_increment if state.highest_team_id else current_bid

    highest_code = None
    if state.highest_team_id:
        t = next((x for x in all_teams if x["team_id"] == state.highest_team_id), None)
        highest_code = t["short_code"] if t else None

    sold_players = [p for p in all_players if p["status"] == "Sold"]
    unsold_players = [p for p in all_players if p["status"] == "Unsold"]
    avail_players = [p for p in all_players if p["status"] == "Available"]
    total_spent = sum(float(p.get("sold_price") or 0.0) for p in sold_players)

    bid_history = await _get_bid_history(active_player["player_id"] if active_player else None)

    return {
        "mode": state.mode,
        "active_player": active_player,
        "current_bid": current_bid,
        "next_bid_amount": next_bid_amount,
        "highest_team_id": state.highest_team_id,
        "highest_team_code": highest_code,
        "rtm_pending_team_id": state.rtm_pending_team_id,
        "bid_history": bid_history,
        "stats": {
            "sold": len(sold_players),
            "unsold": len(unsold_players),
            "available": len(avail_players),
            "total_spent": total_spent,
            "total_spent_fmt": format_currency(total_spent),
            "mode": state.mode,
        },
        "unsold_queue_count": len(nom_queue.unsold_end_queue),
    }


async def switch_auction_mode(db: AsyncSession, mode: str) -> Dict[str, Any]:
    clean_mode = "mini" if mode.strip().lower() == "mini" else "mega"
    state = await ensure_auction_state(db)
    state.mode = clean_mode

    teams = (await db.execute(select(Team))).scalars().all()
    for t in teams:
        t.rtm_cards = 0 if clean_mode == "mini" else max(0, 6 - t.retentions_count)

    await db.commit()
    await redis_manager.invalidate_auction_caches()

    payload = {"mode": clean_mode, "message": f"Switched to {clean_mode.upper()} Auction"}
    await redis_manager.publish_auction_event("MODE_CHANGED", payload)
    return payload


async def nominate_player(db: AsyncSession, player_id: Optional[int] = None, set_code: Optional[str] = None) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    all_players = await get_all_players_cached(db)
    target: Optional[Dict[str, Any]] = None

    if player_id:
        candidate = await get_player_by_id(db, player_id)
        if candidate and candidate["status"] in ("Available", "Unsold"):
            target = candidate
    else:
        pool = [p for p in all_players if p["status"] in ("Available", "Unsold")]
        if set_code and set_code != "ALL":
            pool = [p for p in pool if p.get("set_code") == set_code]
        heap = AuctionNominationHeap(pool)
        target = heap.pop()

    if not target:
        return False, "No available or unsold players remaining in pool.", None

    state = await ensure_auction_state(db)
    state.active_player_id = target["player_id"]
    state.current_bid = float(target["base_price"])
    state.highest_team_id = None
    state.rtm_pending_team_id = None
    await db.commit()
    await _clear_bid_stack(target["player_id"])

    await redis_manager.publish_auction_event("PLAYER_NOMINATED", {"player": target})
    return True, f"On the block: {target['name']}", target


async def place_live_bid(
    db: AsyncSession,
    player_id: int,
    team_id: int,
    requested_amount: Optional[float] = None,
    idempotency_key: Optional[str] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    if idempotency_key:
        cached = await redis_manager.check_idempotency(idempotency_key)
        if cached is not None:
            return cached["success"], cached["message"], cached["data"]

    async with redis_manager.distributed_lock(f"auction:player:{player_id}") as acquired:
        if not acquired:
            return False, "Another bid is currently being finalized. Try again.", {}

        stmt = select(AuctionState).where(AuctionState.id == 1)
        if settings.is_postgres:
            stmt = stmt.with_for_update()
        state = (await db.execute(stmt)).scalar_one_or_none()
        if not state:
            state = AuctionState(id=1, mode="mega", current_bid=0.0)
            db.add(state)
            await db.flush()

        player = await get_player_by_id(db, player_id)
        if not player or player["status"] not in ("Available", "Unsold"):
            return False, "Player is not open for bidding.", {}

        teams = await get_all_teams(db)
        team = next((t for t in teams if t["team_id"] == team_id), None)
        if not team:
            return False, "Franchise not found.", {}

        # Initialize active player if first bid on this block
        if state.active_player_id != player_id:
            state.active_player_id = player_id
            state.current_bid = float(player["base_price"])
            state.highest_team_id = None
            state.rtm_pending_team_id = None

        if state.highest_team_id == team_id:
            return False, f"{team['short_code']} already holds the highest bid.", {}

        base_bid = float(state.current_bid or player["base_price"])
        if state.highest_team_id is None:
            min_required = float(player["base_price"])
        else:
            min_required = base_bid + binary_search_bid_slab(base_bid)

        final_amount = float(requested_amount) if requested_amount is not None else min_required
        if final_amount < min_required:
            return False, f"Bid must be at least {format_currency(min_required)}.", {}

        valid, reason = validate_team_bid_rules(team, player, final_amount)
        if not valid:
            return False, reason, {}

        state.current_bid = final_amount
        state.highest_team_id = team_id

        db.add(AuctionBid(player_id=player_id, team_id=team_id, bid_amount=final_amount))
        await db.commit()

        await _push_bid_stack(player_id, team_id, team["short_code"], final_amount)
        next_amt = final_amount + binary_search_bid_slab(final_amount)

        event_data = {
            "player_id": player_id,
            "player_name": player["name"],
            "team_id": team_id,
            "team_code": team["short_code"],
            "bid_amount": final_amount,
            "bid_amount_fmt": format_currency(final_amount),
            "next_bid_amount": next_amt,
            "next_bid_fmt": format_currency(next_amt),
        }
        await redis_manager.publish_auction_event("BID_PLACED", event_data)

        resp_payload = {"success": True, "message": f"{team['short_code']} bids {format_currency(final_amount)}", "data": event_data}
        if idempotency_key:
            await redis_manager.save_idempotency(idempotency_key, resp_payload)
        return True, resp_payload["message"], event_data


async def _finalize_sale_tx(db: AsyncSession, player_id: int, team_id: int, sold_price: float, rtm_used: bool = False) -> Tuple[bool, str, Dict[str, Any]]:
    t_stmt = select(Team).where(Team.team_id == team_id)
    p_stmt = select(Player).options(selectinload(Player.stats)).where(Player.player_id == player_id)
    if settings.is_postgres:
        t_stmt = t_stmt.with_for_update()
        p_stmt = p_stmt.with_for_update()

    team = (await db.execute(t_stmt)).scalar_one_or_none()
    player = (await db.execute(p_stmt)).scalar_one_or_none()
    if not team or not player:
        return False, "Team or player not found.", {}
    if float(team.remaining_budget) < sold_price:
        return False, "Insufficient franchise purse.", {}

    if rtm_used:
        if team.rtm_cards <= 0:
            return False, f"{team.short_code} has no RTM cards remaining.", {}
        team.rtm_cards = max(0, team.rtm_cards - 1)

    team.remaining_budget = float(team.remaining_budget) - sold_price
    player.status = "Sold"
    player.sold_price = sold_price
    player.team_id = team.team_id

    db.add(AuctionBid(player_id=player_id, team_id=team_id, bid_amount=sold_price))
    await sync_player_to_franchise_table(db, team.short_code, player, sold_price)

    state = await ensure_auction_state(db)
    state.active_player_id = None
    state.current_bid = 0.0
    state.highest_team_id = None
    state.rtm_pending_team_id = None

    await clear_all_franchise_tables(db)
    await db.commit()
    await _clear_bid_stack(player_id)
    await redis_manager.invalidate_auction_caches()

    payload = {
        "player_id": player_id,
        "player_name": player.name,
        "team_id": team.team_id,
        "team_code": team.short_code,
        "team_name": team.team_name,
        "sold_price": sold_price,
        "sold_price_fmt": format_currency(sold_price),
        "rtm_invoked": rtm_used,
    }
    await redis_manager.publish_auction_event("PLAYER_SOLD", payload)
    return True, f"SOLD! {player.name} -> {team.short_code} for {format_currency(sold_price)}", payload


async def finalize_hammer(
    db: AsyncSession,
    player_id: int,
    action: str,
    override_team_id: Optional[int] = None,
    override_price: Optional[float] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    async with redis_manager.distributed_lock(f"auction:player:{player_id}") as acquired:
        if not acquired:
            return False, "Auction block busy. Retry.", {}

        state = await ensure_auction_state(db)
        player = await get_player_by_id(db, player_id)
        if not player:
            return False, "Player not found.", {}

        if action.upper() == "UNSOLD":
            p_orm = (await db.execute(select(Player).where(Player.player_id == player_id))).scalar_one()
            p_orm.status = "Permanently Unsold" if p_orm.status == "Unsold" else "Unsold"
            p_orm.sold_price = 0.0
            p_orm.team_id = None
            await remove_player_from_all_franchise_tables(db, player_id)
            state.active_player_id = None
            state.current_bid = 0.0
            state.highest_team_id = None
            state.rtm_pending_team_id = None
            await db.commit()
            await _clear_bid_stack(player_id)
            await redis_manager.invalidate_auction_caches()

            payload = {"player_id": player_id, "player_name": p_orm.name, "status": p_orm.status}
            await redis_manager.publish_auction_event("PLAYER_UNSOLD", payload)
            return True, f"{p_orm.name} marked as {p_orm.status}.", payload

        # SOLD action
        win_team_id = override_team_id or state.highest_team_id
        win_price = float(override_price or state.current_bid or player["base_price"])
        if not win_team_id:
            return False, "No highest bidder on the floor. Use UNSOLD instead.", {}

        # Check RTM eligibility before final gavel if Mega Auction
        if state.mode == "mega" and player.get("former_team"):
            teams = await get_all_teams(db)
            former_team = next((t for t in teams if t["short_code"].upper() == player["former_team"].upper()), None)
            if former_team and former_team["team_id"] != win_team_id and int(former_team["rtm_cards"]) > 0:
                valid_rtm, _ = validate_team_bid_rules(former_team, player, win_price)
                if valid_rtm:
                    state.rtm_pending_team_id = former_team["team_id"]
                    state.highest_team_id = win_team_id
                    state.current_bid = win_price
                    await db.commit()
                    rtm_payload = {
                        "rtm_pending": True,
                        "player_id": player_id,
                        "player_name": player["name"],
                        "winning_team_id": win_team_id,
                        "former_team": former_team,
                        "final_price": win_price,
                        "final_price_fmt": format_currency(win_price),
                    }
                    await redis_manager.publish_auction_event("RTM_CHALLENGE", rtm_payload)
                    return True, f"RTM Challenge triggered for {former_team['short_code']}!", rtm_payload

        return await _finalize_sale_tx(db, player_id, win_team_id, win_price, rtm_used=False)


async def decide_rtm(db: AsyncSession, player_id: int, former_team_id: int, accept: bool, final_price: float) -> Tuple[bool, str, Dict[str, Any]]:
    state = await ensure_auction_state(db)
    if accept:
        return await _finalize_sale_tx(db, player_id, former_team_id, final_price, rtm_used=True)
    if not state.highest_team_id:
        return False, "Original winning team missing.", {}
    return await _finalize_sale_tx(db, player_id, state.highest_team_id, final_price, rtm_used=False)


async def simulate_next_player(db: AsyncSession, set_code: Optional[str] = None) -> Tuple[bool, str, Dict[str, Any]]:
    all_players = await get_all_players_cached(db)
    pool = [p for p in all_players if p["status"] in ("Available", "Unsold")]
    if set_code and set_code != "ALL":
        pool = [p for p in pool if p.get("set_code") == set_code]
    if not pool:
        return False, "No available players remaining in pool.", {}

    player = AuctionNominationHeap(pool).pop()
    if not player:
        return False, "No player to simulate.", {}

    teams = await get_all_teams(db)
    current_bid = float(player["base_price"])
    eligible = [t for t in teams if validate_team_bid_rules(t, player, current_bid)[0]]
    if not eligible:
        return await finalize_hammer(db, player["player_id"], "UNSOLD")

    is_marquee = player["runs"] >= 4000 or player["wickets"] >= 100 or player["strike_rate"] >= 150
    target_ceiling = current_bid * (random.uniform(3.0, 6.5) if is_marquee else random.uniform(1.2, 2.5))
    bidders = random.sample(eligible, min(len(eligible), random.randint(2, 4)))

    winner = bidders[0]
    turn = 0
    while current_bid < target_ceiling and len(bidders) > 1:
        cand = bidders[turn % len(bidders)]
        next_amt = current_bid + binary_search_bid_slab(current_bid)
        if validate_team_bid_rules(cand, player, next_amt)[0]:
            current_bid = next_amt
            winner = cand
        else:
            bidders.remove(cand)
        turn += 1

    # Check RTM simulation (40% match probability)
    state = await ensure_auction_state(db)
    if state.mode == "mega" and player.get("former_team"):
        former = next((t for t in teams if t["short_code"].upper() == player["former_team"].upper()), None)
        if former and former["team_id"] != winner["team_id"] and int(former["rtm_cards"]) > 0:
            if validate_team_bid_rules(former, player, current_bid)[0] and random.random() < 0.4:
                return await _finalize_sale_tx(db, player["player_id"], former["team_id"], current_bid, rtm_used=True)

    return await _finalize_sale_tx(db, player["player_id"], winner["team_id"], current_bid, rtm_used=False)


async def reset_full_auction(db: AsyncSession) -> None:
    state = await ensure_auction_state(db)
    mode = state.mode

    bids = (await db.execute(select(AuctionBid))).scalars().all()
    for b in bids:
        await db.delete(b)

    players = (await db.execute(select(Player))).scalars().all()
    for p in players:
        p.status = "Available"
        p.sold_price = 0.0
        p.team_id = None
        p.accelerated = 0

    teams = (await db.execute(select(Team))).scalars().all()
    for t in teams:
        t.remaining_budget = float(t.total_budget) - float(t.retention_spend or 0.0)
        t.rtm_cards = 0 if mode == "mini" else max(0, 6 - t.retentions_count)

    state.active_player_id = None
    state.current_bid = 0.0
    state.highest_team_id = None
    state.rtm_pending_team_id = None

    await clear_all_franchise_tables(db)
    await db.commit()
    await redis_manager.invalidate_auction_caches()
    await redis_manager.publish_auction_event("AUCTION_RESET", {"mode": mode})
