"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import NavBar from "@/components/NavBar";
import { auctionApi, formatCurrency, getStoredUser } from "@/lib/api";
import type { Player, UserProfile } from "@/types/auction";

export default function PlayerDetailPage() {
  const params = useParams<{ id: string }>();
  const playerId = Number(params?.id);
  const [player, setPlayer] = useState<Player | null>(null);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [editRuns, setEditRuns] = useState("");
  const [editWkts, setEditWkts] = useState("");

  useEffect(() => {
    setUser(getStoredUser());
    if (!playerId) return;
    auctionApi
      .getPlayer(playerId)
      .then((p) => {
        setPlayer(p);
        setEditRuns(String(p.runs));
        setEditWkts(String(p.wickets));
      })
      .catch(() => {});
  }, [playerId]);

  const handleUpdateStats = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!player) return;
    try {
      const updated = await auctionApi.updatePlayerStats(player.player_id, {
        runs: Number(editRuns),
        wickets: Number(editWkts),
      });
      setPlayer(updated);
      alert("Player career statistics updated!");
    } catch (err) {
      alert(err instanceof Error ? err.message : "Update failed (Admin required)");
    }
  };

  if (!player) {
    return (
      <div className="min-h-screen">
        <NavBar />
        <div className="p-12 text-center text-slate-400">Loading player dossier...</div>
      </div>
    );
  }

  const chartData = [
    { metric: "Matches", value: player.matches },
    { metric: "Bat Avg", value: Number(player.batting_avg.toFixed(1)) },
    { metric: "Strike Rate", value: Number(player.strike_rate.toFixed(1)) },
    { metric: "Fours", value: player.fours },
    { metric: "Sixes", value: player.sixes },
    { metric: "Wickets", value: player.wickets },
  ];

  return (
    <div className="min-h-screen">
      <NavBar />
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-6">
        <Link href="/players" className="text-xs font-bold text-amber-400 hover:underline">
          ← Back to Player Directory
        </Link>

        <div className="rounded-2xl border border-amber-500/30 bg-[#0d1527] p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-bold text-amber-300">
                {player.is_capped ? "🧢 CAPPED" : "🌟 UNCAPPED"} • {player.role.toUpperCase()}
              </span>
              <h1 className="mt-2 text-3xl font-black text-white">{player.name}</h1>
              <p className="text-sm text-slate-400">
                {player.country} • Impact Rating: <strong className="text-sky-400">{player.impact_score}</strong>
              </p>
            </div>
            <div className="text-right">
              <div className="text-xs text-slate-400">Base Valuation</div>
              <div className="text-2xl font-black text-amber-400">{formatCurrency(player.base_price)}</div>
              <div className="text-xs font-bold text-emerald-400">{player.status}</div>
            </div>
          </div>

          <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-lg bg-white/5 p-3">
              <div className="text-xs text-slate-400">Career Runs</div>
              <div className="text-xl font-extrabold text-white">{player.runs.toLocaleString("en-IN")}</div>
            </div>
            <div className="rounded-lg bg-white/5 p-3">
              <div className="text-xs text-slate-400">Batting Avg / SR</div>
              <div className="text-xl font-extrabold text-amber-300">
                {player.batting_avg.toFixed(2)} / {player.strike_rate.toFixed(1)}
              </div>
            </div>
            <div className="rounded-lg bg-white/5 p-3">
              <div className="text-xs text-slate-400">Career Wickets</div>
              <div className="text-xl font-extrabold text-rose-400">{player.wickets}</div>
            </div>
            <div className="rounded-lg bg-white/5 p-3">
              <div className="text-xs text-slate-400">Economy Rate</div>
              <div className="text-xl font-extrabold text-sky-400">{player.bowling_economy.toFixed(2)}</div>
            </div>
          </div>

          <div className="mt-6 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" />
                <XAxis dataKey="metric" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#0d1527", borderColor: "#f59e0b" }} />
                <Bar dataKey="value" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {user?.role === "admin" && (
            <form onSubmit={handleUpdateStats} className="mt-6 flex flex-wrap items-end gap-3 border-t border-white/10 pt-5">
              <div>
                <label className="mb-1 block text-xs text-slate-400">Update Runs</label>
                <input type="number" value={editRuns} onChange={(e) => setEditRuns(e.target.value)} className="rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white" />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Update Wickets</label>
                <input type="number" value={editWkts} onChange={(e) => setEditWkts(e.target.value)} className="rounded-lg border border-white/15 bg-[#060d1b] px-3 py-2 text-xs text-white" />
              </div>
              <button type="submit" className="rounded-lg bg-amber-500 px-4 py-2 text-xs font-extrabold text-slate-950">
                Save Stats (Admin)
              </button>
            </form>
          )}
        </div>
      </main>
    </div>
  );
}
