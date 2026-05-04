"use client";

import { useState } from "react";
import { useScreenStore } from "@/lib/store";
import { TransactionForm, FormValues } from "@/components/TransactionForm";
import { RiskGauge } from "@/components/RiskGauge";
import { DecisionPath } from "@/components/DecisionPath";
import { TagCloud } from "@/components/TagCloud";
import { StatusBadge } from "@/components/StatusBadge";
import { EvidenceBlock } from "@/components/EvidenceBlock";
import { screenTransaction } from "@/lib/api";
import { BulkScreenUpload } from "@/components/BulkScreenUpload";
import { DEMO_HIGH_RISK, DEMO_STANDARD } from "@/lib/constants";

const DEFAULT_FORM: FormValues = {
  amount: 50000,
  asset_type: "FIAT",
  origin_country: "US",
  destination_country: "GB",
  parties: "",
  documents: "",
  mixer_used: false,
  wallet_age_days: 365,
  customer_name: "john_smith_ltd",
  account_age_days: 365,
};

export default function ScreenPage() {
  const { form, setForm, result, setResult, error, setError } = useScreenStore();
  const [loading, setLoading] = useState(false);

  async function handleSubmit() {
    setLoading(true);
    setError(null);
    try {
      const res = await screenTransaction({
        ...form,
        parties: form.parties.split(",").map((s) => s.trim()).filter(Boolean),
        documents: form.documents.split(",").map((s) => s.trim()).filter(Boolean),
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
      <h1 className="text-2xl font-bold text-slate-900 mb-1">
        Screen Transaction
      </h1>
      <p className="text-slate-500 text-sm mb-6">
        Submit a transaction to run it through the full AML screening pipeline.
      </p>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
        {/* Input */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
          <TransactionForm values={form} onChange={setForm} />

          <div className="flex gap-2 mt-6">
            <button
              onClick={() => setForm({ ...DEFAULT_FORM, ...DEMO_HIGH_RISK })}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 transition-colors"
            >
              Load High-Risk Demo
            </button>
            <button
              onClick={() => setForm({ ...DEFAULT_FORM, ...DEMO_STANDARD })}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 transition-colors"
            >
              Load Standard Demo
            </button>
          </div>

          <button
            onClick={handleSubmit}
            disabled={loading}
            className="mt-3 w-full rounded-xl bg-indigo-600 text-white py-3 font-semibold text-sm hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? "Screening…" : "Run AML Screen"}
          </button>

          {error && (
            <div className="mt-3 rounded-xl bg-red-50 border border-red-200 p-3 text-sm text-red-700">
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
                  Triggered Alerts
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
                  Corroborating Evidence{" "}
                  <span className="text-indigo-400 normal-case font-normal">
                    SAR enrichment, risk ≥ 65
                  </span>
                </p>
                <EvidenceBlock evidence={result.corroborating_evidence} />
              </div>
            </>
          )}
        </div>
      </div>

      {/* Bulk import */}
      <div className="mt-8">
        <BulkScreenUpload mode="screen" />
      </div>
    </div>
  );
}
