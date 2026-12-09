"""
Synchronizes the 10 dedicated Supabase franchise squad tables
(csk_players, mi_players, rcb_players, kkr_players, rr_players,
 srh_players, gt_players, lsg_players, dc_players, pbks_players)
within the same Async SQLAlchemy transaction when PostgreSQL tables exist.
"""

from typing import Optional
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Player

TEAM_CODES = ("csk", "mi", "rcb", "kkr", "rr", "srh", "gt", "lsg", "dc", "pbks")


async def _franchise_table_exists(db: AsyncSession, table_name: str) -> bool:
    if not settings.is_postgres:
        return False
    res = await db.execute(
        text(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = :tname LIMIT 1"
        ),
        {"tname": table_name},
    )
    return res.scalar_one_or_none() is not None


async def remove_player_from_all_franchise_tables(db: AsyncSession, player_id: int) -> None:
    if not settings.is_postgres:
        return
    for code in TEAM_CODES:
        tbl = f"{code}_players"
        if await _franchise_table_exists(db, tbl):
            await db.execute(
                text(f"DELETE FROM {tbl} WHERE player_id = :pid"),
                {"pid": player_id},
            )


async def sync_player_to_franchise_table(
    db: AsyncSession,
    team_code: str,
    player: Player,
    sold_price: float,
) -> None:
    if not settings.is_postgres:
        return
    clean_code = team_code.strip().lower()
    if clean_code not in TEAM_CODES:
        return

    # Clean from any other team table first
    await remove_player_from_all_franchise_tables(db, player.player_id)

    tbl = f"{clean_code}_players"
    if not await _franchise_table_exists(db, tbl):
        return

    s = player.stats
    await db.execute(
        text(f"""
        INSERT INTO {tbl} (
            player_id, name, role, country, sold_price, matches, runs,
            highest_score, batting_avg, strike_rate, fours, sixes,
            wickets, bowling_economy, bowling_avg
        ) VALUES (
            :player_id, :name, :role, :country, :sold_price, :matches, :runs,
            :highest_score, :batting_avg, :strike_rate, :fours, :sixes,
            :wickets, :bowling_economy, :bowling_avg
        )
        ON CONFLICT (player_id) DO UPDATE SET
            sold_price = EXCLUDED.sold_price,
            matches = EXCLUDED.matches,
            runs = EXCLUDED.runs,
            highest_score = EXCLUDED.highest_score,
            batting_avg = EXCLUDED.batting_avg,
            strike_rate = EXCLUDED.strike_rate,
            fours = EXCLUDED.fours,
            sixes = EXCLUDED.sixes,
            wickets = EXCLUDED.wickets,
            bowling_economy = EXCLUDED.bowling_economy,
            bowling_avg = EXCLUDED.bowling_avg
        """),
        {
            "player_id": player.player_id,
            "name": player.name,
            "role": player.role,
            "country": player.country,
            "sold_price": float(sold_price),
            "matches": s.matches if s else 0,
            "runs": s.runs if s else 0,
            "highest_score": s.highest_score if s else 0,
            "batting_avg": float(s.batting_avg) if s else 0.0,
            "strike_rate": float(s.strike_rate) if s else 0.0,
            "fours": s.fours if s else 0,
            "sixes": s.sixes if s else 0,
            "wickets": s.wickets if s else 0,
            "bowling_economy": float(s.bowling_economy) if s else 0.0,
            "bowling_avg": float(s.bowling_avg) if s else 0.0,
        },
    )


async def clear_all_franchise_tables(db: AsyncSession) -> None:
    if not settings.is_postgres:
        return
    for code in TEAM_CODES:
        tbl = f"{code}_players"
        if await _franchise_table_exists(db, tbl):
            await db.execute(text(f"DELETE FROM {tbl}"))
