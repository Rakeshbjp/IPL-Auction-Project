"use client";

import React, { useEffect, useState } from "react";
import { auctionApi, formatCurrency, getStoredUser } from "@/lib/api";
import type { Player, TeamDossier, UserProfile } from "@/types/auction";

export default function TeamDossierModal({
  teamCode,
  mode,
  onClose,
  onUpdated,
}: {
  teamCode: string | null;
  mode: "mega" | "mini";
  onClose: () => void;
  onUpdated: () => void;
}) {
  const [dossier, setDossier] = useState<TeamDossier | null>(null);
  const [loading, setLoading] = useState(false);
  const [selectedPid, setSelectedPid] = useState<string>("");
  const [retainPrice, setRetainPrice] = useState<string>("");
  const [dpPlan, setDpPlan] = useState<{
    recommended_players: Player[];
    total_estimated_cost: number;
    total_impact_score: number;
    slots_filled: number;
    overseas_used: number;
    algorithm: string;
  } | null>(null);
  const [dpLoading, setDpLoading] = useState(false);
  const [user, setUser] = useState<UserProfile | null>(null);

  useEffect(() => {
    setUser(getStoredUser());
  }, [teamCode]);

  useEffect(() => {
    if (!teamCode) return;
    setLoading(true);
    setDpPlan(null);
    auctionApi
      .getTeamDossier(teamCode)
      .then((res) => setDossier(res.data))
      .catch((err) => alert(err.message))
      .finally(() => setLoading(false));
  }, [teamCode]);

  if (!teamCode) return null;

  const canModifyTeam =
    user &&
    (user.role === "admin" ||
      user.role === "auctioneer" ||
      (user.role === "franchise" && user.team_code?.toUpperCase() === teamCode.toUpperCase()));

  const handleRetain = async () => {
    if (!selectedPid) return alert("Choose an available player to retain.");
    try {
      const res = await auctionApi.retainPlayer(
        teamCode,
        Number(selectedPid),
        retainPrice ? Number(retainPrice) : undefined
      );
      alert(res.message);
      onUpdated();
      const refreshed = await auctionApi.getTeamDossier(teamCode);
      setDossier(refreshed.data);
      setSelectedPid("");
      setRetainPrice("");
    } catch (e) {
      alert(e instanceof Error ? e.message : "Failed to retain player");
    }
  };

  const handleRelease = async (playerId: number) => {
    if (!confirm("Release player back to Available Pool and refund purse?")) return;
    try {
      const res = await auctionApi.releasePlayer(teamCode, playerId);
      alert(res.message);
      onUpdated();
      const refreshed = await auctionApi.getTeamDossier(teamCode);
      setDossier(refreshed.data);
    } catch (e) {
      alert(e instanceof Error ? e.message : "Failed to release player");
    }
  };

  const handleRunKnapsack = async () => {
    setDpLoading(true);
    try {
      const res = await auctionApi.recommendSquadDP(teamCode, 6);
      setDpPlan(res.data);
    } catch (e) {
      alert(e instanceof Error ? e.message : "Failed to generate squad strategy");
    } finally {
      setDpLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
      <div className="max-h-[90vh] w-full max-w-4xl overflow-y-auto rounded-2xl border border-amber-500/40 bg-[#0d1527] p-6 shadow-2xl">
        <div className="mb-4 flex items-center justify-between border-b border-white/10 pb-4">
          <div className="flex items-center gap-3">
            <span className={`rounded-lg px-3 py-1.5 text-lg font-extrabold team-bg-${teamCode.toLowerCase()}`}>
              {teamCode}
            </span>
            <div>
              <h2 className="text-xl font-extrabold text-white">
                {dossier?.team.team_name || "Loading Franchise..."}
              </h2>
              <p className="text-xs text-slate-400">Official Franchise Squad, Retentions & Auction Planner</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-white/15 px-3 py-1.5 text-xs font-bold text-slate-300 hover:bg-white/10"
          >
            ✕ Close
          </button>
        </div>

        {loading || !dossier ? (
          <div className="py-12 text-center text-slate-400">Loading franchise dossier...</div>
        ) : (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <div className="rounded-lg border border-white/10 bg-white/5 p-3">
                <div className="text-[11px] text-slate-400">Initial Purse</div>
                <div className="font-bold text-white">{dossier.team.total_budget_fmt}</div>
              </div>
              <div className="rounded-lg border border-white/10 bg-white/5 p-3">
                <div className="text-[11px] text-slate-400">Retention Spend</div>
                <div className="font-bold text-rose-400">{dossier.retention_spend_fmt}</div>
              </div>
              <div className="rounded-lg border border-white/10 bg-white/5 p-3">
                <div className="text-[11px] text-slate-400">Purse Left</div>
                <div className="font-bold text-emerald-400">{dossier.remaining_budget_fmt}</div>
              </div>
              <div className="rounded-lg border border-white/10 bg-white/5 p-3">
                <div className="text-[11px] text-slate-400">Squad</div>
                <div className="font-bold text-amber-300">{dossier.total_squad} / 25</div>
              </div>
              <div className="rounded-lg border border-white/10 bg-white/5 p-3">
                <div className="text-[11px] text-slate-400">Overseas</div>
                <div className="font-bold text-sky-400">{dossier.overseas_count} / 8 max</div>
              </div>
              <div className="rounded-lg border border-white/10 bg-white/5 p-3">
                <div className="text-[11px] text-slate-400">RTM Cards</div>
                <div className="font-bold text-amber-400">
                  {mode === "mega" ? `🃏 ${dossier.team.rtm_cards}` : "0 (Mini)"}
                </div>
              </div>
            </div>

            {/* Retained Players */}
            <div>
              <h3 className="mb-2 text-sm font-bold text-white">
                📌 Retained Players ({dossier.retained_players.length} / 6)
              </h3>
              <div className="overflow-x-auto rounded-lg border border-white/10">
                <table className="w-full text-left text-xs">
                  <thead className="bg-white/5 text-slate-300">
                    <tr>
                      <th className="px-3 py-2">Player</th>
                      <th className="px-3 py-2">Role</th>
                      <th className="px-3 py-2 text-right">Retention Cost</th>
                      <th className="px-3 py-2 text-center">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {dossier.retained_players.length > 0 ? (
                      dossier.retained_players.map((p) => (
                        <tr key={p.player_id}>
                          <td className="px-3 py-2 font-semibold text-white">{p.name}</td>
                          <td className="px-3 py-2 text-slate-300">{p.role}</td>
                          <td className="px-3 py-2 text-right font-bold text-amber-400">
                            {formatCurrency(p.sold_price || p.base_price)}
                          </td>
                          <td className="px-3 py-2 text-center">
                            {canModifyTeam ? (
                              <button
                                type="button"
                                onClick={() => handleRelease(p.player_id)}
                                className="rounded border border-rose-500/40 bg-rose-500/10 px-2 py-1 text-[11px] text-rose-300 hover:bg-rose-500/20"
                              >
                                Release
                              </button>
                            ) : (
                              <span className="text-slate-500">Locked</span>
                            )}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={4} className="px-3 py-4 text-center text-slate-400">
                          No players retained yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Auction Purchased Players */}
            <div>
              <h3 className="mb-2 text-sm font-bold text-white">
                🔨 Picked in Live Auction ({dossier.auction_picked_players.length})
              </h3>
              <div className="overflow-x-auto rounded-lg border border-white/10">
                <table className="w-full text-left text-xs">
                  <thead className="bg-white/5 text-slate-300">
                    <tr>
                      <th className="px-3 py-2">Player</th>
                      <th className="px-3 py-2">Role</th>
                      <th className="px-3 py-2 text-right">Winning Bid</th>
                      <th className="px-3 py-2 text-right">Runs / Wkts</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {dossier.auction_picked_players.length > 0 ? (
                      dossier.auction_picked_players.map((p) => (
                        <tr key={p.player_id}>
                          <td className="px-3 py-2 font-semibold text-white">{p.name}</td>
                          <td className="px-3 py-2 text-slate-300">{p.role}</td>
                          <td className="px-3 py-2 text-right font-bold text-emerald-400">
                            {formatCurrency(p.sold_price)}
                          </td>
                          <td className="px-3 py-2 text-right text-slate-300">
                            {p.runs} / {p.wickets}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={4} className="px-3 py-4 text-center text-slate-400">
                          No players bought in auction yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Retain Player Form */}
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4">
              <h4 className="text-sm font-bold text-amber-400">⚡ Retain a Player (Franchise & Host Control)</h4>
              {!canModifyTeam ? (
                <p className="mt-1 text-xs text-slate-400">
                  Sign in as Admin, Auctioneer, or {teamCode} Franchise Desk to manage retentions.
                </p>
              ) : (
                <div className="mt-3 flex flex-wrap gap-2">
                  <select
                    value={selectedPid}
                    onChange={(e) => {
                      setSelectedPid(e.target.value);
                      const chosen = dossier.available_to_retain.find(
                        (p) => p.player_id === Number(e.target.value)
                      );
                      setRetainPrice(chosen ? String(chosen.base_price) : "");
                    }}
                    className="flex-1 rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white"
                  >
                    <option value="">-- Choose Available Player --</option>
                    {dossier.available_to_retain.map((p) => (
                      <option key={p.player_id} value={p.player_id}>
                        {p.name} ({p.role} • {formatCurrency(p.base_price)})
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    value={retainPrice}
                    onChange={(e) => setRetainPrice(e.target.value)}
                    placeholder="Price (₹)"
                    className="w-36 rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white"
                  />
                  <button
                    type="button"
                    onClick={handleRetain}
                    className="rounded-lg bg-amber-500 px-4 py-2 text-xs font-extrabold text-slate-950 hover:bg-amber-400"
                  >
                    📌 Retain Player
                  </button>
                </div>
              )}
            </div>

            {/* 0/1 Knapsack DP Optimal Squad Recommender */}
            <div className="rounded-xl border border-sky-500/30 bg-sky-500/5 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="text-sm font-bold text-sky-400">
                    🧠 Smart Target Strategy (Best Picks Within Purse)
                  </h4>
                  <p className="text-xs text-slate-400">
                    Recommends the strongest 6-player signing plan within remaining purse & overseas quota.
                  </p>
                </div>
                <button
                  type="button"
                  disabled={dpLoading}
                  onClick={handleRunKnapsack}
                  className="rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-bold text-slate-950 hover:bg-sky-400"
                >
                  {dpLoading ? "Preparing Strategy..." : "Suggest Target Picks"}
                </button>
              </div>
              {dpPlan && (
                <div className="mt-3 space-y-2 border-t border-white/10 pt-3 text-xs">
                  <div className="flex flex-wrap gap-4 text-slate-300">
                    <span>Slots: <strong className="text-white">{dpPlan.slots_filled}</strong></span>
                    <span>Total Cost: <strong className="text-emerald-400">{formatCurrency(dpPlan.total_estimated_cost)}</strong></span>
                    <span>Total Impact Score: <strong className="text-amber-400">{dpPlan.total_impact_score}</strong></span>
                    <span>Overseas Used: <strong className="text-sky-300">{dpPlan.overseas_used}</strong></span>
                  </div>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {dpPlan.recommended_players.map((rp) => (
                      <div key={rp.player_id} className="flex items-center justify-between rounded-lg bg-[#060d1b] px-3 py-2">
                        <div>
                          <div className="font-bold text-white">{rp.name}</div>
                          <div className="text-[11px] text-slate-400">{rp.role} • Impact {rp.impact_score}</div>
                        </div>
                        <span className="font-bold text-amber-400">{formatCurrency(rp.base_price)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
