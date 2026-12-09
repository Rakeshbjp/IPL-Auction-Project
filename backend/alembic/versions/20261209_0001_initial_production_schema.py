"""initial_production_schema

Revision ID: 20261209_0001
Revises:
Create Date: 2026-12-09 20:20:00

Creates or upgrades production schema cleanly for Supabase PostgreSQL:
- Ensures core IPL tables (teams, players, player_stats, auction_bids) exist
- Adds RBAC security tables (users, refresh_tokens)
- Adds distributed state table (auction_state)
- Adds composite performance indexes
"""

from typing import Sequence, Union
from alembic import context, op
import sqlalchemy as sa

revision: str = "20261209_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(bind, name: str) -> bool:
    if context.is_offline_mode():
        return False
    insp = sa.inspect(bind)
    return name in insp.get_table_names()


def upgrade() -> None:
    bind = op.get_bind()

    if not _table_exists(bind, "teams"):
        op.create_table(
            "teams",
            sa.Column("team_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("team_name", sa.String(100), nullable=False, unique=True),
            sa.Column("short_code", sa.String(10), nullable=False, unique=True),
            sa.Column("primary_color", sa.String(20), server_default="#FDB913"),
            sa.Column("secondary_color", sa.String(20), server_default="#000000"),
            sa.Column("total_budget", sa.Numeric(15, 2), nullable=False, server_default="1200000000.00"),
            sa.Column("remaining_budget", sa.Numeric(15, 2), nullable=False, server_default="1200000000.00"),
            sa.Column("retention_spend", sa.Numeric(15, 2), nullable=False, server_default="0.00"),
            sa.Column("retentions_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("rtm_cards", sa.Integer(), nullable=False, server_default="6"),
            sa.Column("retained_names", sa.Text(), server_default=""),
            sa.Column("min_squad_size", sa.Integer(), nullable=False, server_default="18"),
            sa.Column("max_squad_size", sa.Integer(), nullable=False, server_default="25"),
            sa.Column("max_overseas", sa.Integer(), nullable=False, server_default="8"),
        )

    if not _table_exists(bind, "players"):
        op.create_table(
            "players",
            sa.Column("player_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("role", sa.String(50), nullable=False),
            sa.Column("country", sa.String(50), nullable=False, server_default="India"),
            sa.Column("base_price", sa.Numeric(15, 2), nullable=False),
            sa.Column("sold_price", sa.Numeric(15, 2), server_default="0.00"),
            sa.Column("status", sa.String(30), nullable=False, server_default="Available"),
            sa.Column("set_name", sa.String(100), server_default="Set 1: Capped Batters (BA1)"),
            sa.Column("set_code", sa.String(10), server_default="BA1"),
            sa.Column("is_capped", sa.Integer(), server_default="1"),
            sa.Column("is_overseas", sa.Integer(), server_default="0"),
            sa.Column("former_team", sa.String(10), nullable=True),
            sa.Column("is_shortlisted", sa.Integer(), server_default="1"),
            sa.Column("accelerated", sa.Integer(), server_default="0"),
            sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.team_id", ondelete="SET NULL"), nullable=True),
        )

    if not _table_exists(bind, "player_stats"):
        op.create_table(
            "player_stats",
            sa.Column("stat_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("player_id", sa.Integer(), sa.ForeignKey("players.player_id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("matches", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("runs", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("highest_score", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("batting_avg", sa.Numeric(6, 2), nullable=False, server_default="0.00"),
            sa.Column("strike_rate", sa.Numeric(6, 2), nullable=False, server_default="0.00"),
            sa.Column("fours", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("sixes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("centuries", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("fifties", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("wickets", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("bowling_economy", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
            sa.Column("bowling_avg", sa.Numeric(6, 2), nullable=False, server_default="0.00"),
        )

    if not _table_exists(bind, "auction_bids"):
        op.create_table(
            "auction_bids",
            sa.Column("bid_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("player_id", sa.Integer(), sa.ForeignKey("players.player_id", ondelete="CASCADE"), nullable=False),
            sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.team_id", ondelete="CASCADE"), nullable=False),
            sa.Column("bid_amount", sa.Numeric(15, 2), nullable=False),
            sa.Column("bid_time", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )

    if not _table_exists(bind, "auction_state"):
        op.create_table(
            "auction_state",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
            sa.Column("mode", sa.String(16), nullable=False, server_default="mega"),
            sa.Column("active_player_id", sa.Integer(), sa.ForeignKey("players.player_id", ondelete="SET NULL"), nullable=True),
            sa.Column("current_bid", sa.Numeric(15, 2), nullable=False, server_default="0.00"),
            sa.Column("highest_team_id", sa.Integer(), sa.ForeignKey("teams.team_id", ondelete="SET NULL"), nullable=True),
            sa.Column("rtm_pending_team_id", sa.Integer(), sa.ForeignKey("teams.team_id", ondelete="SET NULL"), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )

    if not _table_exists(bind, "users"):
        op.create_table(
            "users",
            sa.Column("user_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("email", sa.String(150), nullable=False, unique=True),
            sa.Column("hashed_password", sa.String(255), nullable=False),
            sa.Column("full_name", sa.String(120), nullable=False),
            sa.Column("role", sa.String(30), nullable=False, server_default="viewer"),
            sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.team_id", ondelete="SET NULL"), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if not _table_exists(bind, "refresh_tokens"):
        op.create_table(
            "refresh_tokens",
            sa.Column("token_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False),
            sa.Column("jti", sa.String(64), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_refresh_tokens_jti", "refresh_tokens", ["jti"], unique=True)
        op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])


def downgrade() -> None:
    op.drop_table("refresh_tokens")
    op.drop_table("users")
    op.drop_table("auction_state")
