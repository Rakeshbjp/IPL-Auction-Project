"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { auctionApi, getStoredUser } from "@/lib/api";
import type { UserProfile } from "@/types/auction";

export default function NavBar({
  mode = "mega",
  onModeChanged,
}: {
  mode?: "mega" | "mini";
  onModeChanged?: (next: "mega" | "mini") => void;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [switching, setSwitching] = useState(false);

  useEffect(() => {
    setUser(getStoredUser());
  }, [pathname]);

  const handleModeSwitch = async (target: "mega" | "mini") => {
    setSwitching(true);
    try {
      await auctionApi.switchMode(target);
      onModeChanged?.(target);
      router.refresh();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Failed to switch mode (Login as Admin/Auctioneer)");
    } finally {
      setSwitching(false);
    }
  };

  const handleLogout = async () => {
    await auctionApi.logout();
    setUser(null);
    router.refresh();
  };

  const canManageMode = user?.role === "admin" || user?.role === "auctioneer";

  return (
    <header className="sticky top-0 z-50 border-b border-amber-500/20 bg-[#081022]/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3">
        <Link href="/" className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-amber-400 to-amber-600 text-xl shadow-lg shadow-amber-500/20">
            🏏
          </div>
          <div>
            <div className="text-base font-extrabold tracking-wide text-white">
              TATA IPL <span className="text-amber-400">AUCTION 2026</span>
            </div>
            <div className="text-[11px] text-slate-400">
              Next.js + FastAPI + Supabase PgBouncer + Redis + Celery
            </div>
          </div>
        </Link>

        <nav className="flex flex-wrap items-center gap-2 text-sm font-semibold">
          <Link
            href="/"
            className={`rounded-lg px-3 py-2 transition ${
              pathname === "/" ? "bg-white/10 text-amber-400" : "text-slate-300 hover:bg-white/5 hover:text-white"
            }`}
          >
            🏛️ Command Hub
          </Link>

          {/* LIVE AUCTION ARENA DROPDOWN (Mega / Mini Mode + Open Live Auction Arena button) */}
          <div
            className="relative"
            onMouseEnter={() => setDropdownOpen(true)}
            onMouseLeave={() => setDropdownOpen(false)}
          >
            <Link
              href="/auction"
              onClick={(e) => {
                if (typeof window !== "undefined" && window.innerWidth <= 768) {
                  e.preventDefault();
                  setDropdownOpen((prev) => !prev);
                }
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-amber-600 to-orange-600 px-3.5 py-2 text-white shadow-lg shadow-amber-600/30 transition hover:from-amber-500 hover:to-orange-500 ${
                pathname === "/auction" ? "ring-2 ring-amber-300" : ""
              }`}
            >
              <span>🔨 LIVE AUCTION ARENA</span>
              <span className="text-xs">▾</span>
            </Link>

            {dropdownOpen && (
              <div className="absolute left-1/2 top-full z-50 mt-2 w-80 -translate-x-1/2 rounded-xl border border-amber-500/40 bg-[#0d1527] p-4 shadow-2xl">
                <div className="mb-2 flex items-center justify-between text-xs font-bold text-amber-400">
                  <span>⚡ AUCTION FORMAT MODE</span>
                  <span className="rounded-full border border-amber-500/30 bg-amber-500/15 px-2 py-0.5 text-[11px]">
                    {mode === "mega" ? "⭐ Mega (RTM Active)" : "⚡ Mini (0 RTM)"}
                  </span>
                </div>

                <div className="mb-3 grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    disabled={switching || !canManageMode}
                    onClick={() => handleModeSwitch("mega")}
                    className={`rounded-lg border px-2 py-2 text-xs font-bold transition ${
                      mode === "mega"
                        ? "border-amber-400 bg-amber-500/25 text-white"
                        : "border-white/10 bg-white/5 text-slate-300 hover:border-amber-400/50"
                    } ${!canManageMode ? "cursor-not-allowed opacity-60" : ""}`}
                    title={canManageMode ? "Switch to Mega Auction" : "Requires Admin / Auctioneer login"}
                  >
                    ⭐ Mega Auction
                  </button>
                  <button
                    type="button"
                    disabled={switching || !canManageMode}
                    onClick={() => handleModeSwitch("mini")}
                    className={`rounded-lg border px-2 py-2 text-xs font-bold transition ${
                      mode === "mini"
                        ? "border-amber-400 bg-amber-500/25 text-white"
                        : "border-white/10 bg-white/5 text-slate-300 hover:border-amber-400/50"
                    } ${!canManageMode ? "cursor-not-allowed opacity-60" : ""}`}
                    title={canManageMode ? "Switch to Mini Auction" : "Requires Admin / Auctioneer login"}
                  >
                    ⚡ Mini Auction
                  </button>
                </div>

                {!canManageMode && (
                  <p className="mb-2 text-[11px] text-slate-400">
                    Sign in as Auctioneer/Admin to toggle format.
                  </p>
                )}

                <Link
                  href="/auction"
                  onClick={() => setDropdownOpen(false)}
                  className="flex items-center justify-between rounded-lg bg-gradient-to-r from-amber-600 to-amber-700 px-3 py-2 text-xs font-extrabold text-white shadow hover:from-amber-500 hover:to-amber-600"
                >
                  <span>🔨 Open Live Auction Arena</span>
                  <span>→</span>
                </Link>
              </div>
            )}
          </div>

          <Link
            href="/players"
            className={`rounded-lg px-3 py-2 transition ${
              pathname.startsWith("/players") ? "bg-white/10 text-amber-400" : "text-slate-300 hover:bg-white/5 hover:text-white"
            }`}
          >
            👥 Player Pool
          </Link>

          <Link
            href="/teams"
            className={`rounded-lg px-3 py-2 transition ${
              pathname.startsWith("/teams") ? "bg-white/10 text-amber-400" : "text-slate-300 hover:bg-white/5 hover:text-white"
            }`}
          >
            🏆 Franchises & RTM
          </Link>

          {user ? (
            <div className="ml-2 flex items-center gap-2 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1.5 text-xs">
              <span className="font-bold text-emerald-400 uppercase">
                {user.team_code ? `${user.team_code} (${user.role})` : user.role}
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className="rounded bg-rose-500/20 px-2 py-0.5 text-rose-300 hover:bg-rose-500/30"
              >
                Logout
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="ml-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs font-bold text-amber-300 hover:bg-amber-500/20"
            >
              🔐 Sign In (RBAC)
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}
