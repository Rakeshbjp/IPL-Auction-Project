export type UserRole = "admin" | "auctioneer" | "franchise" | "viewer";

export interface UserProfile {
  user_id: number;
  email: string;
  full_name: string;
  role: UserRole;
  team_id: number | null;
  team_code: string | null;
  is_active: boolean;
}

export interface Player {
  player_id: number;
  name: string;
  role: "Batsman" | "Bowler" | "Allrounder" | "Wicketkeeper";
  country: string;
  base_price: number;
  sold_price: number;
  status: string;
  set_name?: string | null;
  set_code?: string | null;
  is_capped: number;
  is_overseas: number;
  former_team?: string | null;
  team_id?: number | null;
  team_code?: string | null;
  team_name?: string | null;
  matches: number;
  runs: number;
  highest_score: number;
  batting_avg: number;
  strike_rate: number;
  fours: number;
  sixes: number;
  centuries: number;
  fifties: number;
  wickets: number;
  bowling_economy: number;
  bowling_avg: number;
  impact_score?: number;
  value_per_crore?: number;
}

export interface PoolSummary {
  total: number;
  batters: number;
  bowlers: number;
  allrounders: number;
  wicketkeepers: number;
  capped: number;
  capped_batters: number;
  capped_bowlers: number;
  capped_allrounders: number;
  capped_wicketkeepers: number;
  uncapped: number;
  uncapped_batters: number;
  uncapped_bowlers: number;
  uncapped_allrounders: number;
  uncapped_wicketkeepers: number;
}

export interface PlayerListResponse {
  items: Player[];
  total: number;
  page: number;
  limit: number;
  sort_algorithm: string;
  summary: PoolSummary;
}

export interface Team {
  team_id: number;
  team_name: string;
  short_code: string;
  primary_color: string;
  secondary_color: string;
  total_budget: number;
  remaining_budget: number;
  spent_budget: number;
  retention_spend: number;
  retentions_count: number;
  rtm_cards: number;
  retained_names: string;
  min_squad_size: number;
  max_squad_size: number;
  max_overseas: number;
  current_squad_size: number;
  total_squad_size: number;
  overseas_count: number;
  total_budget_fmt: string;
  remaining_budget_fmt: string;
  retention_spend_fmt: string;
}

export interface TeamDossier {
  team: Team;
  retained_players: Player[];
  auction_picked_players: Player[];
  available_to_retain: Player[];
  total_squad: number;
  overseas_count: number;
  remaining_budget_fmt: string;
  retention_spend_fmt: string;
}

export interface AuctionState {
  mode: "mega" | "mini";
  active_player: Player | null;
  current_bid: number;
  next_bid_amount: number;
  highest_team_id: number | null;
  highest_team_code: string | null;
  rtm_pending_team_id: number | null;
  bid_history: Array<{ team_id: number; team_code: string; bid_amount: number }>;
  stats: {
    sold: number;
    unsold: number;
    available: number;
    total_spent: number;
    total_spent_fmt: string;
    mode: "mega" | "mini";
  };
  unsold_queue_count: number;
}

export interface AnalyticsOverview {
  franchise_purse_chart: Array<{
    team: string;
    remaining_cr: number;
    retention_cr: number;
    auction_spent_cr: number;
    squad_size: number;
  }>;
  role_distribution_chart: Array<{
    role: string;
    capped: number;
    uncapped: number;
    total: number;
  }>;
  price_tier_chart: Array<{ tier: string; count: number }>;
  top_value_players: Player[];
  numpy_benchmarks: {
    mean_strike_rate: number;
    p90_strike_rate: number;
    mean_base_price_cr: number;
    total_league_base_value_cr: number;
  };
}
