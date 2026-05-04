export function DecisionPath({ steps }: { steps: string[] }) {
  if (!steps || steps.length === 0) {
    return <span className="text-slate-400 text-sm">No path recorded</span>;
  }
  return (
    <div className="flex flex-wrap items-center gap-1">
      {steps.map((step, i) => (
        <span key={i} className="flex items-center gap-1">
          <span className="bg-slate-100 text-slate-600 border border-slate-200 px-2.5 py-1 rounded-full text-xs font-medium whitespace-nowrap">
            {step}
          </span>
          {i < steps.length - 1 && (
            <span className="text-slate-300 text-xs">›</span>
          )}
        </span>
      ))}
    </div>
  );
}
