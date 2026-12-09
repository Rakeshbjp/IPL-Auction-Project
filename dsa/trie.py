"""
Trie (Prefix Tree) Implementation for Fast Player Autocomplete
Time Complexity: O(L) insertion & O(L + K) prefix lookup, where L = prefix length.
"""

from typing import List, Dict, Any, Set


class _TrieNode:
    __slots__ = ("children", "player_ids")

    def __init__(self) -> None:
        self.children: Dict[str, "_TrieNode"] = {}
        self.player_ids: Set[int] = set()


class PlayerTrie:
    """
    Indexes player full names and individual name tokens (e.g., 'Kohli', 'Virat')
    for instant prefix autocomplete in the roster search and nomination bar.
    """

    def __init__(self, players: List[Dict[str, Any]] | None = None) -> None:
        self.root = _TrieNode()
        self.players_by_id: Dict[int, Dict[str, Any]] = {}
        if players:
            self.build(players)

    def build(self, players: List[Dict[str, Any]]) -> None:
        self.root = _TrieNode()
        self.players_by_id.clear()
        for player in players:
            pid = player.get("player_id")
            name = (player.get("name") or "").strip()
            if pid is None or not name:
                continue
            self.players_by_id[int(pid)] = player
            # Index full string and every word token so searching "Kohli" finds "Virat Kohli"
            tokens = [name.lower(), *name.lower().split()]
            for token in tokens:
                self._insert_token(token, int(pid))

    def _insert_token(self, token: str, player_id: int) -> None:
        node = self.root
        for ch in token:
            if ch not in node.children:
                node.children[ch] = _TrieNode()
            node = node.children[ch]
            node.player_ids.add(player_id)

    def search_prefix(self, prefix: str, limit: int = 10) -> List[Dict[str, Any]]:
        clean = prefix.strip().lower()
        if not clean:
            return []

        node = self.root
        for ch in clean:
            if ch not in node.children:
                return []
            node = node.children[ch]

        matches = [
            self.players_by_id[pid]
            for pid in node.player_ids
            if pid in self.players_by_id
        ]
        # Rank higher base price / runs first among matched candidates
        matches.sort(
            key=lambda p: (
                float(p.get("base_price", 0.0)),
                int(p.get("runs", 0)) + 20 * int(p.get("wickets", 0)),
            ),
            reverse=True,
        )
        return matches[:limit]
