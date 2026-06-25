import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchLiveStock, fetchScreener, formatTimeAgo } from "../lib/api";
import type { ScreenerItem } from "../types";

const CATEGORY_STYLE: Record<string, string> = {
  buy_now: "bg-accent-green/20 text-accent-green border-accent-green/40",
  watch: "bg-accent-amber/20 text-accent-amber border-accent-amber/40",
  other: "bg-white/10 text-muted border-white/20",
};

const CATEGORY_LABEL: Record<string, string> = {
  buy_now: "可買入",
  watch: "即將買入",
  other: "其他",
};

function ScoreCard({ label, score, sub }: { label: string; score: number; sub?: string }) {
  return (
    <div className="bg-card border border-white/10 rounded-xl p-4 text-center">
      <p className="text-xs text-muted mb-1">{label}</p>
      <p className="text-2xl font-bold tabular-nums">{score}</p>
      {sub && <p className="text-xs text-muted mt-1">{sub}</p>}
    </div>
  );
}

export default function StockDetail() {
  const { ticker } = useParams<{ ticker: string }>();
  const [stock, setStock] = useState<ScreenerItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [source, setSource] = useState<"live" | "cache">("live");

  const load = useCallback(async (live = true) => {
    if (!ticker) return;
    setLoading(true);
    setError("");
    try {
      if (live) {
        const data = await fetchLiveStock(ticker);
        setStock(data);
        setSource("live");
      }
    } catch {
      try {
        const cached = await fetchScreener();
        const found = cached.find(
          (s) => s.ticker.toUpperCase() === ticker.toUpperCase()
        );
        if (found) {
          setStock({ ...found, source: "cache" });
          setSource("cache");
        } else {
          setError("無法取得分析資料，請確認 API 是否啟動");
        }
      } catch {
        setError("無法取得分析資料");
      }
    } finally {
      setLoading(false);
    }
  }, [ticker]);

  useEffect(() => {
    load(true);
  }, [load]);

  if (loading) {
    return (
      <div className="text-center py-20 space-y-4">
        <div className="inline-block w-8 h-8 border-2 border-accent-blue border-t-transparent rounded-full animate-spin" />
        <p className="text-muted">即時分析 {ticker} 中（約 5–10 秒）...</p>
      </div>
    );
  }

  if (error || !stock) {
    return (
      <div className="text-center py-20 space-y-4">
        <p className="text-accent-red">{error || "找不到資料"}</p>
        <Link to="/" className="text-accent-blue hover:underline">返回首頁</Link>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to="/screener/all" className="text-sm text-muted hover:text-white">
            ← 返回篩選器
          </Link>
          <h1 className="text-3xl font-bold mt-2">
            {stock.ticker}
            <span className="text-lg font-normal text-muted ml-3">{stock.name}</span>
          </h1>
          {stock.price != null && (
            <p className="text-2xl tabular-nums mt-1">${stock.price.toFixed(2)}</p>
          )}
        </div>
        <div className="flex flex-col items-end gap-2">
          <span
            className={`px-3 py-1 rounded-full text-sm border ${CATEGORY_STYLE[stock.category]}`}
          >
            {CATEGORY_LABEL[stock.category]}
          </span>
          <span className="text-xs text-muted">
            {source === "live" ? "即時分析" : "快取資料"}
            {stock.scanned_at && ` · ${formatTimeAgo(stock.scanned_at)}`}
          </span>
          <button
            onClick={() => load(true)}
            className="px-4 py-2 bg-accent-blue rounded-lg text-sm font-medium hover:opacity-90"
          >
            重新分析
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <ScoreCard label="綜合" score={stock.composite_score} sub={stock.rating} />
        <ScoreCard label="基本面" score={stock.fundamental_score ?? 0} />
        <ScoreCard label="技術面" score={stock.technical_score ?? 0} sub={stock.technical_signal} />
        <ScoreCard label="風險" score={stock.risk_score ?? 0} sub={stock.risk_level} />
        <ScoreCard label="估值" score={stock.valuation_score ?? 0} sub={stock.valuation_verdict} />
        <ScoreCard label="VCP" score={stock.vcp_score} sub={stock.vcp_verdict} />
      </div>

      {(stock.pivot != null || stock.dist_pivot_pct != null) && (
        <div className="bg-card border border-white/10 rounded-xl p-4 flex gap-6 text-sm">
          {stock.pivot != null && (
            <span>Pivot: <strong>${stock.pivot.toFixed(2)}</strong></span>
          )}
          {stock.dist_pivot_pct != null && (
            <span>距 Pivot: <strong>{stock.dist_pivot_pct.toFixed(1)}%</strong></span>
          )}
          {stock.rsi != null && (
            <span>RSI: <strong>{stock.rsi.toFixed(1)}</strong></span>
          )}
          {stock.trend_label && (
            <span>趨勢: <strong>{stock.trend_label}</strong></span>
          )}
        </div>
      )}

      {stock.summary && (
        <p className="text-muted text-sm leading-relaxed">{stock.summary}</p>
      )}

      <section>
        <h2 className="text-lg font-semibold mb-3">形態檢測</h2>
        <div className="space-y-2">
          {(stock.patterns || []).map((p) => (
            <div
              key={p.name}
              className="flex items-center gap-3 bg-card border border-white/10 rounded-lg px-4 py-3 text-sm"
            >
              <span
                className={`px-2 py-0.5 rounded text-xs shrink-0 ${
                  p.signal === "買入"
                    ? "bg-accent-green/20 text-accent-green"
                    : p.signal === "觀察" || p.signal === "偏多"
                    ? "bg-accent-amber/20 text-accent-amber"
                    : p.signal === "回避"
                    ? "bg-accent-red/20 text-accent-red"
                    : "bg-white/10 text-muted"
                }`}
              >
                {p.signal}
              </span>
              <span className="font-medium">{p.name}</span>
              <span className="text-muted truncate">{p.detail}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}