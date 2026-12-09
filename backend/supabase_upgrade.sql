-- ============================================================================
-- TATA IPL 2026 v2.0 - NON-DESTRUCTIVE SUPABASE POSTGRESQL UPGRADE SQL
-- Run this once in Supabase SQL Editor if upgrading your existing database
-- (Preserves ALL 255 existing players, stats, teams, and franchise tables!)
-- ============================================================================

-- 1. Create Distributed Auction State Table (replaces single-process global)
CREATE TABLE IF NOT EXISTS auction_state (
    id INT PRIMARY KEY,
    mode VARCHAR(16) NOT NULL DEFAULT 'mega',
    active_player_id INT REFERENCES players(player_id) ON DELETE SET NULL,
    current_bid NUMERIC(15, 2) NOT NULL DEFAULT 0.00,
    highest_team_id INT REFERENCES teams(team_id) ON DELETE SET NULL,
    rtm_pending_team_id INT REFERENCES teams(team_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO auction_state (id, mode, current_bid)
VALUES (1, 'mega', 0.00)
ON CONFLICT (id) DO NOTHING;

-- 2. Create RBAC Users Table (Admin, Auctioneer, Franchise Desks, Viewer)
CREATE TABLE IF NOT EXISTS users (
    user_id SERIAL PRIMARY KEY,
    email VARCHAR(150) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'viewer',
    team_id INT REFERENCES teams(team_id) ON DELETE SET NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_users_email ON users (email);

-- 3. Create JWT Refresh Token Rotation Table
CREATE TABLE IF NOT EXISTS refresh_tokens (
    token_id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    jti VARCHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ NULL
);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_jti ON refresh_tokens (jti);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user_id ON refresh_tokens (user_id);

-- 4. Add Performance Indexes for High-Traffic Pool Filtering & Bidding
CREATE INDEX IF NOT EXISTS ix_players_pool_filter ON players (status, is_capped, role);
CREATE INDEX IF NOT EXISTS ix_auction_bids_player_time ON auction_bids (player_id, bid_time);

-- 5. Sync PostgreSQL Serial Sequences with Existing Rows (prevents duplicate PK on inserts)
SELECT setval('teams_team_id_seq', COALESCE((SELECT MAX(team_id) FROM teams), 1), true);
SELECT setval('players_player_id_seq', COALESCE((SELECT MAX(player_id) FROM players), 1), true);
SELECT setval('player_stats_stat_id_seq', COALESCE((SELECT MAX(stat_id) FROM player_stats), 1), true);
SELECT setval('auction_bids_bid_id_seq', COALESCE((SELECT MAX(bid_id) FROM auction_bids), 1), true);

-- 6. Ensure UNIQUE constraint on player_id in franchise tables for ON CONFLICT upsert
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['csk_players','mi_players','rcb_players','kkr_players','rr_players','srh_players','gt_players','lsg_players','dc_players','pbks_players']
    LOOP
        IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name=t) THEN
            BEGIN
                EXECUTE format('ALTER TABLE public.%I ADD CONSTRAINT %I UNIQUE (player_id);', t, t || '_player_id_key');
            EXCEPTION WHEN duplicate_object THEN NULL;
            END;
        END IF;
    END LOOP;
END $$;

-- 7. Record Alembic initial revision stamp so `alembic current` recognizes schema
CREATE TABLE IF NOT EXISTS alembic_version (
    version_num VARCHAR(32) NOT NULL PRIMARY KEY
);
INSERT INTO alembic_version (version_num) VALUES ('20261209_0001')
ON CONFLICT (version_num) DO NOTHING;
