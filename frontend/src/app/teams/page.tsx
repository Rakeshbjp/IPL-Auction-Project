"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import NavBar from "@/components/NavBar";
import { auctionApi, formatCurrency, getStoredUser } from "@/lib/api";
import type { Player, Team, TeamDossier, UserProfile } from "@/types/auction";

export default function TeamsPage() {
  const [teams, setTeams] = useState<Team[]>([]);
  const [selectedCode, setSelectedCode] = useState("CSK");
  const [dossier, setDossier] = useState<TeamDossier | null>(null);
  const [mode, setMode] = useState<"mega" | "mini">("mega");
  const [dpPlan, setDpPlan] = useState<{
    recommended_players: Player[];
    total_estimated_cost: number;
    total_impact_score: number;
    slots_filled: number;
    overseas_used: number;
  } | null>(null);
  const [auditMsg, setAuditMsg] = useState("");
  const [user, setUser] = useState<UserProfile | null>(null);

  const loadDossier = useCallback(async (code: string) => {
    try {
      const res = await auctionApi.getTeamDossier(code);
      setDossier(res.data);
    } catch {
      // ignore transient dossier fetch error
    }
  }, []);

  useEffect(() => {
    setUser(getStoredUser());
    Promise.allSettled([auctionApi.getTeams(), auctionApi.getAuctionState()]).then(([tRes, sRes]) => {
      if (tRes.status === "fulfilled") setTeams(tRes.value.items);
      if (sRes.status === "fulfilled") setMode(sRes.value.mode);
    });
  }, []);

  useEffect(() => {
    setDpPlan(null);
    setAuditMsg("");
    loadDossier(selectedCode);
  }, [selectedCode, loadDossier]);

  const handleKnapsack = async () => {
    try {
      const res = await auctionApi.recommendSquadDP(selectedCode, 6);
      setDpPlan(res.data);
    } catch {
      setAuditMsg("Unable to generate squad suggestions right now.");
    }
  };

  const handleAuditJob = async () => {
    try {
      const res = await auctionApi.triggerTeamAudit(selectedCode);
      setAuditMsg(`${res.status.toUpperCase()}: ${res.message} (Task ${res.task_id})`);
    } catch (err) {
      setAuditMsg(err instanceof Error ? err.message : "Sign in required");
    }
  };

  return (
    <div className="min-h-screen">
      <NavBar mode={mode} />
      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-white">🏆 Franchise Squads, Purse & RTM Hub</h1>
            <p className="text-xs text-slate-400">Official Franchise Squads, Purse Tracker &amp; Auction Strategy</p>
          </div>
          <Link href="/auction" className="rounded-lg bg-amber-500 px-4 py-2 text-xs font-extrabold text-slate-950">
            🔨 Enter Live Arena →
          </Link>
        </div>

        <div className="flex flex-wrap gap-2">
          {teams.map((t) => (
            <button
              key={t.team_id}
              type="button"
              onClick={() => setSelectedCode(t.short_code)}
              className={`rounded-lg px-3 py-2 text-xs font-bold transition ${
                selectedCode === t.short_code
                  ? `team-bg-${t.short_code.toLowerCase()} ring-2 ring-amber-400`
                  : "border border-white/10 bg-[#0d1527] text-slate-300 hover:bg-white/10"
              }`}
            >
              {t.short_code}
            </button>
          ))}
        </div>

        {dossier && (
          <div className="space-y-6 rounded-2xl border border-amber-500/30 bg-[#0d1527] p-6">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-4">
              <div className="flex items-center gap-3">
                <span className={`rounded-xl px-4 py-2 text-xl font-black team-bg-${dossier.team.short_code.toLowerCase()}`}>
                  {dossier.team.short_code}
                </span>
                <div>
                  <h2 className="text-xl font-extrabold text-white">{dossier.team.team_name}</h2>
                  <p className="text-xs text-slate-400">Purse Left: <strong className="text-emerald-400">{dossier.remaining_budget_fmt}</strong> • Squad: {dossier.total_squad}/25</p>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <button type="button" onClick={handleKnapsack} className="rounded-lg bg-sky-500 px-3 py-2 text-xs font-bold text-slate-950 hover:bg-sky-400">
                  🧠 Suggest Best Squad Picks
                </button>
                {user && user.role !== "viewer" && (
                  <button type="button" onClick={handleAuditJob} className="rounded-lg border border-amber-400/50 bg-amber-500/15 px-3 py-2 text-xs font-bold text-amber-300">
                    📊 Generate Squad Report
                  </button>
                )}
              </div>
            </div>

            {auditMsg && (
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
                {auditMsg}
              </div>
            )}

            {dpPlan && (
              <div className="rounded-xl border border-sky-500/30 bg-sky-500/5 p-4">
                <div className="mb-2 text-sm font-bold text-sky-400">
                  Recommended Auction Targets — {dpPlan.slots_filled} Players • Est. Cost {formatCurrency(dpPlan.total_estimated_cost)} • Total Impact {dpPlan.total_impact_score}
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  {dpPlan.recommended_players.map((p) => (
                    <div key={p.player_id} className="flex items-center justify-between rounded-lg bg-[#060d1b] p-2.5 text-xs">
                      <span className="font-bold text-white">{p.name} ({p.role})</span>
                      <span className="text-amber-400">{formatCurrency(p.base_price)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div>
                <h3 className="mb-2 text-sm font-bold text-white">📌 Retained Players ({dossier.retained_players.length})</h3>
                <div className="rounded-xl border border-white/10 bg-[#060d1b] p-3 text-xs">
                  {dossier.retained_players.length > 0 ? (
                    <ul className="divide-y divide-white/5">
                      {dossier.retained_players.map((p) => (
                        <li key={p.player_id} className="flex justify-between py-2">
                          <span className="font-bold text-white">{p.name} ({p.role})</span>
                          <span className="text-amber-400">{formatCurrency(p.sold_price || p.base_price)}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-slate-500">No retained players.</p>
                  )}
                </div>
              </div>
              <div>
                <h3 className="mb-2 text-sm font-bold text-white">🔨 Auction Purchases ({dossier.auction_picked_players.length})</h3>
                <div className="rounded-xl border border-white/10 bg-[#060d1b] p-3 text-xs">
                  {dossier.auction_picked_players.length > 0 ? (
                    <ul className="divide-y divide-white/5">
                      {dossier.auction_picked_players.map((p) => (
                        <li key={p.player_id} className="flex justify-between py-2">
                          <span className="font-bold text-white">{p.name} ({p.role})</span>
                          <span className="text-emerald-400">{formatCurrency(p.sold_price)}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-slate-500">No auction buys recorded yet.</p>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
