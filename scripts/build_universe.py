#!/usr/bin/env python3
"""Build merged S&P 500 + NASDAQ 100 universe JSON."""

from __future__ import annotations

import json
import sys
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).parent.parent
OUTPUT_DIR = PROJECT_ROOT / "frontend" / "public" / "data"
OUTPUT_FILE = OUTPUT_DIR / "universe.json"

SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
NDX_URL = "https://en.wikipedia.org/wiki/Nasdaq-100"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; USStockScreener/1.0; +https://github.com/)",
}


def _fetch_table(url: str, ticker_col: str = "Symbol") -> pd.DataFrame:
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    tables = pd.read_html(StringIO(resp.text))
    for table in tables:
        flat_cols = [str(c).strip() for c in table.columns]
        if any(ticker_col in c or "Ticker" in c for c in flat_cols):
            table.columns = flat_cols
            return table
    table = tables[0]
    table.columns = [str(c).strip() for c in table.columns]
    return table


def build_universe() -> list[dict]:
    sp = _fetch_table(SP500_URL)
    ndx = _fetch_table(NDX_URL, "Ticker")

    sp_col = "Symbol" if "Symbol" in sp.columns else "Ticker"
    ndx_col = "Ticker" if "Ticker" in ndx.columns else "Symbol"
    name_col_sp = "Security" if "Security" in sp.columns else "Company"
    name_col_ndx = "Company" if "Company" in ndx.columns else "Security"
    sector_col = "GICS Sector" if "GICS Sector" in sp.columns else None

    universe: dict[str, dict] = {}

    for _, row in sp.iterrows():
        ticker = str(row[sp_col]).strip().replace(".", "-")
        universe[ticker] = {
            "ticker": ticker,
            "name": str(row.get(name_col_sp, ticker)),
            "sector": str(row[sector_col]) if sector_col and pd.notna(row.get(sector_col)) else None,
            "indices": ["sp500"],
        }

    for _, row in ndx.iterrows():
        ticker = str(row[ndx_col]).strip().replace(".", "-")
        if ticker in universe:
            if "nasdaq100" not in universe[ticker]["indices"]:
                universe[ticker]["indices"].append("nasdaq100")
        else:
            universe[ticker] = {
                "ticker": ticker,
                "name": str(row.get(name_col_ndx, ticker)),
                "sector": None,
                "indices": ["nasdaq100"],
            }

    return sorted(universe.values(), key=lambda x: x["ticker"])


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        universe = build_universe()
    except Exception as e:
        print(f"Failed to fetch universe: {e}", file=sys.stderr)
        return 1

    OUTPUT_FILE.write_text(json.dumps(universe, ensure_ascii=False, indent=2), encoding="utf-8")
    sp_count = sum(1 for u in universe if "sp500" in u["indices"])
    ndx_count = sum(1 for u in universe if "nasdaq100" in u["indices"])
    overlap = sum(1 for u in universe if len(u["indices"]) > 1)
    print(f"Universe: {len(universe)} tickers (S&P500: {sp_count}, NASDAQ100: {ndx_count}, overlap: {overlap})")
    print(f"Written to {OUTPUT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())