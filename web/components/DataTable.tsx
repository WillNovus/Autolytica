export function DataTable({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows || rows.length === 0) {
    return (
      <p className="text-sm text-slate-400 text-center py-8">No results</p>
    );
  }

  const columns = Object.keys(rows[0]);

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm border-collapse">
        <thead>
          <tr className="border-b-2 border-slate-200">
            {columns.map((col) => (
              <th
                key={col}
                className="text-left py-2.5 px-3 text-xs font-bold text-slate-500 uppercase tracking-wider whitespace-nowrap"
              >
                {col.replace(/_/g, " ")}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr
              key={i}
              className="border-b border-slate-100 hover:bg-indigo-50/40 transition-colors"
            >
              {columns.map((col) => (
                <td
                  key={col}
                  className="py-2 px-3 text-slate-700 font-mono text-xs whitespace-nowrap"
                >
                  {String(row[col] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-slate-400 mt-3 text-right">
        {rows.length} row{rows.length !== 1 ? "s" : ""}
      </p>
    </div>
  );
}
