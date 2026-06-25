import type { Meta, ScreenerItem, UniverseItem } from "../types";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function fetchUniverse(): Promise<UniverseItem[]> {
  const res = await fetch("/data/universe.json");
  if (!res.ok) throw new Error("Failed to load universe");
  return res.json();
}

export async function fetchScreener(): Promise<ScreenerItem[]> {
  const res = await fetch("/data/screener.json");
  if (!res.ok) throw new Error("Failed to load screener");
  return res.json();
}

export async function fetchMeta(): Promise<Meta> {
  const res = await fetch("/data/meta.json");
  if (!res.ok) throw new Error("Failed to load meta");
  return res.json();
}

export async function fetchLiveStock(ticker: string, light = true): Promise<ScreenerItem> {
  const res = await fetch(`${API_URL}/api/stocks/${ticker}?light=${light}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `API error ${res.status}`);
  }
  return res.json();
}

export function formatTimeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const hours = Math.floor(diff / 3600000);
  if (hours < 1) return "不到 1 小時前";
  if (hours < 24) return `${hours} 小時前`;
  return `${Math.floor(hours / 24)} 天前`;
}