"""Unified data fetching via yfinance."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import pandas as pd
import yfinance as yf

from src.config import BENCHMARK_TICKER, DEFAULT_PEERS, PEERS, PRICE_LOOKBACK_YEARS


@dataclass
class StockData:
    ticker: str
    info: dict[str, Any]
    prices: pd.DataFrame
    benchmark_prices: pd.DataFrame
    financials: pd.DataFrame
    quarterly_financials: pd.DataFrame
    balance_sheet: pd.DataFrame
    quarterly_balance_sheet: pd.DataFrame
    cashflow: pd.DataFrame
    quarterly_cashflow: pd.DataFrame
    peers: dict[str, dict[str, Any]] = field(default_factory=dict)
    peer_prices: dict[str, pd.DataFrame] = field(default_factory=dict)


class StockDataFetcher:
    """Fetch all data needed for stock analysis."""

    def __init__(self, ticker: str, peers: list[str] | None = None):
        self.ticker = ticker.upper()
        self.peers = peers or PEERS.get(self.ticker, DEFAULT_PEERS)

    def fetch_all(self) -> StockData:
        stock = yf.Ticker(self.ticker)
        end = datetime.now()
        start = end - timedelta(days=PRICE_LOOKBACK_YEARS * 365)

        prices = self._fetch_prices(self.ticker, start, end)
        benchmark_prices = self._fetch_prices(BENCHMARK_TICKER, start, end)

        peer_data: dict[str, dict[str, Any]] = {}
        peer_prices: dict[str, pd.DataFrame] = {}
        for peer in self.peers:
            try:
                peer_ticker = yf.Ticker(peer)
                peer_data[peer] = self._safe_info(peer_ticker)
                peer_prices[peer] = self._fetch_prices(peer, start, end)
            except Exception:
                continue

        return StockData(
            ticker=self.ticker,
            info=self._safe_info(stock),
            prices=prices,
            benchmark_prices=benchmark_prices,
            financials=self._safe_df(stock, "financials"),
            quarterly_financials=self._safe_df(stock, "quarterly_financials"),
            balance_sheet=self._safe_df(stock, "balance_sheet"),
            quarterly_balance_sheet=self._safe_df(stock, "quarterly_balance_sheet"),
            cashflow=self._safe_df(stock, "cashflow"),
            quarterly_cashflow=self._safe_df(stock, "quarterly_cashflow"),
            peers=peer_data,
            peer_prices=peer_prices,
        )

    def _fetch_prices(self, ticker: str, start: datetime, end: datetime) -> pd.DataFrame:
        df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
        if df.empty:
            raise ValueError(f"No price data for {ticker}")
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.rename(columns=str.title)
        if "Close" not in df.columns and "Adj Close" in df.columns:
            df["Close"] = df["Adj Close"]
        return df

    def _safe_info(self, stock: yf.Ticker) -> dict[str, Any]:
        try:
            info = stock.info or {}
            return {k: v for k, v in info.items() if v is not None}
        except Exception:
            return {}

    def _safe_df(self, stock: yf.Ticker, attr: str) -> pd.DataFrame:
        try:
            df = getattr(stock, attr, None)
            return df if isinstance(df, pd.DataFrame) and not df.empty else pd.DataFrame()
        except Exception:
            return pd.DataFrame()