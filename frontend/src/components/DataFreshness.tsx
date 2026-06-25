import type { Meta } from "../types";
import { formatTimeAgo } from "../lib/api";

export default function DataFreshness({ meta }: { meta: Meta | null }) {
  if (!meta) return null;
  return (
    <div className="flex flex-wrap gap-4 text-sm text-muted justify-center">
      <span>資料更新：{formatTimeAgo(meta.last_updated)}</span>
      <span className="text-accent-green">可買入 {meta.buy_now_count}</span>
      <span className="text-accent-amber">即將買入 {meta.watch_count}</span>
      <span>已掃描 {meta.total_scanned} 檔</span>
    </div>
  );
}