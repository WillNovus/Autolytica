"use client";

import { useState } from "react";
import { useInvestigateStore } from "@/lib/store";
import { DataTable } from "@/components/DataTable";
import { queryInvestigation } from "@/lib/api";
import { EXAMPLE_QUESTIONS } from "@/lib/constants";
import { BulkInvestigateUpload } from "@/components/BulkInvestigateUpload";

export default function InvestigatePage() {
  const { question, setQuestion, result, setResult, error, setError } = useInvestigateStore();
  const [loading, setLoading] = useState(false);

  async function handleSubmit() {
    if (!question.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await queryInvestigation(question);
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-900 mb-1">
        SQL Investigation
      </h1>
      <p className="text-slate-500 text-sm mb-6">
        Ask any natural language question about the AML cases database. The
        DRGC pipeline decomposes your question, retrieves schema, generates SQL,
        executes it, and self-corrects on error.
      </p>

      {/* Question input */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 mb-4">
        <div className="flex gap-3">
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSubmit();
              }
            }}
            placeholder="e.g. Show all crypto transactions with sanctions hits in the last 90 days"
            rows={2}
            className="flex-1 rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-none"
          />
          <button
            onClick={handleSubmit}
            disabled={loading || !question.trim()}
            className="px-6 rounded-xl bg-indigo-600 text-white font-semibold text-sm hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors self-stretch"
          >
            {loading ? "…" : "Investigate"}
          </button>
        </div>

        <div className="mt-4">
          <p className="text-xs text-slate-400 mb-2 font-medium">
            Example questions:
          </p>
          <div className="flex flex-wrap gap-1.5">
            {EXAMPLE_QUESTIONS.map((q) => (
              <button
                key={q}
                onClick={() => setQuestion(q)}
                className="text-xs rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-slate-600 hover:bg-indigo-50 hover:border-indigo-200 hover:text-indigo-600 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      </div>

      {error && (
        <div className="mb-4 rounded-xl bg-red-50 border border-red-200 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {result && (
        <>
          {/* Meta bar */}
          <div className="bg-slate-800 text-slate-300 rounded-xl px-4 py-2.5 text-xs font-mono mb-4 flex flex-wrap gap-5">
            <span>⏱ {(result.execution_time_ms ?? 0).toFixed(1)} ms</span>
            <span>💾 Cache: {result.cache_hit ? "HIT" : "MISS"}</span>
            <span>🔄 Iterations: {result.iterations}</span>
            <span>
              📋 Tables: {result.relevant_tables?.join(", ") || "—"}
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-4">
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
              <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">
                Generated SQL
              </p>
              <pre className="bg-slate-900 text-emerald-400 rounded-xl p-4 text-xs overflow-x-auto font-mono leading-relaxed whitespace-pre-wrap">
                {result.sql_query || "—"}
              </pre>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
              <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">
                Logical Plan
              </p>
              <p className="text-sm text-slate-700 whitespace-pre-wrap leading-relaxed">
                {result.plan || "—"}
              </p>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
            <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">
              Results
            </p>
            <DataTable rows={result.results} />
          </div>
        </>
      )}

      {/* Bulk questions upload */}
      <div className="mt-8">
        <BulkInvestigateUpload />
      </div>
    </div>
  );
}
