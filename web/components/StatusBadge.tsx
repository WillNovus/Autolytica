interface Props {
  status: string | null;
  caseId: string | null;
  dbId: number | null;
}

export function StatusBadge({ status, caseId, dbId }: Props) {
  const isSar = status === "SAR_FILED";
  const isPending = status === "PENDING_REVIEW";

  const color = isSar
    ? { text: "#dc2626", bg: "#fef2f2", border: "#fecaca" }
    : isPending
    ? { text: "#d97706", bg: "#fffbeb", border: "#fde68a" }
    : { text: "#64748b", bg: "#f8fafc", border: "#e2e8f0" };

  const icon = isSar ? "🚨" : isPending ? "⏳" : "ℹ️";

  return (
    <div className="flex items-center flex-wrap gap-2">
      <span
        className="px-3 py-1.5 rounded-lg font-bold text-sm border"
        style={{ color: color.text, background: color.bg, borderColor: color.border }}
      >
        {icon} {status || "N/A"}
      </span>
      {caseId && (
        <span className="text-slate-500 text-xs font-mono">Case: {caseId}</span>
      )}
      {dbId != null && (
        <span className="bg-slate-100 text-slate-500 border border-slate-200 text-xs px-2 py-0.5 rounded font-mono">
          DB #{dbId}
        </span>
      )}
    </div>
  );
}
