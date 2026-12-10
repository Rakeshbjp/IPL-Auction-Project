"""
Data Processing & Visual Analytics Service (Pandas + NumPy + Binary Heap Top-K):
Produces aggregated Recharts-ready JSON telemetry for the Next.js dashboard.
"""

import operator
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import redis_manager
from app.services.player_service import get_all_players_cached
from app.services.team_service import get_all_teams
from dsa.heap_pq import get_top_k_value_players_heap


ANALYTICS_CACHE_KEY = "ipl:analytics:overview:v1"


async def get_analytics_overview(db: AsyncSession) -> Dict[str, Any]:
    cached = await redis_manager.get_json(ANALYTICS_CACHE_KEY)
    if cached is not None:
        return cached

    players = await get_all_players_cached(db)
    teams = await get_all_teams(db)

    df = pd.DataFrame(players)
    if df.empty:
        return {
            "franchise_purse_chart": [],
            "role_distribution_chart": [],
            "price_tier_chart": [],
            "top_value_players": [],
            "numpy_benchmarks": {},
        }

    df["strike_rate"] = pd.to_numeric(df["strike_rate"], errors="coerce").fillna(0.0)
    df["base_price"] = pd.to_numeric(df["base_price"], errors="coerce").fillna(0.0)
    df["runs"] = pd.to_numeric(df["runs"], errors="coerce").fillna(0)
    df["wickets"] = pd.to_numeric(df["wickets"], errors="coerce").fillna(0)
    df["is_capped"] = pd.to_numeric(df["is_capped"], errors="coerce").fillna(1).astype(int)

    # Pandas Aggregation: Role x Capped vs Uncapped
    df["category"] = np.where(df["is_capped"] == 1, "Capped", "Uncapped")
    role_grp = (
        df.groupby(["role", "category"], as_index=False)
        .agg(
            player_count=("player_id", "count"),
            avg_base_price_cr=("base_price", lambda s: round(float(s.mean()) / 10_000_000.0, 2)),
            total_runs=("runs", "sum"),
            total_wickets=("wickets", "sum"),
        )
    )
    role_chart: List[Dict[str, Any]] = []
    for role_name in ["Batsman", "Bowler", "Allrounder", "Wicketkeeper"]:
        sub = role_grp[role_grp["role"] == role_name]
        capped_cnt = int(sub[sub["category"] == "Capped"]["player_count"].sum())
        uncapped_cnt = int(sub[sub["category"] == "Uncapped"]["player_count"].sum())
        role_chart.append({
            "role": role_name,
            "capped": capped_cnt,
            "uncapped": uncapped_cnt,
            "total": capped_cnt + uncapped_cnt,
        })

    # Base Price Tier Distribution (Crores & Lakhs)
    tier_bins = [
        ("₹2.00 Cr", (df["base_price"] >= 20_000_000.0)),
        ("₹1.50 Cr", (df["base_price"] == 15_000_000.0)),
        ("₹1.00 Cr", (df["base_price"] == 10_000_000.0)),
        ("₹75 L", (df["base_price"] == 7_500_000.0)),
        ("₹50 L", (df["base_price"] == 5_000_000.0)),
        ("₹20-40 L", (df["base_price"] < 5_000_000.0)),
    ]
    price_tier_chart = [
        {"tier": label, "count": operator.index(np.count_nonzero(mask.to_numpy()))}
        for label, mask in tier_bins
    ]

    # Franchise Purse Bar Chart (in ₹ Crores)
    franchise_purse_chart = [
        {
            "team": t["short_code"],
            "remaining_cr": round(float(t["remaining_budget"]) / 10_000_000.0, 2),
            "retention_cr": round(float(t["retention_spend"]) / 10_000_000.0, 2),
            "auction_spent_cr": round(max(0.0, float(t["spent_budget"]) - float(t["retention_spend"])) / 10_000_000.0, 2),
            "squad_size": int(t["total_squad_size"]),
        }
        for t in teams
    ]

    # NumPy Benchmarks across registered player base
    sr_arr = df["strike_rate"].astype(float).to_numpy()
    bp_arr = df["base_price"].astype(float).to_numpy() / 10_000_000.0
    numpy_benchmarks = {
        "mean_strike_rate": round(float(np.mean(sr_arr)), 2),
        "p90_strike_rate": round(float(np.percentile(sr_arr, 90)), 2),
        "mean_base_price_cr": round(float(np.mean(bp_arr)), 2),
        "total_league_base_value_cr": round(float(np.sum(bp_arr)), 2),
    }

    # Top-K Value Steals via Min-Heap (O(n log k))
    top_value = get_top_k_value_players_heap(
        [p for p in players if p["status"] == "Available"],
        k=10,
    )

    payload = {
        "franchise_purse_chart": franchise_purse_chart,
        "role_distribution_chart": role_chart,
        "price_tier_chart": price_tier_chart,
        "top_value_players": top_value,
        "numpy_benchmarks": numpy_benchmarks,
    }
    await redis_manager.set_json(ANALYTICS_CACHE_KEY, payload, ttl=90)
    return payload


async def get_top_value_picks(db: AsyncSession, k: int = 10, max_budget: Optional[float] = None) -> List[Dict[str, Any]]:
    players = await get_all_players_cached(db)
    available = [p for p in players if p["status"] == "Available"]
    return get_top_k_value_players_heap(available, k=k, max_budget=max_budget)
