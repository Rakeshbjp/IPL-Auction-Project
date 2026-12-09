import type {
  AnalyticsOverview,
  AuctionState,
  Player,
  PlayerListResponse,
  Team,
  TeamDossier,
  UserProfile,
} from "@/types/auction";

const API_BASE =
  typeof window === "undefined"
    ? (process.env.NEXT_PUBLIC_API_ORIGIN || "http://127.0.0.1:8000")
    : "";

const TOKEN_STORAGE_KEY = "ipl_access_token";
const REFRESH_STORAGE_KEY = "ipl_refresh_token";
const USER_STORAGE_KEY = "ipl_user";

export function formatCurrency(amount: number | undefined | null): string {
  const val = Number(amount || 0);
  if (val >= 10_000_000) return `₹${(val / 10_000_000).toFixed(2)} Cr`;
  if (val >= 100_000) return `₹${(val / 100_000).toFixed(2)} L`;
  if (val > 0) return `₹${val.toLocaleString("en-IN")}`;
  return "₹0";
}

export function getStoredUser(): UserProfile | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_STORAGE_KEY);
  return raw ? (JSON.parse(raw) as UserProfile) : null;
}

export function getStoredAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function saveAuthSession(accessToken: string, refreshToken: string, user: UserProfile): void {
  localStorage.setItem(TOKEN_STORAGE_KEY, accessToken);
  localStorage.setItem(REFRESH_STORAGE_KEY, refreshToken);
  localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
}

export function clearAuthSession(): void {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
  localStorage.removeItem(REFRESH_STORAGE_KEY);
  localStorage.removeItem(USER_STORAGE_KEY);
}

async function refreshAccessToken(): Promise<string | null> {
  if (typeof window === "undefined") return null;
  const rt = localStorage.getItem(REFRESH_STORAGE_KEY);
  if (!rt) return null;
  const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: rt }),
    credentials: "include",
  });
  if (!res.ok) {
    clearAuthSession();
    return null;
  }
  const data = await res.json();
  saveAuthSession(data.access_token, data.refresh_token, data.user);
  return data.access_token;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  const token = getStoredAccessToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  if (res.status === 401 && typeof window !== "undefined") {
    const freshToken = await refreshAccessToken();
    if (freshToken) {
      headers.set("Authorization", `Bearer ${freshToken}`);
      res = await fetch(`${API_BASE}${path}`, {
        ...init,
        headers,
        credentials: "include",
        cache: "no-store",
      });
    }
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || data.message || `API Error (${res.status})`);
  }
  return data as T;
}

export const auctionApi = {
  login: async (email: string, password: string) => {
    const data = await apiFetch<{
      access_token: string;
      refresh_token: string;
      user: UserProfile;
    }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    saveAuthSession(data.access_token, data.refresh_token, data.user);
    return data.user;
  },
  logout: async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // ignore offline logout
    } finally {
      clearAuthSession();
    }
  },
  getPlayers: (params: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") sp.set(k, String(v));
    });
    return apiFetch<PlayerListResponse>(`/api/v1/players?${sp.toString()}`);
  },
  autocompletePlayers: (q: string) =>
    apiFetch<{ algorithm: string; query: string; results: Player[] }>(
      `/api/v1/players/autocomplete?q=${encodeURIComponent(q)}&limit=8`
    ),
  getPlayer: (id: number) => apiFetch<Player>(`/api/v1/players/${id}`),
  createPlayer: (payload: Record<string, unknown>) =>
    apiFetch<Player>("/api/v1/players", { method: "POST", body: JSON.stringify(payload) }),
  updatePlayerStats: (id: number, payload: Record<string, unknown>) =>
    apiFetch<Player>(`/api/v1/players/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deletePlayer: (id: number) =>
    apiFetch<{ success: boolean }>(`/api/v1/players/${id}`, { method: "DELETE" }),
  getTeams: () => apiFetch<{ items: Team[]; total: number }>("/api/v1/teams"),
  getTeamDossier: (code: string) =>
    apiFetch<{ success: boolean; data: TeamDossier }>(`/api/v1/teams/${code}/dossier`),
  retainPlayer: (code: string, playerId: number, retentionPrice?: number) =>
    apiFetch<{ success: boolean; message: string }>(`/api/v1/teams/${code}/retain`, {
      method: "POST",
      body: JSON.stringify({ player_id: playerId, retention_price: retentionPrice || null }),
    }),
  releasePlayer: (code: string, playerId: number) =>
    apiFetch<{ success: boolean; message: string }>(`/api/v1/teams/${code}/release`, {
      method: "POST",
      body: JSON.stringify({ player_id: playerId }),
    }),
  recommendSquadDP: (code: string, maxSlots = 6, preferredRole?: string) => {
    const roleQ = preferredRole ? `&preferred_role=${encodeURIComponent(preferredRole)}` : "";
    return apiFetch<{
      success: boolean;
      data: {
        recommended_players: Player[];
        total_estimated_cost: number;
        total_impact_score: number;
        slots_filled: number;
        overseas_used: number;
        algorithm: string;
      };
    }>(`/api/v1/teams/${code}/recommend-squad?max_slots=${maxSlots}${roleQ}`);
  },
  getAuctionState: () => apiFetch<AuctionState>("/api/v1/auction/state"),
  switchMode: (mode: "mega" | "mini") =>
    apiFetch<{ success: boolean; mode: string; message: string }>("/api/v1/auction/mode", {
      method: "PATCH",
      body: JSON.stringify({ mode }),
    }),
  placeBid: (playerId: number, teamId: number, bidAmount?: number) =>
    apiFetch<{ success: boolean; message: string; data: Record<string, unknown> }>(
      "/api/v1/auction/bid",
      {
        method: "POST",
        headers: { "Idempotency-Key": `bid-${playerId}-${teamId}-${Date.now()}` },
        body: JSON.stringify({ player_id: playerId, team_id: teamId, bid_amount: bidAmount || null }),
      }
    ),
  bangHammer: (playerId: number, action: "SOLD" | "UNSOLD", teamId?: number, soldPrice?: number) =>
    apiFetch<{ success: boolean; message: string; data: Record<string, unknown> }>(
      "/api/v1/auction/hammer",
      {
        method: "POST",
        body: JSON.stringify({ player_id: playerId, action, team_id: teamId || null, sold_price: soldPrice || null }),
      }
    ),
  decideRtm: (playerId: number, formerTeamId: number, accept: boolean, finalPrice: number) =>
    apiFetch<{ success: boolean; message: string }>("/api/v1/auction/rtm", {
      method: "POST",
      body: JSON.stringify({
        player_id: playerId,
        former_team_id: formerTeamId,
        accept,
        final_price: finalPrice,
      }),
    }),
  nominateNext: (playerId?: number, setCode?: string) => {
    const sp = new URLSearchParams();
    if (playerId) sp.set("player_id", String(playerId));
    if (setCode) sp.set("set_code", setCode);
    return apiFetch<{ success: boolean; message: string; player: Player }>(
      `/api/v1/auction/nominate?${sp.toString()}`,
      { method: "POST" }
    );
  },
  simulateNext: () =>
    apiFetch<{ success: boolean; message: string; data: Record<string, unknown> }>(
      "/api/v1/auction/simulate_next",
      { method: "POST" }
    ),
  resetAuction: () =>
    apiFetch<{ success: boolean; message: string }>("/api/v1/auction/reset", { method: "POST" }),
  getAnalyticsOverview: () => apiFetch<AnalyticsOverview>("/api/v1/analytics/overview"),
  getTopValuePicks: (k = 10) =>
    apiFetch<{ algorithm: string; items: Player[] }>(`/api/v1/analytics/top-value?k=${k}`),
  triggerTeamAudit: (code: string) =>
    apiFetch<{ task_id: string; status: string; message: string }>(
      `/api/v1/analytics/jobs/audit/${code}`,
      { method: "POST" }
    ),
};
