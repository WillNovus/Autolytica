"use client";

import { useState } from "react";
import { useFullStore } from "@/lib/store";
import { TransactionForm, FormValues } from "@/components/TransactionForm";
import { RiskGauge } from "@/components/RiskGauge";
import { DecisionPath } from "@/components/DecisionPath";
import { TagCloud } from "@/components/TagCloud";
import { StatusBadge } from "@/components/StatusBadge";
import { EvidenceBlock } from "@/components/EvidenceBlock";
import { DataTable } from "@/components/DataTable";
import { fullAnalysis } from "@/lib/api";
import { BulkScreenUpload } from "@/components/BulkScreenUpload";
import { DEMO_HIGH_RISK } from "@/lib/constants";

const DEFAULT_FORM: FormValues = {
  amount: 50000,
  asset_type: "FIAT",
  origin_country: "US",
  destination_country: "GB",
  parties: "",
  documents: "",
  mixer_used: false,
  wallet_age_days: 365,
  customer_name: "client_entity",
  account_age_days: 365,
};

export default function FullPage() {
  const { form, setForm, question, setQuestion, result, setResult, error, setError } = useFullStore();
  const [loading, setLoading] = useState(false);

  async function handleSubmit() {
    setLoading(true);
    setError(null);
    try {
      const res = await fullAnalysis({
        ...form,
        parties: form.parties.split(",").map((s) => s.trim()).filter(Boolean),
        documents: form.documents.split(",").map((s) => s.trim()).filter(Boolean),
        question: question.trim() || null,
      });
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-900 mb-1">Full Analysis</h1>
      <p className="text-slate-500 text-sm mb-6">
        Screen a transaction <strong>and</strong> run a SQL investigation in one
        graph execution. The AML result is persisted first, then immediately
        available to your SQL query.
      </p>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
        {/* Input */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-5">
          <TransactionForm values={form} onChange={setForm} />

          <div>
            <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">
              Follow-up SQL Question{" "}
              <span className="text-slate-400 normal-case font-normal">
                (optional)
              </span>
            </label>
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g. Show all prior cases for this customer"
              rows={2}
              className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-none"
            />
          </div>

          <button
            onClick={() => setForm({ ...DEFAULT_FORM, ...DEMO_HIGH_RISK })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 transition-colors"
          >
            Load High-Risk Demo
          </button>

          <button
            onClick={handleSubmit}
            disabled={loading}
            className="w-full rounded-xl bg-indigo-600 text-white py-3 font-semibold text-sm hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? "Running…" : "Run Full Analysis"}
          </button>

          {error && (
            <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-sm text-red-700">
              {error}
            </div>
          )}
        </div>

        {/* Results */}
        <div className="space-y-4">
          <RiskGauge score={result?.risk_score ?? 0} />

          {result && (
            <>
              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4">
                <StatusBadge
                  status={result.reporting_status}
                  caseId={result.case_id}
                  dbId={result.db_record_id}
                />
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4">
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">
                  Decision Path
                </p>
                <DecisionPath steps={result.decision_path} />
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4">
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">
                  Alerts
                </p>
                <TagCloud
                  items={result.alerts}
                  bg="#fef2f2"
                  fg="#dc2626"
                  border="#fecaca"
                />
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4">
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">
                  Risk Factors
                </p>
                <TagCloud
                  items={result.risk_factors}
                  bg="#eef2ff"
                  fg="#4f46e5"
                  border="#c7d2fe"
                />
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4">
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">
                  Corroborating Evidence
                </p>
                <EvidenceBlock evidence={result.corroborating_evidence} />
              </div>

              {result.sql_query && (
                <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">
                    Generated SQL
                  </p>
                  <pre className="bg-slate-900 text-emerald-400 rounded-xl p-4 text-xs overflow-x-auto font-mono leading-relaxed whitespace-pre-wrap mb-4">
                    {result.sql_query}
                  </pre>
                  {result.plan && (
                    <p className="text-sm text-slate-600 whitespace-pre-wrap leading-relaxed mb-4">
                      {result.plan}
                    </p>
                  )}
                  <DataTable rows={result.results ?? []} />
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {/* Bulk import — add a "question" column to run SQL alongside each transaction */}
      <div className="mt-8">
        <BulkScreenUpload mode="full" />
      </div>
    </div>
  );
}
