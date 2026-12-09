"""
Search and Filtering Utilities
Topics: Lists, Dictionaries, Loops, Linear Search & Hash Indexing

Used in IPL Auction Project for:
- Boss Question 2: Show only bowlers (or batsmen, allrounders, wicketkeepers)
- Boss Question 3: Find Virat Kohli (search any player by full or partial name)
"""

from typing import List, Dict, Any, Optional


def find_player_by_name_in_list(players: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
    """
    Searches a list of player dictionaries by name using loops and string comparison.
    Performs case-insensitive substring matching.
    
    Parameters:
        players (List[Dict[str, Any]]): List of player dictionaries.
        query (str): Search string (e.g., 'Virat', 'Kohli', 'Bumrah').
        
    Returns:
        List[Dict[str, Any]]: Matching players list.
    """
    query_clean = query.strip().lower()
    matches: List[Dict[str, Any]] = []

    # Demonstrates Python 'for' loop over player list
    for player in players:
        player_name = player.get("name", "").lower()
        if query_clean in player_name:
            matches.append(player)

    return matches


def build_player_dict_index(players: List[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
    """
    Builds a dictionary hash index from player_id -> player dictionary.
    Demonstrates O(1) dictionary key-value lookups.
    """
    index: Dict[int, Dict[str, Any]] = {}
    for player in players:
        pid = player.get("player_id")
        if pid:
            index[pid] = player
    return index


def filter_players_by_role(players: List[Dict[str, Any]], role: str) -> List[Dict[str, Any]]:
    """
    Filters player dictionaries by role (e.g., 'Bowler', 'Batsman', 'Allrounder', 'Wicketkeeper').
    Demonstrates filtering with Python loops and conditional statements.
    """
    role_clean = role.strip().lower()
    filtered: List[Dict[str, Any]] = []

    for player in players:
        player_role = player.get("role", "").strip().lower()
        if role_clean == player_role or (role_clean in player_role):
            filtered.append(player)

    return filtered


def binary_search_price_range(
    sorted_players_asc: List[Dict[str, Any]],
    min_price: float,
    max_price: float,
) -> List[Dict[str, Any]]:
    """
    Finds all players within [min_price, max_price] using O(log n) Binary Search
    bounds on an ascending base_price-sorted player list.
    """
    n = len(sorted_players_asc)
    if n == 0 or min_price > max_price:
        return []

    # Lower bound: first index where base_price >= min_price
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi) // 2
        if float(sorted_players_asc[mid].get("base_price", 0.0)) < min_price:
            lo = mid + 1
        else:
            hi = mid
    left_idx = lo

    # Upper bound: first index where base_price > max_price
    lo, hi = left_idx, n
    while lo < hi:
        mid = (lo + hi) // 2
        if float(sorted_players_asc[mid].get("base_price", 0.0)) <= max_price:
            lo = mid + 1
        else:
            hi = mid
    right_idx = lo

    return sorted_players_asc[left_idx:right_idx]


def binary_search_bid_slab(current_bid: float) -> float:
    """
    Determines the official BCCI bid increment slab using Binary Search
    over sorted threshold brackets in O(log S) time.
    """
    # (upper_exclusive_threshold, increment_amount)
    slabs = (
        (10_000_000.0, 1_000_000.0),     # < 1 Cr -> +10L
        (20_000_000.0, 2_000_000.0),     # 1 Cr - 2 Cr -> +20L
        (50_000_000.0, 2_500_000.0),     # 2 Cr - 5 Cr -> +25L
        (100_000_000.0, 5_000_000.0),    # 5 Cr - 10 Cr -> +50L
    )
    lo, hi = 0, len(slabs)
    while lo < hi:
        mid = (lo + hi) // 2
        if current_bid < slabs[mid][0]:
            hi = mid
        else:
            lo = mid + 1
    return slabs[lo][1] if lo < len(slabs) else 10_000_000.0
