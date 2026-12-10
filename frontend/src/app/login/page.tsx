"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import NavBar from "@/components/NavBar";
import { auctionApi } from "@/lib/api";

const DEMO_ACCOUNTS = [
  { label: "BCCI Admin", email: "admin@ipl.local", pw: "ipladmin2026", role: "Full Roster + Reset + Mode" },
  { label: "Auctioneer", email: "auctioneer@ipl.local", pw: "auction2026", role: "Hammer + Nominate + Bid" },
  { label: "CSK Desk", email: "csk@ipl.local", pw: "franchise2026", role: "Bid / RTM / Retain CSK" },
  { label: "MI Desk", email: "mi@ipl.local", pw: "franchise2026", role: "Bid / RTM / Retain MI" },
  { label: "RCB Desk", email: "rcb@ipl.local", pw: "franchise2026", role: "Bid / RTM / Retain RCB" },
  { label: "Viewer", email: "viewer@ipl.local", pw: "viewer2026", role: "Read-Only Spectator" },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("admin@ipl.local");
  const [password, setPassword] = useState("ipladmin2026");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await auctionApi.login(email, password);
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen">
      <NavBar />
      <main className="mx-auto max-w-2xl px-4 py-12">
        <div className="rounded-2xl border border-amber-500/30 bg-[#0d1527] p-8 shadow-2xl">
          <h1 className="text-2xl font-extrabold text-white">🔐 Franchise &amp; Host Desk Sign In</h1>
          <p className="mt-1 text-sm text-slate-400">
            Sign in as BCCI Admin, Auctioneer, Franchise Desk, or Spectator to manage retentions and live bidding.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="mb-1 block text-xs font-bold uppercase text-slate-300">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="w-full rounded-lg border border-white/15 bg-[#060d1b] px-4 py-2.5 text-sm text-white focus:border-amber-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase text-slate-300">Password</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="w-full rounded-lg border border-white/15 bg-[#060d1b] px-4 py-2.5 text-sm text-white focus:border-amber-400 focus:outline-none"
              />
            </div>

            {error && (
              <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs text-rose-300">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-lg bg-gradient-to-r from-amber-500 to-orange-500 py-2.5 text-sm font-extrabold text-slate-950 hover:from-amber-400 hover:to-orange-400"
            >
              {loading ? "Signing In..." : "Sign In to Auction Desk"}
            </button>
          </form>

          <div className="mt-8 border-t border-white/10 pt-6">
            <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-amber-400">
              Quick-Fill Official Role Accounts
            </h2>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword(acc.pw);
                  }}
                  className="rounded-lg border border-white/10 bg-white/5 p-3 text-left transition hover:border-amber-400/50 hover:bg-white/10"
                >
                  <div className="text-xs font-bold text-white">{acc.label}</div>
                  <div className="text-[11px] text-amber-300">{acc.email}</div>
                  <div className="text-[11px] text-slate-400">{acc.role}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
