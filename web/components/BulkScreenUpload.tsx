"use client";

import { useRef, useState } from "react";
import { parseCSV, exportCSV } from "@/lib/csvUtils";
import { pooledMap } from "@/lib/concurrency";
import { DataTable } from "@/components/DataTable";

interface BulkResult {
  row: number;
  customer_name: string;
  amount: string | number;
  asset_type: string;
  origin_country: string;
  destination_country: string;
  risk_score: number | null;
  reporting_status: string | null;
  case_id: string | null;
  alerts: string;
  error: string;
}

type Stage = "idle" | "ready" | "running" | "done";

/** mode="screen" calls /api/screen; mode="full" calls /api/full (with optional question column). */
interface Props {
  mode?: "screen" | "full";
}

const REQUIRED = ["amount", "origin_country", "destination_country", "customer_name", "account_age_days"];

export function BulkScreenUpload({ mode = "screen" }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [stage, setStage] = useState<Stage>("idle");
  const [rows, setRows] = useState<Record<string, string>[]>([]);
  const [results, setResults] = useState<BulkResult[]>([]);
  const [progress, setProgress] = useState({ done: 0, total: 0 });
  const [concurrency, setConcurrency] = useState(3);
  const [parseError, setParseError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  function loadFile(file: File) {
    setParseError(null);
    const reader = new FileReader();
    reader.onload = (e) => {
      const text = e.target?.result as string;
      const parsed = parseCSV(text);
      if (!parsed.length) {
        setParseError("CSV is empty or has no data rows.");
        return;
      }
      const headers = Object.keys(parsed[0]);
      const missing = REQUIRED.filter((c) => !headers.includes(c));
      if (missing.length) {
        setParseError(`Missing required columns: ${missing.join(", ")}`);
        return;
      }
      setRows(parsed);
      setResults([]);
      setStage("ready");
    };
    reader.readAsText(file);
  }

  function onFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) loadFile(file);
  }

  function onDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) loadFile(file);
  }

  async function runBulk() {
    setStage("running");
    setResults([]);
    setProgress({ done: 0, total: rows.length });

    const endpoint = mode === "full" ? "/api/full" : "/api/screen";

    await pooledMap(
      rows,
      async (row, i) => {
        const payload: Record<string, unknown> = {
          amount: parseFloat(row.amount) || 0,
          asset_type: (row.asset_type || "FIAT").toUpperCase(),
          origin_country: row.origin_country || "US",
          destination_country: row.destination_country || "US",
          parties: row.parties ? row.parties.split(",").map((s) => s.trim()).filter(Boolean) : [],
          documents: row.documents ? row.documents.split(",").map((s) => s.trim()).filter(Boolean) : [],
          mixer_used: row.mixer_used?.toLowerCase() === "true",
          wallet_age_days: parseInt(row.wallet_age_days || "365") || 365,
          customer_name: row.customer_name || "unknown",
          account_age_days: parseInt(row.account_age_days || "365") || 365,
        };
        if (mode === "full") payload.question = row.question || null;

        const base: BulkResult = {
          row: i + 1,
          customer_name: row.customer_name,
          amount: row.amount,
          asset_type: row.asset_type,
          origin_country: row.origin_country,
          destination_country: row.destination_country,
          risk_score: null,
          reporting_status: null,
          case_id: null,
          alerts: "",
          error: "",
        };

        try {
          const res = await fetch(endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const data = await res.json();
          return {
            ...base,
            risk_score: data.risk_score ?? null,
            reporting_status: data.reporting_status ?? null,
            case_id: data.case_id ?? null,
            alerts: (data.alerts ?? []).join(" | "),
          } satisfies BulkResult;
        } catch (err) {
          return { ...base, error: String(err) } satisfies BulkResult;
        }
      },
      concurrency,
      (result, _i, done, total) => {
        setProgress({ done, total });
        setResults((prev) => [...prev, result]);
      }
    );

    setStage("done");
  }

  const sarCount = results.filter((r) => r.reporting_status === "SAR_FILED").length;
  const errorCount = results.filter((r) => r.error).length;
  const scores = results.map((r) => r.risk_score).filter((s): s is number => s !== null);
  const avgScore = scores.length ? (scores.reduce((a, b) => a + b, 0) / scores.length).toFixed(1) : "—";

  return (
    <div className="border border-dashed border-slate-300 rounded-2xl p-5 bg-slate-50/60">
      <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-4">
        Bulk Import from CSV
      </p>

      {/* Drop zone */}
      {stage === "idle" && (
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current?.click()}
          className={`cursor-pointer flex flex-col items-center justify-center gap-2 border-2 border-dashed rounded-xl py-10 transition-colors
            ${dragging ? "border-indigo-400 bg-indigo-50" : "border-slate-300 hover:border-indigo-300 hover:bg-white"}`}
        >
          <span className="text-3xl">📂</span>
          <p className="text-sm font-medium text-slate-600">
            Drop a <code className="bg-slate-200 px-1 rounded text-xs">transactions.csv</code> here or click to browse
          </p>
          <p className="text-xs text-slate-400">
            Required columns: {REQUIRED.join(", ")}
          </p>
          <input ref={inputRef} type="file" accept=".csv" className="hidden" onChange={onFileChange} />
        </div>
      )}

      {parseError && (
        <div className="mt-3 rounded-xl bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {parseError}
        </div>
      )}

      {/* Ready state */}
      {stage === "ready" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between bg-white border border-slate-200 rounded-xl px-4 py-3">
            <span className="text-sm text-slate-700">
              <span className="font-bold text-indigo-600">{rows.length}</span> rows ready to screen
            </span>
            <button
              onClick={() => { setStage("idle"); setRows([]); setParseError(null); }}
              className="text-xs text-slate-400 hover:text-slate-600"
            >
              ✕ Remove
            </button>
          </div>

          <div className="flex items-center gap-3">
            <label className="text-xs font-semibold text-slate-600 whitespace-nowrap">
              Concurrency
            </label>
            <input
              type="range" min={1} max={10} value={concurrency}
              onChange={(e) => setConcurrency(Number(e.target.value))}
              className="flex-1 accent-indigo-600"
            />
            <span className="text-xs font-bold text-indigo-600 w-4">{concurrency}</span>
          </div>

          <button
            onClick={runBulk}
            className="w-full rounded-xl bg-indigo-600 text-white py-2.5 font-semibold text-sm hover:bg-indigo-700 transition-colors"
          >
            Screen {rows.length} Transactions
          </button>
        </div>
      )}

      {/* Running state */}
      {(stage === "running" || stage === "done") && (
        <div className="space-y-4">
          {/* Progress */}
          <div>
            <div className="flex justify-between text-xs text-slate-500 mb-1">
              <span>{stage === "done" ? "Complete" : "Screening…"}</span>
              <span>{progress.done} / {progress.total}</span>
            </div>
            <div className="h-2 bg-slate-200 rounded-full overflow-hidden">
              <div
                className="h-full bg-indigo-500 rounded-full transition-all duration-300"
                style={{ width: `${progress.total ? (progress.done / progress.total) * 100 : 0}%` }}
              />
            </div>
          </div>

          {/* Live summary pills */}
          {results.length > 0 && (
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="bg-slate-100 border border-slate-200 rounded-lg px-3 py-1.5">
                <span className="font-bold">{results.length}</span> processed
              </span>
              <span className="bg-red-50 border border-red-200 text-red-700 rounded-lg px-3 py-1.5">
                <span className="font-bold">{sarCount}</span> SAR Filed
              </span>
              <span className="bg-indigo-50 border border-indigo-200 text-indigo-700 rounded-lg px-3 py-1.5">
                Avg score <span className="font-bold">{avgScore}</span>
              </span>
              {errorCount > 0 && (
                <span className="bg-amber-50 border border-amber-200 text-amber-700 rounded-lg px-3 py-1.5">
                  <span className="font-bold">{errorCount}</span> errors
                </span>
              )}
            </div>
          )}

          {/* Results table */}
          {results.length > 0 && (
            <DataTable
              rows={results
                .slice()
                .sort((a, b) => a.row - b.row)
                .map(({ row, customer_name, amount, asset_type, origin_country, destination_country, risk_score, reporting_status, alerts, error }) => ({
                  "#": row, customer_name, amount, asset_type,
                  origin: origin_country, destination: destination_country,
                  risk_score: risk_score ?? "—", reporting_status: reporting_status ?? "—",
                  alerts, error: error || "—",
                }))}
            />
          )}

          {stage === "done" && (
            <div className="flex gap-2">
              <button
                onClick={() => exportCSV(results as unknown as Record<string, unknown>[], "bulk_screen_results.csv")}
                className="flex-1 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-700 py-2 text-sm font-semibold hover:bg-indigo-100 transition-colors"
              >
                ⬇ Export Results CSV
              </button>
              <button
                onClick={() => { setStage("idle"); setRows([]); setResults([]); }}
                className="rounded-xl border border-slate-200 px-4 py-2 text-sm text-slate-600 hover:bg-slate-100 transition-colors"
              >
                Reset
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
