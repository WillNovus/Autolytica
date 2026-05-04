function getRisk(score: number) {
  if (score >= 65)
    return { color: "#ef4444", bg: "#fef2f2", border: "#fecaca", label: "HIGH RISK" };
  if (score >= 35)
    return { color: "#f59e0b", bg: "#fffbeb", border: "#fde68a", label: "MEDIUM RISK" };
  return { color: "#22c55e", bg: "#f0fdf4", border: "#bbf7d0", label: "LOW RISK" };
}

export function RiskGauge({ score }: { score: number }) {
  const { color, bg, border, label } = getRisk(score);
  return (
    <div
      className="rounded-2xl border-2 p-6 text-center"
      style={{ background: bg, borderColor: border }}
    >
      <div
        className="text-7xl font-black leading-none tabular-nums"
        style={{ color }}
      >
        {score}
      </div>
      <div
        className="mt-2 text-xs font-bold tracking-[0.25em]"
        style={{ color }}
      >
        {label}
      </div>
      <div className="mt-4 h-2 rounded-full bg-slate-200 overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-700"
          style={{ width: `${score}%`, background: color }}
        />
      </div>
      <div className="mt-1.5 text-xs text-slate-400 tabular-nums">
        {score} / 100
      </div>
    </div>
  );
}
