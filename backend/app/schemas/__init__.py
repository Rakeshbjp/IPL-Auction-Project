"""
Pydantic v2 Schemas for API Validation, Serialization & OpenAPI Documentation.
"""

from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, ConfigDict, Field


# ============================================================================
# AUTH & RBAC SCHEMAS
# ============================================================================

class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=4, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    email: str
    full_name: str
    role: str
    team_id: Optional[int] = None
    team_code: Optional[str] = None
    is_active: bool = True


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfile


# ============================================================================
# PLAYER SCHEMAS
# ============================================================================

class PlayerBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    role: Literal["Batsman", "Bowler", "Allrounder", "Wicketkeeper"]
    country: str = Field(default="India", min_length=2, max_length=50)
    base_price: float = Field(..., ge=100_000.0)


class PlayerCreate(PlayerBase):
    set_code: str = Field(default="BA1", max_length=10)
    is_capped: int = Field(default=1, ge=0, le=1)
    former_team: Optional[str] = Field(default=None, max_length=10)
    matches: int = Field(default=0, ge=0)
    runs: int = Field(default=0, ge=0)
    highest_score: int = Field(default=0, ge=0)
    batting_avg: float = Field(default=0.0, ge=0.0)
    strike_rate: float = Field(default=0.0, ge=0.0)
    fours: int = Field(default=0, ge=0)
    sixes: int = Field(default=0, ge=0)
    centuries: int = Field(default=0, ge=0)
    fifties: int = Field(default=0, ge=0)
    wickets: int = Field(default=0, ge=0)
    bowling_economy: float = Field(default=0.0, ge=0.0)
    bowling_avg: float = Field(default=0.0, ge=0.0)


class PlayerStatsUpdate(BaseModel):
    matches: Optional[int] = Field(default=None, ge=0)
    runs: Optional[int] = Field(default=None, ge=0)
    highest_score: Optional[int] = Field(default=None, ge=0)
    batting_avg: Optional[float] = Field(default=None, ge=0.0)
    strike_rate: Optional[float] = Field(default=None, ge=0.0)
    fours: Optional[int] = Field(default=None, ge=0)
    sixes: Optional[int] = Field(default=None, ge=0)
    centuries: Optional[int] = Field(default=None, ge=0)
    fifties: Optional[int] = Field(default=None, ge=0)
    wickets: Optional[int] = Field(default=None, ge=0)
    bowling_economy: Optional[float] = Field(default=None, ge=0.0)
    bowling_avg: Optional[float] = Field(default=None, ge=0.0)


class PlayerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    player_id: int
    name: str
    role: str
    country: str
    base_price: float
    sold_price: float = 0.0
    status: str = "Available"
    set_name: Optional[str] = None
    set_code: Optional[str] = "BA1"
    is_capped: int = 1
    is_overseas: int = 0
    former_team: Optional[str] = None
    team_id: Optional[int] = None
    team_code: Optional[str] = None
    team_name: Optional[str] = None
    matches: int = 0
    runs: int = 0
    highest_score: int = 0
    batting_avg: float = 0.0
    strike_rate: float = 0.0
    fours: int = 0
    sixes: int = 0
    centuries: int = 0
    fifties: int = 0
    wickets: int = 0
    bowling_economy: float = 0.0
    bowling_avg: float = 0.0
    impact_score: Optional[float] = None


class PlayerPoolSummary(BaseModel):
    total: int
    batters: int
    bowlers: int
    allrounders: int
    wicketkeepers: int
    capped: int
    capped_batters: int
    capped_bowlers: int
    capped_allrounders: int
    capped_wicketkeepers: int
    uncapped: int
    uncapped_batters: int
    uncapped_bowlers: int
    uncapped_allrounders: int
    uncapped_wicketkeepers: int


class PlayerListResponse(BaseModel):
    items: List[PlayerOut]
    total: int
    page: int
    limit: int
    sort_algorithm: str
    summary: Optional[PlayerPoolSummary] = None


# ============================================================================
# TEAM & RETENTION SCHEMAS
# ============================================================================

class TeamOut(BaseModel):
    team_id: int
    team_name: str
    short_code: str
    primary_color: str
    secondary_color: str
    total_budget: float
    remaining_budget: float
    spent_budget: float
    retention_spend: float
    retentions_count: int
    rtm_cards: int
    retained_names: str
    min_squad_size: int
    max_squad_size: int
    max_overseas: int
    current_squad_size: int
    total_squad_size: int
    overseas_count: int
    total_budget_fmt: str
    remaining_budget_fmt: str
    retention_spend_fmt: str


class RetainRequest(BaseModel):
    player_id: int
    retention_price: Optional[float] = Field(default=None, gt=0)


class ReleaseRequest(BaseModel):
    player_id: int


class TeamDossierResponse(BaseModel):
    team: TeamOut
    retained_players: List[PlayerOut]
    auction_picked_players: List[PlayerOut]
    available_to_retain: List[PlayerOut]
    total_squad: int
    overseas_count: int
    remaining_budget_fmt: str
    retention_spend_fmt: str


class SquadRecommendationRequest(BaseModel):
    max_slots: int = Field(default=6, ge=1, le=12)
    preferred_role: Optional[Literal["Batsman", "Bowler", "Allrounder", "Wicketkeeper"]] = None


# ============================================================================
# AUCTION ENGINE SCHEMAS
# ============================================================================

class AuctionModeRequest(BaseModel):
    mode: Literal["mega", "mini"]


class BidRequest(BaseModel):
    player_id: int
    team_id: int
    bid_amount: Optional[float] = Field(default=None, gt=0)


class HammerRequest(BaseModel):
    player_id: int
    action: Literal["SOLD", "UNSOLD"]
    team_id: Optional[int] = None
    sold_price: Optional[float] = Field(default=None, gt=0)


class RTMDecisionRequest(BaseModel):
    player_id: int
    former_team_id: int
    accept: bool
    final_price: float = Field(..., gt=0)


class AuctionStateResponse(BaseModel):
    mode: str
    active_player: Optional[PlayerOut] = None
    current_bid: float = 0.0
    next_bid_amount: float = 0.0
    highest_team_id: Optional[int] = None
    highest_team_code: Optional[str] = None
    rtm_pending_team_id: Optional[int] = None
    bid_history: List[dict] = []
    stats: dict
    unsold_queue_count: int = 0


# ============================================================================
# ANALYTICS & BACKGROUND JOBS
# ============================================================================

class TaskTriggerResponse(BaseModel):
    task_id: str
    status: str
    message: str


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    redis: str
    timestamp: datetime
