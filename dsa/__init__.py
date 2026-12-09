"""
Data Structures and Algorithms package for IPL Auction System.
Includes:
- Merge Sort (O(n log n) stable divide & conquer)
- Quick Sort (O(n log n) median-of-three pivot partitioning)
- Binary Search (O(log n) price range & BCCI bid slab lookup)
- Trie Prefix Tree (O(L) player autocomplete search)
- Binary Heap / Priority Queue (O(n log k) Top-K Value Steals & Nomination PQ)
- Dynamic Programming 0/1 Knapsack (Optimal Purse-Constrained Squad Recommender)
- Stack & Deque (LIFO Bid History Undo & FIFO Unsold-at-End Queue)
- Hash Map Index & Linear Filters
"""

from .merge_sort import merge_sort
from .quick_sort import quick_sort
from .search import (
    find_player_by_name_in_list,
    filter_players_by_role,
    build_player_dict_index,
    binary_search_price_range,
    binary_search_bid_slab,
)
from .trie import PlayerTrie
from .heap_pq import (
    compute_player_impact_score,
    get_top_k_value_players_heap,
    AuctionNominationHeap,
)
from .knapsack_dp import optimize_squad_dp
from .structures import BidHistoryStack, AuctionPlayerQueue

__all__ = [
    "merge_sort",
    "quick_sort",
    "find_player_by_name_in_list",
    "filter_players_by_role",
    "build_player_dict_index",
    "binary_search_price_range",
    "binary_search_bid_slab",
    "PlayerTrie",
    "compute_player_impact_score",
    "get_top_k_value_players_heap",
    "AuctionNominationHeap",
    "optimize_squad_dp",
    "BidHistoryStack",
    "AuctionPlayerQueue",
]
