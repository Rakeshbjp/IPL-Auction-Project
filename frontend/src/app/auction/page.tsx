"use client";

import React, { useCallback, useEffect, useState } from "react";
import NavBar from "@/components/NavBar";
import { auctionApi, formatCurrency, getStoredUser } from "@/lib/api";
import { useAuctionSocket, type AuctionWsEvent } from "@/lib/ws";
import type { AuctionState, Team, UserProfile } from "@/types/auction";

export default function LiveAuctionPage() {
  const [state, setState] = useState<AuctionState | null>(null);
  const [teams, setTeams] = useState<Team[]>([]);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [gavelText, setGavelText] = useState("Auction podium live. Ready for opening bids!");
  const [rtmChallenge, setRtmChallenge] = useState<{
    player_id: number;
    player_name: string;
    former_team: Team;
    final_price: number;
    final_price_fmt: string;
  } | null>(null);
  const [busy, setBusy] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [st, tm] = await Promise.all([
        auctionApi.getAuctionState(),
        auctionApi.getTeams(),
      ]);
      setState(st);
      setTeams(tm.items);
    } catch {
      // ignore transient network polling failure
    }
  }, []);

  useEffect(() => {
    setUser(getStoredUser());
    loadData();
  }, [loadData]);

  const handleWsEvent = useCallback(
    (evt: AuctionWsEvent) => {
      if (evt.event === "BID_PLACED") {
        setGavelText(
          `🔨 ${evt.data.team_code} bids ${evt.data.bid_amount_fmt} for ${evt.data.player_name}! Next slab: ${evt.data.next_bid_fmt}`
        );
      } else if (evt.event === "PLAYER_SOLD") {
        setGavelText(
          `🎉 SOLD! ${evt.data.player_name} -> ${evt.data.team_code} for ${evt.data.sold_price_fmt}${
            evt.data.rtm_invoked ? " (via RTM!)" : ""
          }`
        );
        setRtmChallenge(null);
      } else if (evt.event === "PLAYER_UNSOLD") {
        setGavelText(`❌ ${evt.data.player_name} marked ${evt.data.status}. Queued for End Round!`);
      } else if (evt.event === "RTM_CHALLENGE") {
        setRtmChallenge(evt.data as unknown as typeof rtmChallenge);
      }
      loadData();
    },
    [loadData]
  );

  useAuctionSocket(handleWsEvent);

  const isHost = user?.role === "admin" || user?.role === "auctioneer";

  const canTeamUserBid = (t: Team) => {
    if (!user) return false;
    if (isHost) return true;
    return user.role === "franchise" && user.team_id === t.team_id;
  };

  const handleRaisePaddle = async (t: Team) => {
    if (!state?.active_player) return;
    setBusy(true);
    try {
      const res = await auctionApi.placeBid(state.active_player.player_id, t.team_id);
      setGavelText(res.message);
      await loadData();
    } catch (e) {
      alert(e instanceof Error ? e.message : "Bid rejected");
    } finally {
      setBusy(false);
    }
  };

  const handleHammer = async (action: "SOLD" | "UNSOLD") => {
    if (!state?.active_player) return;
    setBusy(true);
    try {
      const res = await auctionApi.bangHammer(state.active_player.player_id, action);
      setGavelText(res.message);
      if (res.data?.rtm_pending && res.data?.former_team) {
        setRtmChallenge(res.data as unknown as typeof rtmChallenge);
      }
      await loadData();
    } catch (e) {
      alert(e instanceof Error ? e.message : "Hammer failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSimulate = async () => {
    setBusy(true);
    try {
      const res = await auctionApi.simulateNext();
      setGavelText(res.message);
      await loadData();
    } catch (e) {
      alert(e instanceof Error ? e.message : "Simulation failed");
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    if (!confirm("Reset entire auction (255 players Available, ₹120 Cr restored)?")) return;
    try {
      const res = await auctionApi.resetAuction();
      setGavelText(res.message);
      await loadData();
    } catch (e) {
      alert(e instanceof Error ? e.message : "Admin login required");
    }
  };

  const handleRtmDecision = async (accept: boolean) => {
    if (!rtmChallenge) return;
    try {
      const res = await auctionApi.decideRtm(
        rtmChallenge.player_id,
        rtmChallenge.former_team.team_id,
        accept,
        rtmChallenge.final_price
      );
      setGavelText(res.message);
      setRtmChallenge(null);
      await loadData();
    } catch (e) {
      alert(e instanceof Error ? e.message : "RTM authorization error");
    }
  };

  const activePlayer = state?.active_player;

  return (
    <div className="min-h-screen">
      <NavBar mode={state?.mode || "mega"} onModeChanged={() => loadData()} />

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6">
        {/* Stage Header */}
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-amber-500/30 bg-[#0d1527] p-5">
          <div>
            <h1 className="text-2xl font-extrabold text-white">🏆 TATA IPL 2026 LIVE AUCTION ARENA</h1>
            <p className="mt-1 text-xs text-slate-400">
              Live Bidding Room &amp; Franchise Desks • Mode:{" "}
              <span className="font-bold uppercase text-amber-400">
                {state?.mode === "mini" ? "⚡ Mini Auction (0 RTM)" : "⭐ Mega Auction (RTM Active)"}
              </span>
            </p>
          </div>
          {state && (
            <div className="flex flex-wrap items-center gap-3">
              <div className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs">
                Sold: <strong className="text-emerald-400">{state.stats.sold}</strong>
              </div>
              <div className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs">
                Available: <strong className="text-sky-400">{state.stats.available}</strong>
              </div>
              <div className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs">
                End Unsold Queue: <strong className="text-amber-400">{state.unsold_queue_count}</strong>
              </div>
              <div className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs">
                Total Spend: <strong className="text-amber-300">{state.stats.total_spent_fmt}</strong>
              </div>
              {user?.role === "admin" && (
                <button
                  type="button"
                  onClick={handleReset}
                  className="rounded-lg border border-rose-500/40 bg-rose-500/15 px-3 py-1.5 text-xs font-bold text-rose-300 hover:bg-rose-500/25"
                >
                  🔄 Reset Auction
                </button>
              )}
            </div>
          )}
        </div>

        {/* Active Player Podium */}
        {activePlayer ? (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Holographic Player Card */}
            <div className="rounded-2xl border-2 border-amber-500/50 bg-gradient-to-b from-[#111c33] to-[#080f1f] p-6 text-center shadow-2xl lg:col-span-5">
              <div className="text-xs font-bold tracking-widest text-amber-400">
                {activePlayer.set_name || "OFFICIAL PLAYER ON THE BLOCK"}
              </div>
              <div className="mx-auto my-4 flex h-20 w-20 items-center justify-center rounded-full border-2 border-amber-400 bg-amber-500/15 text-4xl">
                🏏
              </div>
              <h2 className="text-2xl font-black uppercase text-white">{activePlayer.name}</h2>
              <div className="mt-1 flex flex-wrap items-center justify-center gap-2 text-xs text-slate-300">
                <span className="font-bold text-amber-300">{activePlayer.role}</span>
                <span>•</span>
                <span>{activePlayer.country}</span>
                {activePlayer.former_team && (
                  <span className={`rounded px-2 py-0.5 text-[10px] font-bold team-bg-${activePlayer.former_team.toLowerCase()}`}>
                    Former: {activePlayer.former_team}
                  </span>
                )}
              </div>

              <div className="mt-5 grid grid-cols-5 gap-2 rounded-xl border border-white/10 bg-[#060d1b] p-3 text-center">
                <div>
                  <div className="text-[10px] text-slate-400">MAT</div>
                  <div className="text-sm font-bold text-white">{activePlayer.matches}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">RUNS</div>
                  <div className="text-sm font-bold text-amber-400">{activePlayer.runs}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">AVG</div>
                  <div className="text-sm font-bold text-white">{activePlayer.batting_avg.toFixed(1)}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">SR</div>
                  <div className="text-sm font-bold text-white">{activePlayer.strike_rate.toFixed(1)}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">WKTS</div>
                  <div className="text-sm font-bold text-rose-400">{activePlayer.wickets}</div>
                </div>
              </div>

              <div className="mt-4 rounded-xl border border-amber-500/40 bg-amber-500/10 py-2">
                <div className="text-[10px] font-bold text-amber-300">BASE PRICE</div>
                <div className="text-xl font-black text-amber-400">{formatCurrency(activePlayer.base_price)}</div>
              </div>
            </div>

            {/* Auctioneer Console & LIFO Bid Stack */}
            <div className="flex flex-col justify-between space-y-4 rounded-2xl border border-white/10 bg-[#0d1527] p-6 lg:col-span-7">
              <div className="rounded-xl border border-amber-500/30 bg-[#060d1b] p-5 text-center">
                <div className="text-xs font-bold tracking-wider text-slate-400">CURRENT HIGHEST BID</div>
                <div className="mt-1 text-4xl font-black text-emerald-400">
                  {formatCurrency(state?.current_bid)}
                </div>
                <div className="mt-2 text-xs text-slate-300">
                  Held by:{" "}
                  <strong className="rounded bg-white/10 px-2 py-0.5 text-amber-300">
                    {state?.highest_team_code || "OPENING AT BASE PRICE"}
                  </strong>{" "}
                  • Next Valid Raise: <strong className="text-white">{formatCurrency(state?.next_bid_amount)}</strong>
                </div>
              </div>

              <div className="rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-xs font-semibold text-amber-300">
                🔨 {gavelText}
              </div>

              {/* LIFO Bid History Stack */}
              <div className="rounded-xl border border-white/10 bg-[#060d1b] p-3">
                <div className="mb-2 text-[11px] font-bold uppercase text-slate-400">
                  📜 Live Bid Trail (Latest Bids First)
                </div>
                {state?.bid_history && state.bid_history.length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {state.bid_history.slice(0, 6).map((b, i) => (
                      <span
                        key={`${b.team_code}-${b.bid_amount}-${i}`}
                        className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs"
                      >
                        <strong className="text-amber-300">{b.team_code}</strong>: {formatCurrency(b.bid_amount)}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No paddles raised yet for {activePlayer.name}.</p>
                )}
              </div>

              {/* Auctioneer Control Deck */}
              {isHost ? (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  <button
                    type="button"
                    disabled={busy || !state?.highest_team_id}
                    onClick={() => handleHammer("SOLD")}
                    className="rounded-xl bg-gradient-to-r from-emerald-500 to-green-600 px-4 py-3 text-xs font-black text-slate-950 disabled:opacity-40"
                  >
                    🔨 Bang Gavel (SOLD)
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleHammer("UNSOLD")}
                    className="rounded-xl border border-rose-500/40 bg-rose-500/15 px-4 py-3 text-xs font-bold text-rose-300"
                  >
                    ❌ Pass as UNSOLD
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleSimulate}
                    className="rounded-xl bg-amber-500 px-4 py-3 text-xs font-black text-slate-950"
                  >
                    ⏩ Simulate Next Player
                  </button>
                </div>
              ) : (
                <div className="rounded-lg border border-sky-500/20 bg-sky-500/5 px-4 py-2 text-xs text-sky-300">
                  {user?.role === "franchise"
                    ? `Signed in as ${user.team_code} Desk — click your ${user.team_code} paddle below to bid!`
                    : "Sign in as Franchise Owner or Auctioneer to raise paddles & hammer players."}
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="rounded-2xl border border-white/10 bg-[#0d1527] p-12 text-center">
            <h2 className="text-2xl font-extrabold text-amber-400">🏆 AUCTION COMPLETE!</h2>
            <p className="mt-2 text-sm text-slate-400">All players have been processed.</p>
          </div>
        )}

        {/* 10 Franchise Bidding Desks */}
        <section className="space-y-3">
          <h3 className="text-base font-extrabold text-white">🏢 10 FRANCHISE BIDDING DESKS</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-5">
            {teams.map((t) => {
              const allowed = canTeamUserBid(t);
              const isHolding = state?.highest_team_id === t.team_id;
              return (
                <div
                  key={t.team_id}
                  className={`rounded-xl border p-3.5 transition ${
                    isHolding ? "border-emerald-400 bg-emerald-500/10 ring-1 ring-emerald-400" : "border-white/10 bg-[#0d1527]"
                  }`}
                >
                  <div className={`mb-2 flex items-center justify-between rounded-lg px-2.5 py-1.5 text-xs font-extrabold team-bg-${t.short_code.toLowerCase()}`}>
                    <span>{t.short_code}</span>
                    {isHolding && <span>TOP BID</span>}
                  </div>
                  <div className="space-y-1 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-400">Purse:</span>
                      <strong className="text-emerald-400">{t.remaining_budget_fmt}</strong>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Squad:</span>
                      <span className="font-bold text-white">{t.total_squad_size}/25</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Overseas:</span>
                      <span className="font-bold text-sky-400">{t.overseas_count}/8</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">RTM:</span>
                      <span className="font-bold text-amber-300">{state?.mode === "mega" ? t.rtm_cards : "0"}</span>
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={busy || !allowed || !activePlayer || isHolding}
                    onClick={() => handleRaisePaddle(t)}
                    className={`mt-3 w-full rounded-lg py-2 text-xs font-extrabold transition ${
                      allowed && !isHolding && activePlayer
                        ? "bg-amber-500 text-slate-950 hover:bg-amber-400"
                        : "cursor-not-allowed bg-white/5 text-slate-500"
                    }`}
                  >
                    {isHolding ? "✋ HOLDING BID" : `✋ BID ${t.short_code}`}
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      </main>

      {/* RTM Modal */}
      {rtmChallenge && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4">
          <div className="w-full max-w-md rounded-2xl border-2 border-amber-400 bg-[#0d1527] p-6 text-center shadow-2xl">
            <div className="text-4xl">🃏</div>
            <h3 className="mt-2 text-xl font-black text-amber-400">RIGHT-TO-MATCH CHALLENGE</h3>
            <p className="mt-2 text-sm text-slate-300">
              <strong className="text-white">{rtmChallenge.former_team.team_name}</strong> ({rtmChallenge.former_team.short_code}) can match{" "}
              <strong className="text-emerald-400">{rtmChallenge.final_price_fmt}</strong> for{" "}
              <strong className="text-white">{rtmChallenge.player_name}</strong>!
            </p>
            <div className="mt-5 flex flex-col gap-2">
              <button
                type="button"
                onClick={() => handleRtmDecision(true)}
                className="rounded-xl bg-amber-500 py-2.5 text-xs font-black text-slate-950 hover:bg-amber-400"
              >
                ⚡ Exercise RTM Card & Retain
              </button>
              <button
                type="button"
                onClick={() => handleRtmDecision(false)}
                className="rounded-xl border border-white/15 py-2.5 text-xs font-bold text-slate-300 hover:bg-white/10"
              >
                Decline RTM (Sell to Highest Bidder)
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
