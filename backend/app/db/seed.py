"""
Idempotent Database Seeding & RBAC Account Initialization.
Populates teams, 255 real IPL players (if empty), default AuctionState, and
role-based demo user accounts safely on first startup without overwriting existing Supabase live data.
"""

import sys
from pathlib import Path
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import ROOT_DIR
from app.core.security import hash_password
from app.db.models import AuctionState, Player, PlayerStat, Team, User

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


async def seed_database_if_needed(db: AsyncSession) -> None:
    # 1. Seed 10 Teams if empty
    team_count = (await db.execute(select(func.count(Team.team_id)))).scalar() or 0
    if team_count == 0:
        from seed_data import INITIAL_TEAMS
        for t in INITIAL_TEAMS:
            db.add(
                Team(
                    team_name=t["team_name"],
                    short_code=t["short_code"],
                    primary_color=t.get("primary_color", "#FDB913"),
                    secondary_color=t.get("secondary_color", "#000000"),
                    total_budget=t["total_budget"],
                    remaining_budget=t["remaining_budget"],
                    retention_spend=t.get("retention_spend", 0.0),
                    retentions_count=t.get("retentions_count", 0),
                    rtm_cards=t.get("rtm_cards", 6),
                    retained_names=t.get("retained_names", ""),
                    min_squad_size=t.get("min_squad_size", 18),
                    max_squad_size=t.get("max_squad_size", 25),
                    max_overseas=t.get("max_overseas", 8),
                )
            )
        await db.commit()

    # 2. Seed Players + Stats if empty
    player_count = (await db.execute(select(func.count(Player.player_id)))).scalar() or 0
    if player_count == 0:
        from seed_data import INITIAL_PLAYERS
        for p in INITIAL_PLAYERS:
            is_os = 1 if p.get("country", "India") != "India" else 0
            is_cap = 1 if p.get("is_capped", True) else 0
            pl = Player(
                name=p["name"],
                role=p["role"],
                country=p.get("country", "India"),
                base_price=p["base_price"],
                sold_price=0.0,
                status="Available",
                set_name=p.get("set_name", "Set 1: Capped Batters (BA1)"),
                set_code=p.get("set_code", "BA1"),
                is_capped=is_cap,
                is_overseas=is_os,
                former_team=p.get("former_team"),
                is_shortlisted=1,
                accelerated=0,
            )
            db.add(pl)
            await db.flush()
            st = p.get("stats", {})
            db.add(
                PlayerStat(
                    player_id=pl.player_id,
                    matches=st.get("matches", 0),
                    runs=st.get("runs", 0),
                    highest_score=st.get("highest_score", 0),
                    batting_avg=st.get("batting_avg", 0.0),
                    strike_rate=st.get("strike_rate", 0.0),
                    fours=st.get("fours", 0),
                    sixes=st.get("sixes", 0),
                    centuries=st.get("centuries", 0),
                    fifties=st.get("fifties", 0),
                    wickets=st.get("wickets", 0),
                    bowling_economy=st.get("bowling_economy", 0.0),
                    bowling_avg=st.get("bowling_avg", 0.0),
                )
            )
        await db.commit()

    # 3. Ensure singleton AuctionState exists
    state_count = (await db.execute(select(func.count(AuctionState.id)))).scalar() or 0
    if state_count == 0:
        db.add(AuctionState(id=1, mode="mega", current_bid=0.0))
        await db.commit()

    # 4. Seed RBAC Demo Users if empty
    user_count = (await db.execute(select(func.count(User.user_id)))).scalar() or 0
    if user_count == 0:
        teams = (await db.execute(select(Team))).scalars().all()
        admin_pw = hash_password("ipladmin2026")
        auc_pw = hash_password("auction2026")
        fran_pw = hash_password("franchise2026")
        view_pw = hash_password("viewer2026")

        db.add(User(email="admin@ipl.local", hashed_password=admin_pw, full_name="BCCI Admin", role="admin"))
        db.add(User(email="auctioneer@ipl.local", hashed_password=auc_pw, full_name="Mallika Sagar (Auctioneer)", role="auctioneer"))
        db.add(User(email="viewer@ipl.local", hashed_password=view_pw, full_name="Broadcast Viewer", role="viewer"))

        for t in teams:
            db.add(
                User(
                    email=f"{t.short_code.lower()}@ipl.local",
                    hashed_password=fran_pw,
                    full_name=f"{t.team_name} Desk",
                    role="franchise",
                    team_id=t.team_id,
                )
            )
        await db.commit()
