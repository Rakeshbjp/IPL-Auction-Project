"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import NavBar from "@/components/NavBar";
import { auctionApi, formatCurrency, getStoredUser } from "@/lib/api";
import type { Player, PoolSummary, UserProfile } from "@/types/auction";

export default function PlayersHubPage() {
  const [cap, setCap] = useState<"all" | "capped" | "uncapped">("all");
  const [role, setRole] = useState<string>("");
  const [sort, setSort] = useState<string>("");
  const [algo, setAlgo] = useState<"auto" | "merge_sort" | "quick_sort">("auto");
  const [search, setSearch] = useState<string>("");
  const [minPrice, setMinPrice] = useState<string>("");
  const [maxPrice, setMaxPrice] = useState<string>("");
  const [players, setPlayers] = useState<Player[]>([]);
  const [summary, setSummary] = useState<PoolSummary | null>(null);
  const [algoLabel, setAlgoLabel] = useState<string>("");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [showAdd, setShowAdd] = useState(false);

  const [newName, setNewName] = useState("");
  const [newRole, setNewRole] = useState<"Batsman" | "Bowler" | "Allrounder" | "Wicketkeeper">("Batsman");
  const [newCountry, setNewCountry] = useState("India");
  const [newBaseCr, setNewBaseCr] = useState("1.0");
  const [newCapped, setNewCapped] = useState("1");

  const loadPlayers = useCallback(async () => {
    try {
      const res = await auctionApi.getPlayers({
        cap,
        role,
        sort,
        algo,
        q: search,
        min_price: minPrice ? Number(minPrice) * 10_000_000 : undefined,
        max_price: maxPrice ? Number(maxPrice) * 10_000_000 : undefined,
        limit: 300,
      });
      setPlayers(res.items);
      setSummary(res.summary);
      const rawAlgo = res.sort_algorithm || "";
      const friendlyAlgo = rawAlgo.includes("Quick")
        ? "IPL Form & Strike Efficiency Order"
        : rawAlgo.includes("Merge")
          ? "IPL Official Career & Base Valuation Order"
          : rawAlgo;
      setAlgoLabel(friendlyAlgo);
    } catch {
      // ignore transient fetch errors while typing
    }
  }, [cap, role, sort, algo, search, minPrice, maxPrice]);

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  useEffect(() => {
    loadPlayers();
  }, [loadPlayers]);

  const handleCreatePlayer = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await auctionApi.createPlayer({
        name: newName,
        role: newRole,
        country: newCountry,
        base_price: Number(newBaseCr) * 10_000_000,
        is_capped: Number(newCapped),
        set_code: newCapped === "0" ? "UN1" : "BA1",
      });
      setNewName("");
      setShowAdd(false);
      await loadPlayers();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Admin permission required");
    }
  };

  const handleDelete = async (id: number, name: string) => {
    if (!confirm(`Delete ${name}?`)) return;
    try {
      await auctionApi.deletePlayer(id);
      await loadPlayers();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="min-h-screen">
      <NavBar />
      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-white">👥 IPL Registered Players Roster</h1>
            <p className="text-xs text-slate-400">
              Showing {players.length} players • {algoLabel}
            </p>
          </div>
          {user?.role === "admin" && (
            <button
              type="button"
              onClick={() => setShowAdd((s) => !s)}
              className="rounded-lg bg-amber-500 px-4 py-2 text-xs font-extrabold text-slate-950 hover:bg-amber-400"
            >
              + Register New Player (Admin)
            </button>
          )}
        </div>

        {showAdd && (
          <form onSubmit={handleCreatePlayer} className="grid grid-cols-1 gap-3 rounded-xl border border-amber-500/30 bg-[#0d1527] p-4 sm:grid-cols-6">
            <input value={newName} onChange={(e) => setNewName(e.target.value)} required placeholder="Player Name" className="rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white sm:col-span-2" />
            <select value={newRole} onChange={(e) => setNewRole(e.target.value as typeof newRole)} className="rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white">
              <option value="Batsman">Batsman</option>
              <option value="Bowler">Bowler</option>
              <option value="Allrounder">Allrounder</option>
              <option value="Wicketkeeper">Wicketkeeper</option>
            </select>
            <input value={newCountry} onChange={(e) => setNewCountry(e.target.value)} required placeholder="Country" className="rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white" />
            <input value={newBaseCr} onChange={(e) => setNewBaseCr(e.target.value)} type="number" step="0.1" placeholder="Base (Cr)" className="rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white" />
            <div className="flex gap-2">
              <select value={newCapped} onChange={(e) => setNewCapped(e.target.value)} className="rounded-lg border border-white/15 bg-[#060d1b] px-2 py-2 text-xs text-white">
                <option value="1">Capped</option>
                <option value="0">Uncapped</option>
              </select>
              <button type="submit" className="flex-1 rounded-lg bg-emerald-500 px-3 py-2 text-xs font-bold text-slate-950">Save</button>
            </div>
          </form>
        )}

        {/* Quick Separated Role Shortcuts */}
        <div className="space-y-3 rounded-xl border border-white/10 bg-[#0d1527] p-4">
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => setCap("all")} className={`rounded-lg px-3 py-1.5 text-xs font-bold ${cap === "all" ? "bg-amber-500 text-slate-950" : "bg-white/5 text-slate-300"}`}>
              👥 All ({summary?.total || 255})
            </button>
            <button type="button" onClick={() => setCap("capped")} className={`rounded-lg px-3 py-1.5 text-xs font-bold ${cap === "capped" ? "bg-amber-500 text-slate-950" : "bg-white/5 text-slate-300"}`}>
              🧢 Capped ({summary?.capped || 152})
            </button>
            <button type="button" onClick={() => setCap("uncapped")} className={`rounded-lg px-3 py-1.5 text-xs font-bold ${cap === "uncapped" ? "bg-amber-500 text-slate-950" : "bg-white/5 text-slate-300"}`}>
              🌟 Uncapped ({summary?.uncapped || 103})
            </button>
            <span className="mx-1 border-l border-white/10" />
            {["", "Batsman", "Bowler", "Allrounder", "Wicketkeeper"].map((r) => (
              <button
                key={r || "all_roles"}
                type="button"
                onClick={() => { setRole(r); setSort(""); }}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold ${role === r ? "bg-sky-500 text-slate-950" : "bg-white/5 text-slate-300"}`}
              >
                {r || "All Roles"}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            <span className="py-1 text-xs font-bold text-amber-400">Quick Shortcuts:</span>
            <button type="button" onClick={() => { setCap("capped"); setRole("Batsman"); setSort("runs"); setAlgo("merge_sort"); }} className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-200 hover:border-amber-400">
              🧢🏏 Capped Batters (Runs ↓)
            </button>
            <button type="button" onClick={() => { setCap("capped"); setRole("Bowler"); setSort("wickets"); setAlgo("merge_sort"); }} className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-200 hover:border-amber-400">
              🧢⚡ Capped Bowlers (Wickets ↓)
            </button>
            <button type="button" onClick={() => { setCap("uncapped"); setRole("Batsman"); setSort("runs"); setAlgo("merge_sort"); }} className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-200 hover:border-amber-400">
              🌟🏏 Uncapped Batters (Runs ↓)
            </button>
            <button type="button" onClick={() => { setCap("uncapped"); setRole("Bowler"); setSort("wickets"); setAlgo("merge_sort"); }} className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-200 hover:border-amber-400">
              🌟⚡ Uncapped Bowlers (Wickets ↓)
            </button>
            <button type="button" onClick={() => { setSort("batting_avg"); setAlgo("quick_sort"); }} className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-200 hover:border-amber-400">
              🎯 Highest Batting Average ↓
            </button>
          </div>

          {/* Search & Base Price Range Filter */}
          <div className="flex flex-wrap gap-2 pt-2">
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Filter by name..." className="flex-1 rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white" />
            <input value={minPrice} onChange={(e) => setMinPrice(e.target.value)} type="number" step="0.1" placeholder="Min Base Price (Cr)" className="w-40 rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white" />
            <input value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} type="number" step="0.1" placeholder="Max Base Price (Cr)" className="w-40 rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white" />
          </div>
        </div>

        <div className="overflow-x-auto rounded-xl border border-white/10 bg-[#0d1527]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/10 bg-white/5 text-slate-300">
              <tr>
                <th className="px-3 py-3">#</th>
                <th className="px-3 py-3">Name</th>
                <th className="px-3 py-3">Cat</th>
                <th className="px-3 py-3">Role</th>
                <th className="px-3 py-3">Country</th>
                <th className="px-3 py-3 text-right">Base Price</th>
                <th className="px-3 py-3 text-right">Runs</th>
                <th className="px-3 py-3 text-right">Avg / SR</th>
                <th className="px-3 py-3 text-right">Wickets</th>
                <th className="px-3 py-3 text-center">Status</th>
                <th className="px-3 py-3 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {players.map((p) => (
                <tr key={p.player_id} className="hover:bg-white/5">
                  <td className="px-3 py-2 text-slate-400">#{p.player_id}</td>
                  <td className="px-3 py-2 font-bold text-white">
                    <Link href={`/players/${p.player_id}`} className="hover:text-amber-400">{p.name}</Link>
                  </td>
                  <td className="px-3 py-2">{p.is_capped ? "🧢 Capped" : "🌟 Uncapped"}</td>
                  <td className="px-3 py-2 text-slate-300">{p.role}</td>
                  <td className="px-3 py-2 text-slate-300">{p.country}</td>
                  <td className="px-3 py-2 text-right font-bold text-amber-400">{formatCurrency(p.base_price)}</td>
                  <td className="px-3 py-2 text-right font-bold text-white">{p.runs}</td>
                  <td className="px-3 py-2 text-right text-slate-300">{p.batting_avg.toFixed(1)} / {p.strike_rate.toFixed(1)}</td>
                  <td className="px-3 py-2 text-right font-bold text-rose-400">{p.wickets}</td>
                  <td className="px-3 py-2 text-center text-emerald-400">{p.status}</td>
                  <td className="px-3 py-2 text-center">
                    <div className="flex justify-center gap-1.5">
                      <Link href={`/players/${p.player_id}`} className="rounded border border-white/15 px-2 py-1 text-[10px] text-white">Profile</Link>
                      {user?.role === "admin" && (
                        <button type="button" onClick={() => handleDelete(p.player_id, p.name)} className="rounded border border-rose-500/40 px-2 py-1 text-[10px] text-rose-300">
                          Del
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}
