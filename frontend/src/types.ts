export type Category = "buy_now" | "watch" | "other";

export interface UniverseItem {
  ticker: string;
  name: string;
  sector: string | null;
  indices: string[];
}

export interface PatternItem {
  name: string;
  signal: string;
  detail: string;
}

export interface ScreenerItem {
  ticker: string;
  name: string;
  sector: string | null;
  indices: string[];
  price: number | null;
  composite_score: number;
  rating: string;
  category: Category;
  fundamental_score?: number;
  technical_score?: number;
  technical_signal?: string;
  risk_score?: number;
  risk_level?: string;
  valuation_score?: number;
  valuation_verdict?: string;
  vcp_score: number;
  vcp_verdict: string;
  vcp_match?: boolean;
  pivot?: number | null;
  dist_pivot_pct?: number | null;
  rsi?: number | null;
  trend_label?: string;
  buy_patterns: string[];
  watch_patterns: string[];
  patterns?: PatternItem[];
  summary?: string;
  scanned_at?: string;
  source?: "live" | "cache";
}

export interface Meta {
  last_updated: string;
  total_scanned: number;
  total_failed: number;
  buy_now_count: number;
  watch_count: number;
  other_count: number;
  indices: string[];
}