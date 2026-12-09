"""
SQLAlchemy 2.0 ORM Models for TATA IPL Auction Platform.
Includes core relational IPL tables (teams, players, player_stats, auction_bids),
security tables (users, refresh_tokens), and distributed auction state persistence
(auction_state, idempotency_keys).
"""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Team(Base):
    __tablename__ = "teams"

    team_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    short_code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    primary_color: Mapped[str] = mapped_column(String(20), default="#FDB913")
    secondary_color: Mapped[str] = mapped_column(String(20), default="#000000")
    total_budget: Mapped[float] = mapped_column(Numeric(15, 2), default=1200000000.00, nullable=False)
    remaining_budget: Mapped[float] = mapped_column(Numeric(15, 2), default=1200000000.00, nullable=False)
    retention_spend: Mapped[float] = mapped_column(Numeric(15, 2), default=0.00, nullable=False)
    retentions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rtm_cards: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    retained_names: Mapped[str] = mapped_column(Text, default="")
    min_squad_size: Mapped[int] = mapped_column(Integer, default=18, nullable=False)
    max_squad_size: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    max_overseas: Mapped[int] = mapped_column(Integer, default=8, nullable=False)

    players: Mapped[List["Player"]] = relationship("Player", back_populates="team")
    bids: Mapped[List["AuctionBid"]] = relationship("AuctionBid", back_populates="team", cascade="all, delete-orphan")


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (
        Index("ix_players_pool_filter", "status", "is_capped", "role"),
    )

    player_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    country: Mapped[str] = mapped_column(String(50), default="India", nullable=False)
    base_price: Mapped[float] = mapped_column(Numeric(15, 2), nullable=False, index=True)
    sold_price: Mapped[float] = mapped_column(Numeric(15, 2), default=0.00)
    status: Mapped[str] = mapped_column(String(30), default="Available", nullable=False, index=True)
    set_name: Mapped[str] = mapped_column(String(100), default="Set 1: Capped Batters (BA1)")
    set_code: Mapped[str] = mapped_column(String(10), default="BA1", index=True)
    is_capped: Mapped[int] = mapped_column(Integer, default=1, index=True)
    is_overseas: Mapped[int] = mapped_column(Integer, default=0)
    former_team: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    is_shortlisted: Mapped[int] = mapped_column(Integer, default=1)
    accelerated: Mapped[int] = mapped_column(Integer, default=0)
    team_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("teams.team_id", ondelete="SET NULL"), nullable=True, index=True
    )

    team: Mapped[Optional["Team"]] = relationship("Team", back_populates="players")
    stats: Mapped[Optional["PlayerStat"]] = relationship(
        "PlayerStat", back_populates="player", uselist=False, cascade="all, delete-orphan"
    )
    bids: Mapped[List["AuctionBid"]] = relationship(
        "AuctionBid", back_populates="player", cascade="all, delete-orphan"
    )


class PlayerStat(Base):
    __tablename__ = "player_stats"

    stat_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("players.player_id", ondelete="CASCADE"), unique=True, nullable=False
    )
    matches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    highest_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    batting_avg: Mapped[float] = mapped_column(Numeric(6, 2), default=0.00, nullable=False)
    strike_rate: Mapped[float] = mapped_column(Numeric(6, 2), default=0.00, nullable=False)
    fours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sixes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    centuries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fifties: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    bowling_economy: Mapped[float] = mapped_column(Numeric(5, 2), default=0.00, nullable=False)
    bowling_avg: Mapped[float] = mapped_column(Numeric(6, 2), default=0.00, nullable=False)

    player: Mapped["Player"] = relationship("Player", back_populates="stats")


class AuctionBid(Base):
    __tablename__ = "auction_bids"
    __table_args__ = (
        Index("ix_auction_bids_player_time", "player_id", "bid_time"),
    )

    bid_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("players.player_id", ondelete="CASCADE"), nullable=False
    )
    team_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.team_id", ondelete="CASCADE"), nullable=False
    )
    bid_amount: Mapped[float] = mapped_column(Numeric(15, 2), nullable=False)
    bid_time: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=_utcnow_naive)

    player: Mapped["Player"] = relationship("Player", back_populates="bids")
    team: Mapped["Team"] = relationship("Team", back_populates="bids")


class AuctionState(Base):
    """
    Single-row persistent auction control state shared safely across all Gunicorn + Uvicorn workers.
    Replaces the legacy in-memory CURRENT_AUCTION_MODE global variable.
    """
    __tablename__ = "auction_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    mode: Mapped[str] = mapped_column(String(16), default="mega", nullable=False)  # mega | mini
    active_player_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("players.player_id", ondelete="SET NULL"), nullable=True
    )
    current_bid: Mapped[float] = mapped_column(Numeric(15, 2), default=0.00, nullable=False)
    highest_team_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("teams.team_id", ondelete="SET NULL"), nullable=True
    )
    rtm_pending_team_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("teams.team_id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class User(Base):
    """RBAC User accounts for Admin, Auctioneer, Franchise Owners, and Viewers."""
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(30), default="viewer", nullable=False)  # admin | auctioneer | franchise | viewer
    team_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("teams.team_id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    refresh_tokens: Mapped[List["RefreshToken"]] = relationship(
        "RefreshToken", back_populates="user", cascade="all, delete-orphan"
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    token_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="refresh_tokens")
