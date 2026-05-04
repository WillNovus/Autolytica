import type { EvidenceBlock as EvidenceBlockType } from "@/lib/types";

export function EvidenceBlock({ evidence }: { evidence: EvidenceBlockType[] }) {
  if (!evidence || evidence.length === 0) {
    return (
      <p className="text-slate-400 text-sm">
        No corroborating evidence — risk score below threshold or first occurrence.
      </p>
    );
  }
  return (
    <div className="space-y-4">
      {evidence.map((block, i) => (
        <div key={i}>
          <p className="text-xs font-bold text-indigo-600 uppercase tracking-wider mb-2">
            📊 {block.label}
          </p>
          <div className="space-y-1">
            {(block.rows ?? []).slice(0, 5).map((row, j) => (
              <div
                key={j}
                className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 font-mono text-xs text-slate-600 overflow-x-auto"
              >
                {JSON.stringify(row)}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
