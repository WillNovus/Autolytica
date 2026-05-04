"use client";

import { useRef, useState } from "react";
import { parseCSV, exportCSV } from "@/lib/csvUtils";
import { pooledMap } from "@/lib/concurrency";

interface BulkQueryResult {
  row: number;
  question: string;
  sql_query: string;
  plan: string;
  row_count: number;
  cache_hit: boolean;
  execution_time_ms: number;
  error: string;
}

type Stage = "idle" | "ready" | "running" | "done";

export function BulkInvestigateUpload() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [stage, setStage] = useState<Stage>("idle");
  const [questions, setQuestions] = useState<string[]>([]);
  const [results, setResults] = useState<BulkQueryResult[]>([]);
  const [progress, setProgress] = useState({ done: 0, total: 0 });
  const [parseError, setParseError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [dragging, setDragging] = useState(false);

  function loadFile(file: File) {
    setParseError(null);
    const reader = new FileReader();
    reader.onload = (e) => {
      const text = e.target?.result as string;
      const rows = parseCSV(text);
      if (!rows.length) { setParseError("CSV is empty."); return; }
      const headers = Object.keys(rows[0]);
      if (!headers.includes("question")) {
        setParseError('CSV must have a "question" column.');
        return;
      }
      const qs = rows.map((r) => r.question?.trim()).filter(Boolean);
      if (!qs.length) { setParseError("No questions found in the question column."); return; }
      setQuestions(qs);
      setResults([]);
      setStage("ready");
    };
    reader.readAsText(file);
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
    setProgress({ done: 0, total: questions.length });

    await pooledMap(
      questions,
      async (question, i) => {
        const base: BulkQueryResult = {
          row: i + 1,
          question,
          sql_query: "",
          plan: "",
          row_count: 0,
          cache_hit: false,
          execution_time_ms: 0,
          error: "",
        };
        try {
          const res = await fetch("/api/query", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question }),
          });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const data = await res.json();
          if (data.error) throw new Error(data.error);
          return {
            ...base,
            sql_query: data.sql_query ?? "",
            plan: data.plan ?? "",
            row_count: Array.isArray(data.results) ? data.results.length : 0,
            cache_hit: data.cache_hit ?? false,
            execution_time_ms: data.execution_time_ms ?? 0,
          } satisfies BulkQueryResult;
        } catch (err) {
          return { ...base, error: String(err) } satisfies BulkQueryResult;
        }
      },
      2, // lower concurrency — each SQL call hits the LLM
      (result, _i, done, total) => {
        setProgress({ done, total });
        setResults((prev) => [...prev, result]);
      }
    );

    setStage("done");
  }

  const cacheHits = results.filter((r) => r.cache_hit).length;
  const errors = results.filter((r) => r.error).length;

  return (
    <div className="border border-dashed border-slate-300 rounded-2xl p-5 bg-slate-50/60">
      <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-4">
        Bulk Questions from CSV
      </p>

      {stage === "idle" && (
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current?.click()}
          className={`cursor-pointer flex flex-col items-center justify-center gap-2 border-2 border-dashed rounded-xl py-10 transition-colors
            ${dragging ? "border-indigo-400 bg-indigo-50" : "border-slate-300 hover:border-indigo-300 hover:bg-white"}`}
        >
          <span className="text-3xl">📋</span>
          <p className="text-sm font-medium text-slate-600">
            Drop a <code className="bg-slate-200 px-1 rounded text-xs">questions.csv</code> here or click to browse
          </p>
          <p className="text-xs text-slate-400">Required column: question</p>
          <input ref={inputRef} type="file" accept=".csv" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) loadFile(f); }} />
        </div>
      )}

      {parseError && (
        <div className="mt-3 rounded-xl bg-red-50 border border-red-200 p-3 text-sm text-red-700">
          {parseError}
        </div>
      )}

      {stage === "ready" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between bg-white border border-slate-200 rounded-xl px-4 py-3">
            <span className="text-sm text-slate-700">
              <span className="font-bold text-indigo-600">{questions.length}</span> questions ready
            </span>
            <button onClick={() => { setStage("idle"); setQuestions([]); }} className="text-xs text-slate-400 hover:text-slate-600">✕ Remove</button>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3 max-h-36 overflow-y-auto space-y-1">
            {questions.map((q, i) => (
              <p key={i} className="text-xs text-slate-600 truncate">
                <span className="text-slate-400 font-mono mr-2">{i + 1}.</span>{q}
              </p>
            ))}
          </div>
          <button
            onClick={runBulk}
            className="w-full rounded-xl bg-indigo-600 text-white py-2.5 font-semibold text-sm hover:bg-indigo-700 transition-colors"
          >
            Investigate {questions.length} Questions
          </button>
        </div>
      )}

      {(stage === "running" || stage === "done") && (
        <div className="space-y-4">
          <div>
            <div className="flex justify-between text-xs text-slate-500 mb-1">
              <span>{stage === "done" ? "Complete" : "Investigating…"}</span>
              <span>{progress.done} / {progress.total}</span>
            </div>
            <div className="h-2 bg-slate-200 rounded-full overflow-hidden">
              <div
                className="h-full bg-indigo-500 rounded-full transition-all duration-300"
                style={{ width: `${progress.total ? (progress.done / progress.total) * 100 : 0}%` }}
              />
            </div>
          </div>

          {results.length > 0 && (
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="bg-slate-100 border border-slate-200 rounded-lg px-3 py-1.5">
                <span className="font-bold">{results.length}</span> completed
              </span>
              <span className="bg-green-50 border border-green-200 text-green-700 rounded-lg px-3 py-1.5">
                <span className="font-bold">{cacheHits}</span> cache hits
              </span>
              {errors > 0 && (
                <span className="bg-red-50 border border-red-200 text-red-700 rounded-lg px-3 py-1.5">
                  <span className="font-bold">{errors}</span> errors
                </span>
              )}
            </div>
          )}

          {/* Expandable result cards */}
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {results
              .slice()
              .sort((a, b) => a.row - b.row)
              .map((r) => (
                <div key={r.row} className="bg-white border border-slate-200 rounded-xl overflow-hidden">
                  <button
                    className="w-full flex items-center justify-between px-4 py-2.5 text-left hover:bg-slate-50 transition-colors"
                    onClick={() => setExpanded(expanded === r.row ? null : r.row)}
                  >
                    <span className="text-xs font-mono text-slate-400 mr-3">#{r.row}</span>
                    <span className="flex-1 text-sm text-slate-700 truncate">{r.question}</span>
                    <span className="flex items-center gap-2 ml-3 shrink-0">
                      {r.error ? (
                        <span className="text-xs bg-red-50 text-red-600 border border-red-200 px-2 py-0.5 rounded">Error</span>
                      ) : (
                        <>
                          <span className="text-xs text-slate-400">{r.row_count} rows</span>
                          {r.cache_hit && <span className="text-xs bg-green-50 text-green-600 border border-green-200 px-2 py-0.5 rounded">Cache</span>}
                        </>
                      )}
                      <span className="text-slate-400 text-xs">{expanded === r.row ? "▲" : "▼"}</span>
                    </span>
                  </button>
                  {expanded === r.row && (
                    <div className="border-t border-slate-100 px-4 py-3 space-y-2">
                      {r.error ? (
                        <p className="text-sm text-red-600">{r.error}</p>
                      ) : (
                        <>
                          <pre className="bg-slate-900 text-emerald-400 rounded-lg p-3 text-xs overflow-x-auto font-mono whitespace-pre-wrap">
                            {r.sql_query}
                          </pre>
                          <p className="text-xs text-slate-500 whitespace-pre-wrap leading-relaxed">{r.plan}</p>
                          <p className="text-xs text-slate-400">
                            ⏱ {r.execution_time_ms.toFixed(1)}ms · {r.row_count} result row{r.row_count !== 1 ? "s" : ""}
                          </p>
                        </>
                      )}
                    </div>
                  )}
                </div>
              ))}
          </div>

          {stage === "done" && (
            <div className="flex gap-2">
              <button
                onClick={() => exportCSV(
                  results.map(({ row, question, sql_query, row_count, cache_hit, execution_time_ms, error }) => ({
                    row, question, sql_query, row_count, cache_hit, execution_time_ms, error,
                  })),
                  "bulk_investigation_results.csv"
                )}
                className="flex-1 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-700 py-2 text-sm font-semibold hover:bg-indigo-100 transition-colors"
              >
                ⬇ Export Results CSV
              </button>
              <button
                onClick={() => { setStage("idle"); setQuestions([]); setResults([]); }}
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
