import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import DataFreshness from "../components/DataFreshness";
import StockTable from "../components/StockTable";
import { fetchMeta, fetchScreener } from "../lib/api";
import type { Category, Meta, ScreenerItem } from "../types";

const TABS: { key: string; label: string; category?: Category }[] = [
  { key: "buy_now", label: "可買入", category: "buy_now" },
  { key: "watch", label: "即將買入", category: "watch" },
  { key: "all", label: "全部" },
];

export default function Screener() {
  const { category: routeCat } = useParams();
  const activeTab = routeCat || "buy_now";
  const [items, setItems] = useState<ScreenerItem[]>([]);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [sector, setSector] = useState("");
  const [minVcp, setMinVcp] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([fetchScreener(), fetchMeta().catch(() => null)])
      .then(([s, m]) => {
        setItems(s);
        setMeta(m);
      })
      .finally(() => setLoading(false));
  }, []);

  const sectors = useMemo(() => {
    const set = new Set(items.map((i) => i.sector).filter(Boolean) as string[]);
    return Array.from(set).sort();
  }, [items]);

  const filtered = useMemo(() => {
    let list = items;
    const tab = TABS.find((t) => t.key === activeTab);
    if (tab?.category) {
      list = list.filter((i) => i.category === tab.category);
    }
    if (sector) list = list.filter((i) => i.sector === sector);
    if (minVcp > 0) list = list.filter((i) => i.vcp_score >= minVcp);
    return list.sort((a, b) => b.composite_score - a.composite_score);
  }, [items, activeTab, sector, minVcp]);

  if (loading) return <p className="text-center text-muted">載入篩選資料...</p>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">股票篩選器</h1>
        <DataFreshness meta={meta} />
      </div>

      <div className="flex gap-2 flex-wrap">
        {TABS.map((t) => (
          <a
            key={t.key}
            href={`/screener/${t.key}`}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
              activeTab === t.key
                ? "bg-accent-blue text-white"
                : "bg-elevated text-muted hover:text-white"
            }`}
          >
            {t.label}
          </a>
        ))}
      </div>

      <div className="flex flex-wrap gap-4">
        <select
          value={sector}
          onChange={(e) => setSector(e.target.value)}
          className="bg-elevated border border-white/10 rounded-lg px-3 py-2 text-sm"
        >
          <option value="">全部產業</option>
          {sectors.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <label className="flex items-center gap-2 text-sm text-muted">
          最低 VCP
          <input
            type="number"
            min={0}
            max={100}
            value={minVcp}
            onChange={(e) => setMinVcp(Number(e.target.value))}
            className="w-16 bg-elevated border border-white/10 rounded px-2 py-1"
          />
        </label>
        <span className="text-sm text-muted self-center">
          顯示 {filtered.length} 檔
        </span>
      </div>

      <StockTable items={filtered} />
    </div>
  );
}