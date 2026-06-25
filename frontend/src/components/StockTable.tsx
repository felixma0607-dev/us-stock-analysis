import { Link } from "react-router-dom";
import type { ScreenerItem } from "../types";

const CATEGORY_BADGE: Record<string, string> = {
  buy_now: "bg-accent-green/20 text-accent-green",
  watch: "bg-accent-amber/20 text-accent-amber",
  other: "bg-white/10 text-muted",
};

const CATEGORY_LABEL: Record<string, string> = {
  buy_now: "可買入",
  watch: "即將買入",
  other: "其他",
};

export default function StockTable({ items }: { items: ScreenerItem[] }) {
  if (items.length === 0) {
    return (
      <p className="text-center text-muted py-12">沒有符合條件的股票</p>
    );
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-white/10">
      <table className="w-full text-sm">
        <thead>
          <tr className="bg-elevated text-muted text-left">
            <th className="px-4 py-3">代碼</th>
            <th className="px-4 py-3">公司</th>
            <th className="px-4 py-3">現價</th>
            <th className="px-4 py-3">綜合</th>
            <th className="px-4 py-3">VCP</th>
            <th className="px-4 py-3">建議</th>
            <th className="px-4 py-3">分類</th>
            <th className="px-4 py-3">形態</th>
          </tr>
        </thead>
        <tbody>
          {items.map((s, i) => (
            <tr
              key={s.ticker}
              className={`border-t border-white/5 hover:bg-elevated/50 ${
                i % 2 === 0 ? "bg-card" : "bg-card/50"
              }`}
            >
              <td className="px-4 py-3">
                <Link
                  to={`/stock/${s.ticker}`}
                  className="text-accent-blue font-semibold hover:underline"
                >
                  {s.ticker}
                </Link>
              </td>
              <td className="px-4 py-3 max-w-[180px] truncate">{s.name}</td>
              <td className="px-4 py-3 tabular-nums">
                {s.price != null ? `$${s.price.toFixed(2)}` : "—"}
              </td>
              <td className="px-4 py-3 tabular-nums">{s.composite_score}</td>
              <td className="px-4 py-3 tabular-nums">{s.vcp_score}</td>
              <td className="px-4 py-3">{s.rating}</td>
              <td className="px-4 py-3">
                <span
                  className={`px-2 py-0.5 rounded text-xs ${CATEGORY_BADGE[s.category]}`}
                >
                  {CATEGORY_LABEL[s.category]}
                </span>
              </td>
              <td className="px-4 py-3 text-xs text-muted max-w-[200px] truncate">
                {[...s.buy_patterns, ...s.watch_patterns].join(", ") || "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}