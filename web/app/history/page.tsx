"use client";

import { useEffect, useState } from "react";
import { DataTable } from "@/components/DataTable";
import { getCaseHistory } from "@/lib/api";
import type { HistoryCase, HistoryStats } from "@/lib/types";
import { exportCSV } from "@/lib/csvUtils";

export default function HistoryPage() {
  const [cases, setCases] = useState<HistoryCase[]>([]);
  const [stats, setStats] = useState<HistoryStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await getCaseHistory();
      setCases(data.cases ?? []);
      setStats(data.stats ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-900 mb-1">Case History</h1>
      <p className="text-slate-500 text-sm mb-6">
        All screened transactions persisted in the local SQLite database. Every
        row here is queryable via the SQL Investigation tab.
      </p>

      {/* Stats + refresh */}
      <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
        {stats && (
          <div className="flex flex-wrap gap-4">
            <StatPill label="Total Cases" value={stats.total} color="slate" />
            <StatPill label="SARs Filed" value={stats.sar_count} color="red" />
            <StatPill
              label="High Risk ≥65"
              value={stats.high_risk}
              color="amber"
            />
            <StatPill
              label="Avg Risk Score"
              value={stats.avg_risk}
              color="indigo"
            />
          </div>
        )}
        <div className="flex gap-2">
          <button
            onClick={load}
            disabled={loading}
            className="rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          >
            {loading ? "Loading…" : "🔄 Refresh"}
          </button>
          <button
            onClick={() => exportCSV(cases as unknown as Record<string, unknown>[], "aml_case_history.csv")}
            disabled={!cases.length}
            className="rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-700 px-4 py-2 text-sm font-semibold hover:bg-indigo-100 disabled:opacity-40 transition-colors"
          >
            ⬇ Export CSV
          </button>
        </div>
      </div>

      {error && (
        <div className="mb-4 rounded-xl bg-red-50 border border-red-200 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
        {loading ? (
          <p className="text-sm text-slate-400 text-center py-12">Loading…</p>
        ) : (
          <DataTable rows={cases as unknown as Record<string, unknown>[]} />
        )}
      </div>
    </div>
  );
}

function StatPill({
  label,
  value,
  color,
}: {
  label: string;
  value: number;
  color: "slate" | "red" | "amber" | "indigo";
}) {
  const colors = {
    slate: "bg-slate-100 text-slate-700 border-slate-200",
    red: "bg-red-50 text-red-700 border-red-200",
    amber: "bg-amber-50 text-amber-700 border-amber-200",
    indigo: "bg-indigo-50 text-indigo-700 border-indigo-200",
  };
  return (
    <div
      className={`flex items-center gap-2 border rounded-xl px-4 py-2.5 ${colors[color]}`}
    >
      <span className="text-lg font-black tabular-nums">{value}</span>
      <span className="text-xs font-semibold leading-tight">{label}</span>
    </div>
  );
}
