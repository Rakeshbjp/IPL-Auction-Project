"""
Async Player Service Layer:
- Read-through Redis cache for all 255+ players & pool breakdowns
- Integrates DSA algorithms: Merge Sort, Quick Sort, Binary Search, Trie Autocomplete, Hash Indexing
"""

from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.redis import redis_manager
from app.db.franchise_tables import remove_player_from_all_franchise_tables
from app.db.models import Player, PlayerStat
from app.schemas import PlayerCreate, PlayerStatsUpdate
from dsa.merge_sort import merge_sort
from dsa.quick_sort import quick_sort
from dsa.search import (
    binary_search_price_range,
    build_player_dict_index,
    filter_players_by_role,
    find_player_by_name_in_list,
)
from dsa.trie import PlayerTrie
from dsa.heap_pq import compute_player_impact_score


PLAYERS_CACHE_KEY = "ipl:players:all:v1"


def _serialize_player(p: Player) -> Dict[str, Any]:
    s = p.stats
    d: Dict[str, Any] = {
        "player_id": p.player_id,
        "name": p.name,
        "role": p.role,
        "country": p.country,
        "base_price": float(p.base_price),
        "sold_price": float(p.sold_price or 0.0),
        "status": p.status,
        "set_name": p.set_name,
        "set_code": p.set_code,
        "is_capped": p.is_capped if p.is_capped is not None else 1,
        "is_overseas": p.is_overseas if p.is_overseas is not None else 0,
        "former_team": p.former_team,
        "team_id": p.team_id,
        "team_code": p.team.short_code if p.team else None,
        "team_name": p.team.team_name if p.team else None,
        "matches": s.matches if s else 0,
        "runs": s.runs if s else 0,
        "highest_score": s.highest_score if s else 0,
        "batting_avg": float(s.batting_avg) if s else 0.0,
        "strike_rate": float(s.strike_rate) if s else 0.0,
        "fours": s.fours if s else 0,
        "sixes": s.sixes if s else 0,
        "centuries": s.centuries if s else 0,
        "fifties": s.fifties if s else 0,
        "wickets": s.wickets if s else 0,
        "bowling_economy": float(s.bowling_economy) if s else 0.0,
        "bowling_avg": float(s.bowling_avg) if s else 0.0,
    }
    d["impact_score"] = compute_player_impact_score(d)
    return d


async def get_all_players_cached(db: AsyncSession) -> List[Dict[str, Any]]:
    cached = await redis_manager.get_json(PLAYERS_CACHE_KEY)
    if cached is not None:
        return cached

    stmt = (
        select(Player)
        .options(selectinload(Player.stats), selectinload(Player.team))
        .order_by(Player.player_id.asc())
    )
    res = await db.execute(stmt)
    players = [_serialize_player(p) for p in res.scalars().all()]
    await redis_manager.set_json(PLAYERS_CACHE_KEY, players, ttl=120)
    return players


def compute_pool_summary(all_players: List[Dict[str, Any]]) -> Dict[str, int]:
    capped = [p for p in all_players if p["is_capped"] == 1]
    uncapped = [p for p in all_players if p["is_capped"] == 0]
    return {
        "total": len(all_players),
        "batters": len([p for p in all_players if p["role"] == "Batsman"]),
        "bowlers": len([p for p in all_players if p["role"] == "Bowler"]),
        "allrounders": len([p for p in all_players if p["role"] == "Allrounder"]),
        "wicketkeepers": len([p for p in all_players if p["role"] == "Wicketkeeper"]),
        "capped": len(capped),
        "capped_batters": len([p for p in capped if p["role"] == "Batsman"]),
        "capped_bowlers": len([p for p in capped if p["role"] == "Bowler"]),
        "capped_allrounders": len([p for p in capped if p["role"] == "Allrounder"]),
        "capped_wicketkeepers": len([p for p in capped if p["role"] == "Wicketkeeper"]),
        "uncapped": len(uncapped),
        "uncapped_batters": len([p for p in uncapped if p["role"] == "Batsman"]),
        "uncapped_bowlers": len([p for p in uncapped if p["role"] == "Bowler"]),
        "uncapped_allrounders": len([p for p in uncapped if p["role"] == "Allrounder"]),
        "uncapped_wicketkeepers": len([p for p in uncapped if p["role"] == "Wicketkeeper"]),
    }


async def query_players_with_dsa(
    db: AsyncSession,
    cap: str = "all",
    role: str = "",
    status: str = "",
    search: str = "",
    sort_by: str = "",
    order: str = "desc",
    algo: str = "auto",
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    page: int = 1,
    limit: int = 50,
) -> Dict[str, Any]:
    all_players = await get_all_players_cached(db)
    summary = compute_pool_summary(all_players)

    filtered = list(all_players)

    if search:
        filtered = find_player_by_name_in_list(filtered, search)

    if cap == "capped":
        filtered = [p for p in filtered if p["is_capped"] == 1]
    elif cap == "uncapped":
        filtered = [p for p in filtered if p["is_capped"] == 0]

    if role:
        filtered = filter_players_by_role(filtered, role)

    if status:
        filtered = [p for p in filtered if p["status"].lower() == status.lower()]

    # Binary Search O(log n) price range filter when min/max price is specified
    if min_price is not None or max_price is not None:
        sorted_asc = merge_sort(filtered, key="base_price", descending=False)
        filtered = binary_search_price_range(
            sorted_asc,
            min_price if min_price is not None else 0.0,
            max_price if max_price is not None else 10_000_000_000.0,
        )

    # Smart role-aware default sort key:
    # Batters -> Highest runs first; Bowlers -> Highest wickets first
    clean_sort = sort_by.strip().lower()
    if not clean_sort:
        if role.lower() == "bowler":
            clean_sort = "wickets"
        elif role.lower() in ("batsman", "allrounder", "wicketkeeper"):
            clean_sort = "runs"
        else:
            clean_sort = "base_price"

    descending = order.lower() != "asc"

    # Choose explicit or optimal DSA sorting algorithm
    algo_clean = algo.lower()
    if algo_clean == "quick_sort" or (algo_clean == "auto" and clean_sort in ("batting_avg", "strike_rate", "bowling_economy", "impact_score")):
        used_algo = "Quick Sort (Median-of-3 Pivot Partitioning, O(n log n))"
        sorted_players = quick_sort(filtered, key=clean_sort, descending=descending)
    else:
        used_algo = "Merge Sort (Stable Divide & Conquer, O(n log n))"
        sorted_players = merge_sort(filtered, key=clean_sort, descending=descending)

    total = len(sorted_players)
    start = (page - 1) * limit
    end = start + limit

    return {
        "items": sorted_players[start:end],
        "total": total,
        "page": page,
        "limit": limit,
        "sort_algorithm": used_algo,
        "summary": summary,
    }


async def autocomplete_players_trie(db: AsyncSession, prefix: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Uses O(L) Trie prefix tree for instant autocomplete suggestions."""
    all_players = await get_all_players_cached(db)
    trie = PlayerTrie(all_players)
    return trie.search_prefix(prefix, limit=limit)


async def get_player_by_id(db: AsyncSession, player_id: int) -> Optional[Dict[str, Any]]:
    all_players = await get_all_players_cached(db)
    index = build_player_dict_index(all_players)  # O(1) Hash Map lookup
    return index.get(player_id)


async def create_player(db: AsyncSession, payload: PlayerCreate) -> Dict[str, Any]:
    set_map = {
        "BA1": "Set 1: Capped Batters (BA1)",
        "AL1": "Set 2: Capped All-rounders (AL1)",
        "WK1": "Set 3: Capped Wicketkeepers (WK1)",
        "FA1": "Set 4: Capped Fast Bowlers (FA1)",
        "SP1": "Set 5: Capped Spinners (SP1)",
        "UN1": "Set 6: Uncapped Players (UN1)",
    }
    set_code = payload.set_code.upper()
    is_overseas = 1 if payload.country.strip().lower() != "india" else 0

    player = Player(
        name=payload.name.strip(),
        role=payload.role,
        country=payload.country.strip(),
        base_price=payload.base_price,
        sold_price=0.0,
        status="Available",
        set_code=set_code,
        set_name=set_map.get(set_code, "Set 1: Capped Batters (BA1)"),
        is_capped=payload.is_capped,
        is_overseas=is_overseas,
        former_team=payload.former_team.upper() if payload.former_team else None,
        is_shortlisted=1,
        accelerated=0,
    )
    db.add(player)
    await db.flush()

    stat = PlayerStat(
        player_id=player.player_id,
        matches=payload.matches,
        runs=payload.runs,
        highest_score=payload.highest_score,
        batting_avg=payload.batting_avg,
        strike_rate=payload.strike_rate,
        fours=payload.fours,
        sixes=payload.sixes,
        centuries=payload.centuries,
        fifties=payload.fifties,
        wickets=payload.wickets,
        bowling_economy=payload.bowling_economy,
        bowling_avg=payload.bowling_avg,
    )
    db.add(stat)
    await db.commit()
    await redis_manager.invalidate_auction_caches()

    stmt = select(Player).options(selectinload(Player.stats), selectinload(Player.team)).where(Player.player_id == player.player_id)
    res = await db.execute(stmt)
    return _serialize_player(res.scalar_one())


async def update_player_stats(db: AsyncSession, player_id: int, updates: PlayerStatsUpdate) -> Optional[Dict[str, Any]]:
    stmt = select(Player).options(selectinload(Player.stats), selectinload(Player.team)).where(Player.player_id == player_id)
    res = await db.execute(stmt)
    player = res.scalar_one_or_none()
    if not player or not player.stats:
        return None

    data = updates.model_dump(exclude_none=True)
    for k, v in data.items():
        setattr(player.stats, k, v)

    await db.commit()
    await db.refresh(player)
    await redis_manager.invalidate_auction_caches()
    return _serialize_player(player)


async def delete_player_by_id(db: AsyncSession, player_id: int) -> bool:
    stmt = select(Player).where(Player.player_id == player_id)
    res = await db.execute(stmt)
    player = res.scalar_one_or_none()
    if not player:
        return False

    await remove_player_from_all_franchise_tables(db, player_id)
    await db.delete(player)
    await db.commit()
    await redis_manager.invalidate_auction_caches()
    return True
