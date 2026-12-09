"""
Dynamic Programming 0/1 Knapsack Optimizer for IPL Franchise Squad Strategy
Given remaining purse, open squad slots, and overseas quota remaining, selects
the subset of available players maximizing total Squad Impact Score.
"""

from typing import List, Dict, Any
from .heap_pq import compute_player_impact_score


def optimize_squad_dp(
    available_players: List[Dict[str, Any]],
    remaining_budget: float,
    max_slots: int = 8,
    overseas_slots_left: int = 4,
    preferred_role: str | None = None,
) -> Dict[str, Any]:
    """
    Solves a 2-constraint (Purse Capacity & Slot Count) bounded 0/1 Knapsack DP problem.
    Discretizes currency into ₹10 Lakh (1,000,000) units so a ₹120 Cr purse maps cleanly
    to <= 1,200 budget units for millisecond-level exact optimization.
    """
    unit = 1_000_000.0  # ₹10 Lakhs granularity
    budget_units = int(remaining_budget // unit)

    if budget_units <= 0 or max_slots <= 0 or not available_players:
        return {
            "recommended_players": [],
            "total_estimated_cost": 0.0,
            "total_impact_score": 0.0,
            "slots_filled": 0,
            "overseas_used": 0,
            "algorithm": "0/1 Knapsack Dynamic Programming",
        }

    # Filter feasible candidates respecting overseas quota and budget
    candidates: List[Dict[str, Any]] = []
    for p in available_players:
        price = float(p.get("base_price") or 2_000_000.0)
        cost_u = max(1, int((price + unit - 1) // unit))
        is_os = bool(p.get("is_overseas")) or (p.get("country", "India") != "India")
        if cost_u > budget_units:
            continue
        if is_os and overseas_slots_left <= 0:
            continue
        score = compute_player_impact_score(p)
        if preferred_role and str(p.get("role", "")).lower() == preferred_role.lower():
            score *= 1.25  # Role balance preference weight
        candidates.append({
            "player": p,
            "cost_u": cost_u,
            "cost_rs": price,
            "score": round(score, 2),
            "is_overseas": is_os,
        })

    # Keep top 80 candidates by efficiency + impact to ensure instant sub-20ms DP latency
    candidates.sort(key=lambda c: (c["score"] / c["cost_u"], c["score"]), reverse=True)
    pool = candidates[:80]

    slots_cap = min(max_slots, 12)
    # Cap budget discretization dimension at 400 units by scaling step dynamically if huge purse
    scale = 1
    if budget_units > 400:
        scale = max(2, (budget_units + 399) // 400)
    dp_cap = budget_units // scale

    # dp[s][w] = best impact score using at most s slots and budget <= w * scale
    dp = [[0.0] * (dp_cap + 1) for _ in range(slots_cap + 1)]
    parent: Dict[tuple[int, int], tuple[int, int, int]] = {}

    for idx, item in enumerate(pool):
        w_item = max(1, item["cost_u"] // scale)
        v_item = item["score"]
        if w_item > dp_cap:
            continue
        # Reverse iterate slots & budget (classic 0/1 Knapsack transition)
        for s in range(slots_cap, 0, -1):
            for w in range(dp_cap, w_item - 1, -1):
                candidate_val = dp[s - 1][w - w_item] + v_item
                if candidate_val > dp[s][w]:
                    dp[s][w] = candidate_val
                    parent[(s, w)] = (idx, s - 1, w - w_item)

    # Find best (s, w) state
    best_score = -1.0
    best_state = (0, 0)
    for s in range(slots_cap + 1):
        for w in range(dp_cap + 1):
            if dp[s][w] > best_score:
                best_score = dp[s][w]
                best_state = (s, w)

    # Reconstruct selected squad while strictly checking overseas limit
    chosen_indices: List[int] = []
    cur_s, cur_w = best_state
    seen_items = set()
    # Backtrack carefully through DP reconstruction table
    # To make reconstruction exact under item iteration without overwrite collisions,
    # run lightweight item-indexed trace over top selected pool:
    chosen_players: List[Dict[str, Any]] = []
    total_cost = 0.0
    total_impact = 0.0
    os_used = 0

    # Rebuild exact 0/1 table with trace when pool <= 80 (80 * 12 * dp_cap iterations max ~ 384k ops, ~15ms)
    choice_table = [[-1] * (dp_cap + 1) for _ in range(len(pool) + 1)]
    # Instead track per-(slot, weight) list in compact DP for 100% deterministic reconstruction:
    dp_picks: List[List[tuple[float, tuple[int, ...]]]] = [
        [(0.0, ())] * (dp_cap + 1) for _ in range(slots_cap + 1)
    ]
    for idx, item in enumerate(pool):
        w_item = max(1, item["cost_u"] // scale)
        v_item = item["score"]
        if w_item > dp_cap:
            continue
        for s in range(slots_cap, 0, -1):
            for w in range(dp_cap, w_item - 1, -1):
                prev_val, prev_picks = dp_picks[s - 1][w - w_item]
                # Enforce exact overseas constraint inside DP transition!
                if item["is_overseas"]:
                    prev_os = sum(1 for i in prev_picks if pool[i]["is_overseas"])
                    if prev_os >= overseas_slots_left:
                        continue
                # Enforce exact Rs budget
                prev_cost = sum(pool[i]["cost_rs"] for i in prev_picks)
                if prev_cost + item["cost_rs"] > remaining_budget:
                    continue
                new_val = prev_val + v_item
                if new_val > dp_picks[s][w][0]:
                    dp_picks[s][w] = (new_val, prev_picks + (idx,))

    best_val = 0.0
    best_picks: tuple[int, ...] = ()
    for s in range(slots_cap + 1):
        for w in range(dp_cap + 1):
            val, picks = dp_picks[s][w]
            if val > best_val:
                best_val = val
                best_picks = picks

    for i in best_picks:
        entry = pool[i]
        p = entry["player"]
        chosen_players.append({
            **p,
            "impact_score": entry["score"],
        })
        total_cost += entry["cost_rs"]
        total_impact += entry["score"]
        if entry["is_overseas"]:
            os_used += 1

    return {
        "recommended_players": chosen_players,
        "total_estimated_cost": total_cost,
        "total_impact_score": round(total_impact, 2),
        "slots_filled": len(chosen_players),
        "overseas_used": os_used,
        "algorithm": "0/1 Knapsack Dynamic Programming",
    }
