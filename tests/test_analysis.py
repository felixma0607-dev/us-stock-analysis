"""Basic unit tests for analysis modules."""

import numpy as np
import pandas as pd
import pytest

from src.analysis.fundamental import FundamentalAnalyzer
from src.analysis.risk import RiskAnalyzer
from src.analysis.technical import TechnicalAnalyzer
from src.analysis.valuation import ValuationAnalyzer
from src.data.fetcher import StockData


def _make_prices(n: int = 300, start: float = 100.0) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    prices = start + np.cumsum(np.random.default_rng(42).normal(0, 1, n))
    return pd.DataFrame({
        "Open": prices,
        "High": prices + 2,
        "Low": prices - 2,
        "Close": prices,
        "Volume": np.random.default_rng(42).integers(1_000_000, 5_000_000, n),
    }, index=dates)


def _make_stock_data() -> StockData:
    prices = _make_prices()
    return StockData(
        ticker="TEST",
        info={
            "longName": "Test Corp",
            "sector": "Technology",
            "industry": "Software",
            "grossMargins": 0.65,
            "operatingMargins": -0.05,
            "profitMargins": -0.10,
            "revenueGrowth": 0.25,
            "currentRatio": 2.5,
            "totalCash": 2_000_000_000,
            "totalDebt": 500_000_000,
            "currentPrice": 150.0,
            "trailingPE": -50,
            "forwardPE": 80,
            "priceToSalesTrailing12Months": 15.0,
            "priceToBook": 8.0,
            "enterpriseValue": 50_000_000_000,
            "totalRevenue": 3_000_000_000,
            "marketCap": 45_000_000_000,
            "sharesOutstanding": 300_000_000,
            "earningsGrowth": 0.15,
        },
        prices=prices,
        benchmark_prices=prices * 0.8,
        financials=pd.DataFrame(),
        quarterly_financials=pd.DataFrame(
            {"Q1": [3e9], "Q2": [2.8e9]},
            index=["Total Revenue"],
        ),
        balance_sheet=pd.DataFrame(),
        quarterly_balance_sheet=pd.DataFrame(),
        cashflow=pd.DataFrame(),
        quarterly_cashflow=pd.DataFrame(
            {"Q1": [200e6, -50e6]},
            index=["Operating Cash Flow", "Capital Expenditure"],
        ),
        peers={
            "PEER1": {
                "grossMargins": 0.55,
                "revenueGrowth": 0.18,
                "priceToSalesTrailing12Months": 12.0,
                "forwardPE": 60,
            }
        },
        peer_prices={"PEER1": prices * 0.9},
    )


@pytest.fixture
def stock_data():
    return _make_stock_data()


def test_fundamental_analyzer(stock_data, tmp_path):
    result = FundamentalAnalyzer(stock_data, tmp_path).analyze()
    assert 0 <= result.score <= 100
    assert "基本面" in result.summary or "評分" in result.summary
    assert result.metrics["company_name"] == "Test Corp"


def test_technical_analyzer(stock_data, tmp_path):
    result = TechnicalAnalyzer(stock_data, tmp_path).analyze()
    assert 0 <= result.score <= 100
    assert result.signal in ("偏多", "中性", "偏空")
    assert result.metrics["latest_price"] > 0
    assert result.chart_path is not None


def test_risk_analyzer(stock_data, tmp_path):
    result = RiskAnalyzer(stock_data, tmp_path).analyze()
    assert 0 <= result.score <= 100
    assert result.risk_level in ("低", "中", "高")
    assert result.metrics["max_drawdown_pct"] <= 0


def test_valuation_analyzer(stock_data, tmp_path):
    result = ValuationAnalyzer(stock_data, tmp_path).analyze()
    assert 0 <= result.score <= 100
    assert result.verdict in ("低估", "合理", "高估")
    assert "optimistic" in result.dcf_scenarios
    assert result.dcf_scenarios["base"] >= 0


def test_fundamental_yoy_growth(tmp_path):
    analyzer = FundamentalAnalyzer(_make_stock_data(), tmp_path)
    growth = analyzer._yoy_growth([110, 105, 100, 95, 100])
    assert growth == pytest.approx(10.0)