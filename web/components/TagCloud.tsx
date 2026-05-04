interface Props {
  items: string[];
  bg: string;
  fg: string;
  border: string;
}

export function TagCloud({ items, bg, fg, border }: Props) {
  if (!items || items.length === 0) {
    return <span className="text-slate-400 text-sm">None</span>;
  }
  const unique = [...new Set(items)].sort();
  return (
    <div className="flex flex-wrap gap-1.5">
      {unique.map((item) => (
        <span
          key={item}
          className="px-2.5 py-1 rounded-full text-xs font-medium border"
          style={{ background: bg, color: fg, borderColor: border }}
        >
          {item}
        </span>
      ))}
    </div>
  );
}
