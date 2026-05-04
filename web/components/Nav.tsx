"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/", label: "🔍 Screen" },
  { href: "/investigate", label: "💬 Investigate" },
  { href: "/full", label: "⚡ Full Analysis" },
  { href: "/history", label: "📋 History" },
];

export function Nav() {
  const path = usePathname();
  return (
    <nav className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center justify-between h-14">
        <div className="flex items-center gap-3">
          <span className="font-black text-indigo-600 text-lg tracking-tight">
            ⚡ Autolytica
          </span>
          <span className="hidden sm:block text-slate-400 text-xs border-l border-slate-200 pl-3">
            AML-SQL Intelligence Layer
          </span>
        </div>
        <div className="flex gap-1">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors whitespace-nowrap ${
                path === link.href
                  ? "bg-indigo-50 text-indigo-700 font-semibold"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              {link.label}
            </Link>
          ))}
        </div>
      </div>
    </nav>
  );
}
