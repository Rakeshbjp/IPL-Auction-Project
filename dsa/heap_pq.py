"""
Binary Heap / Priority Queue Algorithms for IPL Auction Analytics & Nomination Order
Time Complexity: O(n log k) for Top-K selection, O(log n) push/pop for queue scheduling.
"""

import heapq
from typing import List, Dict, Any, Tuple


def compute_player_impact_score(player: Dict[str, Any]) -> float:
    """
    Calculates an overall IPL auction impact rating combining batting,
    bowling, strike rate, economy discipline, and experience.
    """
    matches = float(player.get("matches") or 0)
    runs = float(player.get("runs") or 0)
    bat_avg = float(player.get("batting_avg") or 0.0)
    sr = float(player.get("strike_rate") or 0.0)
    wickets = float(player.get("wickets") or 0)
    econ = float(player.get("bowling_economy") or 0.0)
    capped_bonus = 15.0 if int(player.get("is_capped", 1)) == 1 else 0.0

    batting_score = (runs * 0.04) + (bat_avg * 1.1) + (max(0.0, sr - 100.0) * 0.45)
    bowling_bonus = (wickets * 2.4) + (max(0.0, 9.5 - econ) * 4.0 if wickets >= 5 and econ > 0 else 0.0)
    experience = min(matches, 250.0) * 0.2

    return round(batting_score + bowling_bonus + experience + capped_bonus, 2)


def get_top_k_value_players_heap(
    players: List[Dict[str, Any]],
    k: int = 10,
    max_budget: float | None = None,
) -> List[Dict[str, Any]]:
    """
    Uses a Min-Heap of fixed size k (O(n log k)) to find top value-for-money players
    (Impact Score normalized by Base Price in Crores).
    """
    if k <= 0 or not players:
        return []

    min_heap: List[Tuple[float, int, Dict[str, Any]]] = []

    for idx, p in enumerate(players):
        base_price = float(p.get("base_price") or 2_000_000.0)
        if max_budget is not None and base_price > max_budget:
            continue

        impact = compute_player_impact_score(p)
        price_crores = max(base_price / 10_000_000.0, 0.2)
        value_ratio = round(impact / price_crores, 2)

        enriched = {
            **p,
            "impact_score": impact,
            "value_per_crore": value_ratio,
        }

        entry = (value_ratio, -int(p.get("player_id", idx)), enriched)
        if len(min_heap) < k:
            heapq.heappush(min_heap, entry)
        elif value_ratio > min_heap[0][0]:
            heapq.heapreplace(min_heap, entry)

    # Extract highest value first
    top_items = sorted(min_heap, key=lambda x: (x[0], x[1]), reverse=True)
    return [item[2] for item in top_items]


class AuctionNominationHeap:
    """
    Priority Queue scheduling player presentation order:
    1) Available players ordered before Unsold players (end-of-auction round only).
    2) Capped Marquee players prioritized by Set Order & Base Price.
    """

    SET_PRIORITY = {"BA1": 1, "AL1": 2, "WK1": 3, "FA1": 4, "SP1": 5, "UN1": 6}

    def __init__(self, players: List[Dict[str, Any]] | None = None) -> None:
        self._heap: List[Tuple[int, int, float, int, Dict[str, Any]]] = []
        if players:
            for p in players:
                self.push(p)

    def push(self, player: Dict[str, Any]) -> None:
        status = player.get("status", "Available")
        round_tier = 0 if status == "Available" else 1
        set_rank = self.SET_PRIORITY.get(str(player.get("set_code", "BA1")), 9)
        base_desc = -float(player.get("base_price") or 0.0)
        pid = int(player.get("player_id") or 0)
        heapq.heappush(self._heap, (round_tier, set_rank, base_desc, pid, player))

    def pop(self) -> Dict[str, Any] | None:
        if not self._heap:
            return None
        return heapq.heappop(self._heap)[4]

    def peek_all_ordered(self) -> List[Dict[str, Any]]:
        return [item[4] for item in sorted(self._heap)]
