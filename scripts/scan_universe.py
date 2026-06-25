#!/usr/bin/env python3
"""Batch scan universe and produce screener.json + meta.json."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

os.environ.setdefault("MPLBACKEND", "Agg")
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.classifier import classify_stock, result_to_dict  # noqa: E402
from src.analysis import (  # noqa: E402
    FundamentalAnalyzer,
    PatternAnalyzer,
    RecommendationEngine,
    RiskAnalyzer,
    TechnicalAnalyzer,
    ValuationAnalyzer,
)
from src.data import StockDataFetcher  # noqa: E402

DATA_DIR = PROJECT_ROOT / "frontend" / "public" / "data"
UNIVERSE_FILE = DATA_DIR / "universe.json"
SCREENER_FILE = DATA_DIR / "screener.json"
META_FILE = DATA_DIR / "meta.json"


def analyze_ticker(ticker: str, indices: list[str], sector: str | None, name: str) -> dict | None:
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = StockDataFetcher(ticker).fetch_all()
            name = data.info.get("longName", name)

            fundamental = FundamentalAnalyzer(data, tmp_path).analyze()
            technical = TechnicalAnalyzer(data, tmp_path).analyze()
            patterns = PatternAnalyzer(data, tmp_path).analyze()
            risk = RiskAnalyzer(data, tmp_path).analyze()
            valuation = ValuationAnalyzer(data, tmp_path).analyze()
            recommendation = RecommendationEngine(data).generate(
                fundamental, technical, risk, valuation, patterns
            )

            pattern_dicts = [{"name": p.name, "signal": p.signal} for p in patterns.patterns]
            category = classify_stock(
                rating=recommendation.rating,
                composite_score=recommendation.composite_score,
                vcp_score=patterns.vcp_score,
                vcp_match=patterns.vcp_match,
                dist_pivot_pct=patterns.metrics.get("dist_pivot_pct"),
                rsi=technical.metrics.get("rsi"),
                patterns=pattern_dicts,
                trend_label=technical.metrics.get("trend_label"),
            )

            return result_to_dict(
                ticker, name, sector or data.info.get("sector"), indices,
                fundamental, technical, risk, valuation, patterns,
                recommendation, category,
            )
    except Exception as e:
        print(f"  FAIL {ticker}: {e}", file=sys.stderr)
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="Limit tickers (0=all)")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--indices", nargs="*", default=["sp500", "nasdaq100"])
    args = parser.parse_args()

    if not UNIVERSE_FILE.exists():
        print("Run build_universe.py first", file=sys.stderr)
        return 1

    universe = json.loads(UNIVERSE_FILE.read_text(encoding="utf-8"))
    if args.indices:
        universe = [
            u for u in universe
            if any(idx in u.get("indices", []) for idx in args.indices)
        ]
    if args.limit > 0:
        universe = universe[: args.limit]

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    total = len(universe)
    print(f"Scanning {total} tickers with {args.workers} workers...")

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                analyze_ticker,
                u["ticker"], u.get("indices", []), u.get("sector"), u.get("name", u["ticker"]),
            ): u["ticker"]
            for u in universe
        }
        done = 0
        for future in as_completed(futures):
            done += 1
            ticker = futures[future]
            row = future.result()
            if row:
                row["scanned_at"] = datetime.now(timezone.utc).isoformat()
                results.append(row)
            if done % 10 == 0 or done == total:
                print(f"  Progress: {done}/{total} ({len(results)} ok)")

    results.sort(key=lambda x: (-x["composite_score"], x["ticker"]))
    now = datetime.now(timezone.utc).isoformat()

    SCREENER_FILE.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    meta = {
        "last_updated": now,
        "total_scanned": len(results),
        "total_failed": total - len(results),
        "buy_now_count": sum(1 for r in results if r["category"] == "buy_now"),
        "watch_count": sum(1 for r in results if r["category"] == "watch"),
        "other_count": sum(1 for r in results if r["category"] == "other"),
        "indices": args.indices,
    }
    META_FILE.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nDone: {len(results)}/{total} scanned")
    print(f"  buy_now: {meta['buy_now_count']} | watch: {meta['watch_count']} | other: {meta['other_count']}")
    print(f"  -> {SCREENER_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())