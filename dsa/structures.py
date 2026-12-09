"""
Classical Linear Data Structures tailored for Live IPL Auction Workflows:
- BidHistoryStack (LIFO): tracks live paddle raises & supports Bid Undo/Rollback.
- AuctionPlayerQueue (FIFO Deque): feeds Available players first, moving initial Unsold
  players strictly to the rear for end-of-auction re-bidding.
"""

from collections import deque
from typing import Deque, Dict, Any, List, Optional


class BidHistoryStack:
    """LIFO Stack for live paddle raises during a player's auction."""

    def __init__(self) -> None:
        self._stack: List[Dict[str, Any]] = []

    def push(self, team_id: int, team_code: str, bid_amount: float) -> None:
        self._stack.append({
            "team_id": team_id,
            "team_code": team_code,
            "bid_amount": bid_amount,
        })

    def pop(self) -> Optional[Dict[str, Any]]:
        return self._stack.pop() if self._stack else None

    def peek(self) -> Optional[Dict[str, Any]]:
        return self._stack[-1] if self._stack else None

    def to_list(self) -> List[Dict[str, Any]]:
        return list(reversed(self._stack))

    def __len__(self) -> int:
        return len(self._stack)


class AuctionPlayerQueue:
    """
    Double-ended Queue (Deque) preserving official IPL presentation order:
    - Regular 'Available' players dequeued from the front (popleft).
    - Players passed as 'Unsold' are rotated to the end-of-auction queue so
      initial unsold players only return after all initial available rounds finish.
    """

    def __init__(self, players: List[Dict[str, Any]] | None = None) -> None:
        self.available_queue: Deque[Dict[str, Any]] = deque()
        self.unsold_end_queue: Deque[Dict[str, Any]] = deque()
        if players:
            for p in players:
                if p.get("status") == "Available":
                    self.available_queue.append(p)
                elif p.get("status") == "Unsold":
                    self.unsold_end_queue.append(p)

    def next_player(self) -> Optional[Dict[str, Any]]:
        if self.available_queue:
            return self.available_queue.popleft()
        if self.unsold_end_queue:
            return self.unsold_end_queue.popleft()
        return None

    def mark_unsold_for_end(self, player: Dict[str, Any]) -> None:
        self.unsold_end_queue.append(player)

    def remaining_count(self) -> int:
        return len(self.available_queue) + len(self.unsold_end_queue)
