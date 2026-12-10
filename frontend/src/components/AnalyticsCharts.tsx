"use client";

import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AnalyticsOverview } from "@/types/auction";

export default function AnalyticsCharts({ analytics }: { analytics: AnalyticsOverview }) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      {/* Franchise Remaining Purse vs Retention Spend */}
      <div className="rounded-xl border border-white/10 bg-[#0d1527] p-5">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="text-base font-bold text-white">💰 Franchise Purse Distribution (₹ Crores)</h3>
            <p className="text-xs text-slate-400">Live Franchise Salary Cap & Auction Spend Tracker</p>
          </div>
          <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-semibold text-emerald-400">
            Live Tracker
          </span>
        </div>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={analytics.franchise_purse_chart}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" />
              <XAxis dataKey="team" stroke="#94a3b8" fontSize={12} />
              <YAxis stroke="#94a3b8" fontSize={12} unit=" Cr" />
              <Tooltip
                contentStyle={{ backgroundColor: "#0d1527", borderColor: "rgba(245,158,11,0.4)", borderRadius: "8px", color: "#fff" }}
              />
              <Legend />
              <Bar dataKey="remaining_cr" name="Purse Left (Cr)" stackId="a" fill="#10b981" radius={[0, 0, 0, 0]} />
              <Bar dataKey="retention_cr" name="Retentions (Cr)" stackId="a" fill="#f59e0b" />
              <Bar dataKey="auction_spent_cr" name="Auction Buys (Cr)" stackId="a" fill="#ef4444" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Role Distribution: Capped vs Uncapped */}
      <div className="rounded-xl border border-white/10 bg-[#0d1527] p-5">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="text-base font-bold text-white">📊 Registered Pool Breakdown (Capped vs Uncapped)</h3>
            <p className="text-xs text-slate-400">
              Avg Strike Rate: {analytics.numpy_benchmarks.mean_strike_rate} • Top 10% Strike Rate: {analytics.numpy_benchmarks.p90_strike_rate} • League Base Value: ₹{analytics.numpy_benchmarks.total_league_base_value_cr} Cr
            </p>
          </div>
        </div>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={analytics.role_distribution_chart}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" />
              <XAxis dataKey="role" stroke="#94a3b8" fontSize={12} />
              <YAxis stroke="#94a3b8" fontSize={12} />
              <Tooltip
                contentStyle={{ backgroundColor: "#0d1527", borderColor: "rgba(245,158,11,0.4)", borderRadius: "8px", color: "#fff" }}
              />
              <Legend />
              <Bar dataKey="capped" name="Capped Stars" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              <Bar dataKey="uncapped" name="Uncapped Talents" fill="#f59e0b" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
