"""Tests for VCP pattern detection."""

import numpy as np
import pandas as pd
import pytest

from src.analysis.patterns import PatternAnalyzer
from src.data.fetcher import StockData


def _make_uptrend_data(n: int = 300) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    rng = np.random.default_rng(42)
    trend = np.linspace(50, 120, n) + rng.normal(0, 0.5, n)
    return pd.DataFrame({
        "Open": trend,
        "High": trend + 1,
        "Low": trend - 1,
        "Close": trend,
        "Volume": rng.integers(500_000, 2_000_000, n),
    }, index=dates)


def _stock_data(prices: pd.DataFrame) -> StockData:
    return StockData(
        ticker="TEST",
        info={"longName": "Test"},
        prices=prices,
        benchmark_prices=prices,
        financials=pd.DataFrame(),
        quarterly_financials=pd.DataFrame(),
        balance_sheet=pd.DataFrame(),
        quarterly_balance_sheet=pd.DataFrame(),
        cashflow=pd.DataFrame(),
        quarterly_cashflow=pd.DataFrame(),
    )


def test_pattern_analyzer_runs(tmp_path):
    result = PatternAnalyzer(_stock_data(_make_uptrend_data()), tmp_path).analyze()
    assert 0 <= result.vcp_score <= 100
    assert result.vcp_verdict in ("符合 VCP", "部分成立", "不符合")
    assert len(result.patterns) >= 1
    assert result.chart_path is not None


def test_vcp_checks_structure(tmp_path):
    result = PatternAnalyzer(_stock_data(_make_uptrend_data()), tmp_path).analyze()
    assert "上升趨勢 (Stage 2)" in result.checks
    assert isinstance(result.metrics["depth_values"], list)