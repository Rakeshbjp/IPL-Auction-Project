"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import NavBar from "@/components/NavBar";
import AnalyticsCharts from "@/components/AnalyticsCharts";
import TeamDossierModal from "@/components/TeamDossierModal";
import { auctionApi, formatCurrency } from "@/lib/api";
import type { AnalyticsOverview, Player, PoolSummary, Team } from "@/types/auction";

type PoolKey =
  | "batters"
  | "bowlers"
  | "allrounders"
  | "wicketkeepers"
  | "capped"
  | "capped_batters"
  | "capped_bowlers"
  | "capped_allrounders"
  | "uncapped"
  | "uncapped_batters"
  | "uncapped_bowlers"
  | "uncapped_allrounders"
  | "all";

const POOL_CONFIG: Record<PoolKey, { cap: "all" | "capped" | "uncapped"; role: string; defaultSort: string }> = {
  batters: { cap: "all", role: "Batsman", defaultSort: "runs" },
  bowlers: { cap: "all", role: "Bowler", defaultSort: "wickets" },
  allrounders: { cap: "all", role: "Allrounder", defaultSort: "runs" },
  wicketkeepers: { cap: "all", role: "Wicketkeeper", defaultSort: "runs" },
  capped: { cap: "capped", role: "", defaultSort: "base_price" },
  capped_batters: { cap: "capped", role: "Batsman", defaultSort: "runs" },
  capped_bowlers: { cap: "capped", role: "Bowler", defaultSort: "wickets" },
  capped_allrounders: { cap: "capped", role: "Allrounder", defaultSort: "runs" },
  uncapped: { cap: "uncapped", role: "", defaultSort: "base_price" },
  uncapped_batters: { cap: "uncapped", role: "Batsman", defaultSort: "runs" },
  uncapped_bowlers: { cap: "uncapped", role: "Bowler", defaultSort: "wickets" },
  uncapped_allrounders: { cap: "uncapped", role: "Allrounder", defaultSort: "runs" },
  all: { cap: "all", role: "", defaultSort: "base_price" },
};

export default function CommandCenterPage() {
  const [activeTab, setActiveTab] = useState<PoolKey>("batters");
  const [sortKey, setSortKey] = useState<string>("runs");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [sortAlgo, setSortAlgo] = useState<"auto" | "merge_sort" | "quick_sort">("auto");
  const [players, setPlayers] = useState<Player[]>([]);
  const [algoLabel, setAlgoLabel] = useState<string>("IPL Official Career & Base Valuation Order");
  const [apiError, setApiError] = useState<string>("");
  const [summary, setSummary] = useState<PoolSummary | null>(null);
  const [unsoldPlayers, setUnsoldPlayers] = useState<Player[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [mode, setMode] = useState<"mega" | "mini">("mega");
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [modalTeam, setModalTeam] = useState<string | null>(null);

  // Trie Prefix Autocomplete state
  const [trieQuery, setTrieQuery] = useState("");
  const [trieResults, setTrieResults] = useState<Player[]>([]);

  const loadPool = useCallback(async (tab: PoolKey, sKey: string, sOrder: "asc" | "desc", sAlgo: "auto" | "merge_sort" | "quick_sort") => {
    const cfg = POOL_CONFIG[tab];
    try {
      const res = await auctionApi.getPlayers({
        cap: cfg.cap,
        role: cfg.role,
        sort: sKey,
        order: sOrder,
        algo: sAlgo,
        limit: 260,
      });
      setPlayers(res.items);
      const rawAlgo = res.sort_algorithm || "";
      const friendlyAlgo = rawAlgo.includes("Quick")
        ? "IPL Form & Strike Efficiency Order"
        : rawAlgo.includes("Merge")
          ? "IPL Official Career & Base Valuation Order"
          : rawAlgo;
      setAlgoLabel(friendlyAlgo);
      setSummary(res.summary);
      setApiError("");
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Unable to load player pool.");
    }
  }, []);

  const loadDashboardMeta = useCallback(async () => {
    const [teamsRes, stateRes, anRes, unsoldRes] = await Promise.allSettled([
      auctionApi.getTeams(),
      auctionApi.getAuctionState(),
      auctionApi.getAnalyticsOverview(),
      auctionApi.getPlayers({ status: "Unsold", limit: 260 }),
    ]);
    if (teamsRes.status === "fulfilled") setTeams(teamsRes.value.items);
    if (stateRes.status === "fulfilled") setMode(stateRes.value.mode);
    if (anRes.status === "fulfilled") setAnalytics(anRes.value);
    if (unsoldRes.status === "fulfilled") setUnsoldPlayers(unsoldRes.value.items);
  }, []);

  useEffect(() => {
    loadPool(activeTab, sortKey, sortOrder, sortAlgo);
  }, [activeTab, sortKey, sortOrder, sortAlgo, loadPool]);

  useEffect(() => {
    loadDashboardMeta();
  }, [loadDashboardMeta]);

  useEffect(() => {
    const clean = trieQuery.trim();
    if (!clean) {
      setTrieResults([]);
      return;
    }
    const t = setTimeout(() => {
      auctionApi.autocompletePlayers(clean).then((res) => setTrieResults(res.results)).catch(() => {});
    }, 150);
    return () => clearTimeout(t);
  }, [trieQuery]);

  const selectTab = (tab: PoolKey) => {
    setActiveTab(tab);
    setSortKey(POOL_CONFIG[tab].defaultSort);
    setSortOrder("desc");
  };

  return (
    <div className="min-h-screen">
      <NavBar mode={mode} onModeChanged={(m) => { setMode(m); loadDashboardMeta(); }} />

      <main className="mx-auto max-w-7xl space-y-8 px-4 py-6">
        {apiError && (
          <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
            ⚠️ Server warming up or temporarily busy ({apiError}). Refreshing automatically on next action.
          </div>
        )}
        {/* Top Command Header */}
        <section className="rounded-2xl border border-amber-500/30 bg-gradient-to-r from-[#0d1527] via-[#111c33] to-[#0d1527] p-6 shadow-xl">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
            <div>
              <h1 className="text-2xl font-extrabold tracking-tight text-white">
                🏛️ TATA IPL AUCTION COMMAND & PRE-AUCTION CENTER
              </h1>
              <p className="mt-1 text-sm text-slate-400">
                Official BCCI Governing Council Stage • Player Pools & Valuations • Pre-Auction Franchise Regulations & RTM
              </p>
            </div>
            {/* Trie Prefix Autocomplete Search */}
            <div className="relative w-full md:w-80">
              <input
                type="text"
                value={trieQuery}
                onChange={(e) => setTrieQuery(e.target.value)}
                placeholder="🔍 Instant Player Search (e.g. Kohli, Shashank)..."
                className="w-full rounded-xl border border-amber-500/30 bg-[#060d1b] px-4 py-2.5 text-xs text-white placeholder-slate-400 focus:border-amber-400 focus:outline-none"
              />
              {trieResults.length > 0 && (
                <div className="absolute left-0 right-0 top-full z-40 mt-1 max-h-72 overflow-y-auto rounded-xl border border-amber-500/40 bg-[#0d1527] p-2 shadow-2xl">
                  <div className="px-2 py-1 text-[10px] font-bold uppercase text-amber-400">
                    Matching Players in Pool
                  </div>
                  {trieResults.map((p) => (
                    <Link
                      key={p.player_id}
                      href={`/players/${p.player_id}`}
                      className="flex items-center justify-between rounded-lg px-2.5 py-2 text-xs hover:bg-white/10"
                    >
                      <div>
                        <div className="font-bold text-white">{p.name}</div>
                        <div className="text-[11px] text-slate-400">{p.role} • {p.runs}r • {p.wickets}w</div>
                      </div>
                      <span className="font-bold text-amber-400">{formatCurrency(p.base_price)}</span>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>

        {/* STAGE 1: OFFICIAL PLAYER POOLS & SPECIALIZATION SQUADS */}
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-lg font-extrabold text-amber-400">
                👥 STAGE 1: OFFICIAL PLAYER POOLS & SPECIALIZATION SQUADS
              </h2>
              <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-bold text-amber-300">
                CAPPED & UNCAPPED SEPARATED • HIGHEST TO LOWEST RANKED
              </span>
            </div>
            <Link href="/players" className="rounded-lg border border-white/15 px-3 py-1.5 text-xs font-bold text-white hover:bg-white/10">
              📋 Full Roster Hub →
            </Link>
          </div>

          {/* 6 KPI Stat Cards */}
          {summary && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {[
                { key: "batters" as PoolKey, icon: "🏏", label: "Batters Pool", val: summary.batters, sub: "Virat Kohli #1 (8,661r)" },
                { key: "bowlers" as PoolKey, icon: "⚡", label: "Bowlers Pool", val: summary.bowlers, sub: "Chahal #1 (221w)" },
                { key: "allrounders" as PoolKey, icon: "🔥", label: "All-rounders", val: summary.allrounders, sub: "Jadeja / Hardik / Russell" },
                { key: "wicketkeepers" as PoolKey, icon: "🧤", label: "Wicketkeepers", val: summary.wicketkeepers, sub: "Dhoni / KL / Samson" },
                { key: "capped" as PoolKey, icon: "🧢", label: "Capped Stars", val: summary.capped, sub: `Bat: ${summary.capped_batters} • Bowl: ${summary.capped_bowlers}` },
                { key: "uncapped" as PoolKey, icon: "🌟", label: "Uncapped", val: summary.uncapped, sub: `Bat: ${summary.uncapped_batters} • Bowl: ${summary.uncapped_bowlers}` },
              ].map((card) => (
                <button
                  key={card.key}
                  type="button"
                  onClick={() => selectTab(card.key)}
                  className={`rounded-xl border p-3.5 text-left transition hover:-translate-y-0.5 ${
                    activeTab === card.key
                      ? "border-amber-400 bg-amber-500/10"
                      : "border-white/10 bg-[#0d1527] hover:border-amber-400/40"
                  }`}
                >
                  <div className="text-xl">{card.icon}</div>
                  <div className="mt-1 text-xs text-slate-400">{card.label}</div>
                  <div className="text-lg font-extrabold text-white">{card.val} Players</div>
                  <div className="text-[11px] text-slate-400">{card.sub}</div>
                </button>
              ))}
            </div>
          )}

          {/* Separated Capped / Uncapped Role Tabs */}
          {summary && (
            <div className="flex flex-wrap gap-1.5 border-b border-white/10 pb-3">
              {[
                { id: "batters" as PoolKey, text: `🏏 Batters (${summary.batters}) [Runs ↓]` },
                { id: "bowlers" as PoolKey, text: `⚡ Bowlers (${summary.bowlers}) [Wickets ↓]` },
                { id: "allrounders" as PoolKey, text: `🔥 All-rounders (${summary.allrounders})` },
                { id: "wicketkeepers" as PoolKey, text: `🧤 Wicketkeepers (${summary.wicketkeepers})` },
                { id: "capped" as PoolKey, text: `🧢 All Capped (${summary.capped})` },
                { id: "capped_batters" as PoolKey, text: `🧢🏏 Capped Batters (${summary.capped_batters}) [Runs ↓]` },
                { id: "capped_bowlers" as PoolKey, text: `🧢⚡ Capped Bowlers (${summary.capped_bowlers}) [Wickets ↓]` },
                { id: "capped_allrounders" as PoolKey, text: `🧢🔥 Capped All-rounders (${summary.capped_allrounders})` },
                { id: "uncapped" as PoolKey, text: `🌟 All Uncapped (${summary.uncapped})` },
                { id: "uncapped_batters" as PoolKey, text: `🌟🏏 Uncapped Batters (${summary.uncapped_batters}) [Runs ↓]` },
                { id: "uncapped_bowlers" as PoolKey, text: `🌟⚡ Uncapped Bowlers (${summary.uncapped_bowlers}) [Wickets ↓]` },
                { id: "uncapped_allrounders" as PoolKey, text: `🌟🔥 Uncapped All-rounders (${summary.uncapped_allrounders})` },
                { id: "all" as PoolKey, text: `👥 All Players (${summary.total})` },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => selectTab(t.id)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                    activeTab === t.id
                      ? "border border-amber-400 bg-amber-500/20 text-amber-300"
                      : "border border-white/10 bg-white/5 text-slate-300 hover:bg-white/10"
                  }`}
                >
                  {t.text}
                </button>
              ))}
            </div>
          )}

          {/* Sorting Controls Bar (Uses Merge Sort & Quick Sort) */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-[#0d1527] p-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-bold uppercase text-slate-400">Rankings:</span>
              <button
                type="button"
                onClick={() => { setSortKey("runs"); setSortOrder("desc"); setSortAlgo("merge_sort"); }}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-bold ${sortKey === "runs" ? "border-amber-400 bg-amber-500/20 text-amber-300" : "border-white/10 bg-white/5 text-slate-200"}`}
              >
                🏏 Most Career Runs
              </button>
              <button
                type="button"
                onClick={() => { setSortKey("wickets"); setSortOrder("desc"); setSortAlgo("merge_sort"); }}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-bold ${sortKey === "wickets" ? "border-amber-400 bg-amber-500/20 text-amber-300" : "border-white/10 bg-white/5 text-slate-200"}`}
              >
                ⚡ Top Wickets
              </button>
              <button
                type="button"
                onClick={() => { setSortKey("base_price"); setSortOrder("desc"); setSortAlgo("merge_sort"); }}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-bold ${sortKey === "base_price" && sortOrder === "desc" ? "border-amber-400 bg-amber-500/20 text-amber-300" : "border-white/10 bg-white/5 text-slate-200"}`}
              >
                💰 Highest Base Price
              </button>
              <button
                type="button"
                onClick={() => { setSortKey("batting_avg"); setSortOrder("desc"); setSortAlgo("quick_sort"); }}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-bold ${sortKey === "batting_avg" ? "border-amber-400 bg-amber-500/20 text-amber-300" : "border-white/10 bg-white/5 text-slate-200"}`}
              >
                🎯 Batting Average
              </button>
              <button
                type="button"
                onClick={() => { setSortKey("strike_rate"); setSortOrder("desc"); setSortAlgo("quick_sort"); }}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-bold ${sortKey === "strike_rate" ? "border-amber-400 bg-amber-500/20 text-amber-300" : "border-white/10 bg-white/5 text-slate-200"}`}
              >
                🚀 Strike Rate
              </button>
              <button
                type="button"
                onClick={() => setSortOrder((o) => (o === "desc" ? "asc" : "desc"))}
                className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1.5 text-xs font-bold text-slate-200 hover:border-amber-400/40"
              >
                ↕️ {sortOrder === "desc" ? "High → Low" : "Low → High"}
              </button>
            </div>
            <div className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-[11px] font-semibold text-emerald-300">
              {algoLabel}
            </div>
          </div>

          {/* Separated Players Table */}
          <div className="overflow-x-auto rounded-xl border border-white/10 bg-[#0d1527]">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/10 bg-white/5 text-slate-300">
                <tr>
                  <th className="px-4 py-3">Player</th>
                  <th className="px-3 py-3">Role</th>
                  <th className="px-3 py-3">Country</th>
                  <th className="px-3 py-3 text-center">Set</th>
                  <th className="px-3 py-3 text-center">Former</th>
                  <th className="px-3 py-3 text-right">Matches</th>
                  <th className="px-3 py-3 text-right">Runs</th>
                  <th className="px-3 py-3 text-right">Wickets</th>
                  <th className="px-3 py-3 text-right">Avg / SR</th>
                  <th className="px-3 py-3 text-right">Base Price</th>
                  <th className="px-3 py-3 text-center">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {players.slice(0, 40).map((p) => (
                  <tr key={p.player_id} className="hover:bg-white/5">
                    <td className="px-4 py-2.5">
                      <Link href={`/players/${p.player_id}`} className="font-bold text-white hover:text-amber-400">
                        {p.name}
                      </Link>
                      {p.is_overseas === 1 && (
                        <span className="ml-1.5 rounded bg-sky-500/20 px-1.5 py-0.5 text-[10px] text-sky-300">✈️ OS</span>
                      )}
                      {p.is_capped === 0 && (
                        <span className="ml-1.5 rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] text-amber-300">🌟 Uncapped</span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-slate-300">{p.role}</td>
                    <td className="px-3 py-2.5 text-slate-300">{p.country}</td>
                    <td className="px-3 py-2.5 text-center">
                      <span className="rounded bg-white/10 px-2 py-0.5 text-[10px] font-bold text-amber-300">
                        {p.set_code || "BA1"}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-center">
                      {p.former_team ? (
                        <span className={`rounded px-2 py-0.5 text-[10px] font-bold team-bg-${p.former_team.toLowerCase()}`}>
                          {p.former_team}
                        </span>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-right text-slate-300">{p.matches}</td>
                    <td className="px-3 py-2.5 text-right font-bold text-white">{p.runs.toLocaleString("en-IN")}</td>
                    <td className="px-3 py-2.5 text-right font-bold text-rose-400">{p.wickets}</td>
                    <td className="px-3 py-2.5 text-right text-slate-300">
                      {p.batting_avg.toFixed(1)} <span className="text-[10px] text-slate-400">({p.strike_rate.toFixed(1)})</span>
                    </td>
                    <td className="px-3 py-2.5 text-right font-bold text-amber-400">{formatCurrency(p.base_price)}</td>
                    <td className="px-3 py-2.5 text-center">
                      <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold text-emerald-400">
                        {p.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {players.length > 40 && (
              <div className="border-t border-white/10 bg-white/5 px-4 py-2 text-center text-xs text-slate-400">
                Showing top 40 of {players.length} players in pool.{" "}
                <Link href="/players" className="font-bold text-amber-400 underline">
                  View all in Full Roster Hub →
                </Link>
              </div>
            )}
          </div>
        </section>

        {/* Visual Recharts Telemetry */}
        {analytics && <AnalyticsCharts analytics={analytics} />}

        {/* STAGE 2: PRE-AUCTION PREPARATIONS & FRANCHISE CONSTRAINTS */}
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
            <h2 className="text-lg font-extrabold text-amber-400">
              📋 STAGE 2: PRE-AUCTION PREPARATIONS & FRANCHISE CONSTRAINTS
            </h2>
            <Link href="/auction" className="rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-extrabold text-slate-950 hover:bg-amber-400">
              🔨 Enter Live Arena →
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-white/10 bg-[#0d1527] p-4">
              <div className="text-xs text-slate-400">💰 Fixed Franchise Budget</div>
              <div className="mt-1 text-xl font-extrabold text-white">₹120.00 CR</div>
              <div className="text-xs text-slate-400">Per Team BCCI Salary Cap</div>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#0d1527] p-4">
              <div className="text-xs text-slate-400">👥 Squad Size Bounds</div>
              <div className="mt-1 text-xl font-extrabold text-white">18 – 25 PLAYERS</div>
              <div className="text-xs text-slate-400">Min 18 required • Max 25 allowed</div>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#0d1527] p-4">
              <div className="text-xs text-slate-400">✈️ Overseas Player Cap</div>
              <div className="mt-1 text-xl font-extrabold text-white">MAX 8 OVERSEAS</div>
              <div className="text-xs text-slate-400">Paddle locked if quota filled</div>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#0d1527] p-4">
              <div className="text-xs text-slate-400">🃏 Right-To-Match (RTM)</div>
              <div className="mt-1 text-xl font-extrabold text-amber-400">
                {mode === "mega" ? "6 - RETENTIONS" : "0 (MINI AUCTION)"}
              </div>
              <div className="text-xs text-slate-400">
                {mode === "mega" ? "RTM active in Mega Auction" : "RTM disabled in Mini mode"}
              </div>
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border border-white/10 bg-[#0d1527]">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/10 bg-white/5 text-slate-300">
                <tr>
                  <th className="px-3 py-3 text-center">Code</th>
                  <th className="px-3 py-3">Franchise Name (Click for Info & Retentions)</th>
                  <th className="px-3 py-3 text-center">Retentions</th>
                  <th className="px-3 py-3">Retained Players</th>
                  <th className="px-3 py-3 text-center">RTM Cards</th>
                  <th className="px-3 py-3 text-right">Retention Spend</th>
                  <th className="px-3 py-3 text-right">Purse Left</th>
                  <th className="px-3 py-3 text-center">Squad</th>
                  <th className="px-3 py-3 text-center">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {teams.map((t) => (
                  <tr key={t.team_id} className="hover:bg-white/5">
                    <td className="px-3 py-2.5 text-center">
                      <span className={`rounded px-2.5 py-1 text-[11px] font-extrabold team-bg-${t.short_code.toLowerCase()}`}>
                        {t.short_code}
                      </span>
                    </td>
                    <td
                      onClick={() => setModalTeam(t.short_code)}
                      className="cursor-pointer px-3 py-2.5"
                    >
                      <div className="font-bold text-amber-400 underline">{t.team_name}</div>
                      <div className="text-[10px] text-slate-400">🔍 Click for Squad, Retentions & Pick Planner</div>
                    </td>
                    <td className="px-3 py-2.5 text-center font-bold text-white">{t.retentions_count} / 6</td>
                    <td className="px-3 py-2.5 text-slate-400">{t.retained_names || "None"}</td>
                    <td className="px-3 py-2.5 text-center font-bold text-amber-300">
                      {mode === "mega" ? `🃏 ${t.rtm_cards}` : "0"}
                    </td>
                    <td className="px-3 py-2.5 text-right font-bold text-rose-400">{t.retention_spend_fmt}</td>
                    <td className="px-3 py-2.5 text-right font-bold text-emerald-400">{t.remaining_budget_fmt}</td>
                    <td className="px-3 py-2.5 text-center font-bold text-white">{t.total_squad_size} / 25</td>
                    <td className="px-3 py-2.5 text-center">
                      <button
                        type="button"
                        onClick={() => setModalTeam(t.short_code)}
                        className="rounded-lg bg-sky-500/20 px-2.5 py-1 text-[11px] font-bold text-sky-300 hover:bg-sky-500/30"
                      >
                        📋 Team Info
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* STAGE 3: INITIAL UNSOLD PLAYERS ROUND */}
        <section className="space-y-4 pb-8">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
            <h2 className="text-lg font-extrabold text-amber-400">
              ⚡ STAGE 3: INITIAL UNSOLD PLAYERS ROUND (COMES AT LAST ONLY)
            </h2>
          </div>
          <div className="flex flex-col justify-between gap-4 rounded-xl border border-amber-500/30 bg-[#0d1527] p-5 sm:flex-row sm:items-center">
            <div>
              <h3 className="text-base font-extrabold text-white">🔄 RE-AUCTION ROUND: INITIAL UNSOLD PLAYERS</h3>
              <p className="mt-1 text-xs text-slate-400">
                BCCI Auction Rule: Players who went unsold return under the hammer strictly at the end of the auction. Any franchise can bid ({unsoldPlayers.length} queued).
              </p>
            </div>
            <Link href="/auction" className="shrink-0 rounded-lg bg-amber-500 px-4 py-2 text-xs font-extrabold text-slate-950 hover:bg-amber-400">
              🔨 Enter Live Arena →
            </Link>
          </div>
        </section>
      </main>

      <TeamDossierModal
        teamCode={modalTeam}
        mode={mode}
        onClose={() => setModalTeam(null)}
        onUpdated={loadDashboardMeta}
      />
    </div>
  );
}
