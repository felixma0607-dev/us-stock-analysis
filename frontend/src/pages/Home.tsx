import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import DataFreshness from "../components/DataFreshness";
import SearchBar from "../components/SearchBar";
import { fetchMeta, fetchUniverse } from "../lib/api";
import type { Meta, UniverseItem } from "../types";

export default function Home() {
  const [universe, setUniverse] = useState<UniverseItem[]>([]);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([fetchUniverse(), fetchMeta().catch(() => null)])
      .then(([u, m]) => {
        setUniverse(u);
        setMeta(m);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <p className="text-center text-muted">載入中...</p>;
  }

  return (
    <div className="space-y-10">
      <section className="text-center space-y-6 py-8">
        <h1 className="text-3xl md:text-4xl font-bold">
          美股智能篩選器
        </h1>
        <p className="text-muted max-w-lg mx-auto">
          S&P 500 + NASDAQ 100 · VCP 形態 · 五維度分析
        </p>
        <SearchBar universe={universe} />
        <DataFreshness meta={meta} />
      </section>

      <section className="grid md:grid-cols-2 gap-4">
        <Link
          to="/screener/buy_now"
          className="p-6 bg-card border border-accent-green/30 rounded-2xl hover:bg-elevated transition group"
        >
          <h2 className="text-accent-green text-lg font-semibold mb-2">
            可買入
          </h2>
          <p className="text-3xl font-bold tabular-nums">
            {meta?.buy_now_count ?? 0}
          </p>
          <p className="text-sm text-muted mt-2">VCP 成立或買入信號觸發</p>
        </Link>
        <Link
          to="/screener/watch"
          className="p-6 bg-card border border-accent-amber/30 rounded-2xl hover:bg-elevated transition"
        >
          <h2 className="text-accent-amber text-lg font-semibold mb-2">
            即將買入
          </h2>
          <p className="text-3xl font-bold tabular-nums">
            {meta?.watch_count ?? 0}
          </p>
          <p className="text-sm text-muted mt-2">部分 VCP 或接近 Pivot</p>
        </Link>
      </section>
    </div>
  );
}