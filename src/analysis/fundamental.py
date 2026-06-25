"""Fundamental analysis module."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.config import FIGURES_DIR
from src.data.fetcher import StockData

plt.rcParams["font.sans-serif"] = ["Arial Unicode MS", "PingFang TC", "Heiti TC", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False


@dataclass
class FundamentalResult:
    score: float
    summary: str
    metrics: dict[str, Any]
    peer_comparison: pd.DataFrame
    chart_path: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class FundamentalAnalyzer:
    def __init__(self, data: StockData, figures_dir: Path = FIGURES_DIR):
        self.data = data
        self.figures_dir = figures_dir
        self.figures_dir.mkdir(parents=True, exist_ok=True)

    def analyze(self) -> FundamentalResult:
        metrics = self._compute_metrics()
        peer_df = self._peer_comparison()
        score = self._score(metrics, peer_df)
        summary = self._build_summary(metrics, score)
        chart_path = self._plot_margins(metrics)

        return FundamentalResult(
            score=score,
            summary=summary,
            metrics=metrics,
            peer_comparison=peer_df,
            chart_path=chart_path,
            details={"rule_of_40": metrics.get("rule_of_40")},
        )

    def _compute_metrics(self) -> dict[str, Any]:
        info = self.data.info
        qf = self.data.quarterly_financials
        qcf = self.data.quarterly_cashflow
        qbs = self.data.quarterly_balance_sheet

        revenue_growth = info.get("revenueGrowth")
        gross_margin = info.get("grossMargins")
        operating_margin = info.get("operatingMargins")
        profit_margin = info.get("profitMargins")

        revenue_series = self._extract_series(qf, "Total Revenue")
        gross_profit_series = self._extract_series(qf, "Gross Profit")
        op_income_series = self._extract_series(qf, "Operating Income")

        margin_trend = []
        for i, rev in enumerate(revenue_series[:8]):
            if rev and rev != 0:
                gp = gross_profit_series[i] if i < len(gross_profit_series) else None
                oi = op_income_series[i] if i < len(op_income_series) else None
                gm = (gp / rev * 100) if gp else None
                om = (oi / rev * 100) if oi else None
                margin_trend.append({"quarter": i, "gross_margin_pct": gm, "operating_margin_pct": om})

        yoy_revenue = self._yoy_growth(revenue_series)
        fcf = self._compute_fcf_series(qcf)
        latest_rev = revenue_series[0] if revenue_series else None
        latest_fcf = fcf[0] if fcf else None
        fcf_margin = (latest_fcf / latest_rev * 100) if latest_rev and latest_fcf else None

        revenue_growth_pct = (revenue_growth * 100) if revenue_growth else yoy_revenue
        rule_of_40 = None
        if revenue_growth_pct is not None and fcf_margin is not None:
            rule_of_40 = revenue_growth_pct + fcf_margin

        total_debt = info.get("totalDebt") or self._extract_value(qbs, "Total Debt")
        total_cash = info.get("totalCash") or self._extract_value(qbs, "Cash And Cash Equivalents")
        total_equity = self._extract_value(qbs, "Stockholders Equity") or info.get("bookValue")
        current_assets = self._extract_value(qbs, "Current Assets")
        current_liabilities = self._extract_value(qbs, "Current Liabilities")
        operating_cf = self._extract_value(qcf, "Operating Cash Flow")

        current_ratio = (current_assets / current_liabilities) if current_assets and current_liabilities else info.get("currentRatio")
        debt_to_equity = (total_debt / total_equity) if total_debt and total_equity else info.get("debtToEquity")

        return {
            "company_name": info.get("longName", self.data.ticker),
            "sector": info.get("sector", "N/A"),
            "industry": info.get("industry", "N/A"),
            "revenue_growth_pct": revenue_growth_pct,
            "yoy_revenue_pct": yoy_revenue,
            "gross_margin_pct": (gross_margin * 100) if gross_margin else None,
            "operating_margin_pct": (operating_margin * 100) if operating_margin else None,
            "net_margin_pct": (profit_margin * 100) if profit_margin else None,
            "fcf_margin_pct": fcf_margin,
            "rule_of_40": rule_of_40,
            "current_ratio": current_ratio,
            "debt_to_equity": debt_to_equity,
            "total_cash": total_cash,
            "operating_cashflow": operating_cf,
            "margin_trend": margin_trend,
            "latest_revenue": latest_rev,
            "latest_fcf": latest_fcf,
        }

    def _peer_comparison(self) -> pd.DataFrame:
        rows = []
        target = {
            "ticker": self.data.ticker,
            "gross_margin_pct": (self.data.info.get("grossMargins") or 0) * 100,
            "revenue_growth_pct": (self.data.info.get("revenueGrowth") or 0) * 100,
            "ps_ratio": self.data.info.get("priceToSalesTrailing12Months"),
        }
        rows.append(target)

        for peer, pinfo in self.data.peers.items():
            rows.append({
                "ticker": peer,
                "gross_margin_pct": (pinfo.get("grossMargins") or 0) * 100,
                "revenue_growth_pct": (pinfo.get("revenueGrowth") or 0) * 100,
                "ps_ratio": pinfo.get("priceToSalesTrailing12Months"),
            })

        return pd.DataFrame(rows)

    def _score(self, metrics: dict[str, Any], peer_df: pd.DataFrame) -> float:
        scores = []

        rg = metrics.get("revenue_growth_pct")
        if rg is not None:
            scores.append(min(100, max(0, rg * 3)))

        r40 = metrics.get("rule_of_40")
        if r40 is not None:
            scores.append(min(100, max(0, r40 * 2)))

        gm = metrics.get("gross_margin_pct")
        if gm is not None:
            scores.append(min(100, max(0, gm)))

        cr = metrics.get("current_ratio")
        if cr is not None:
            scores.append(min(100, max(0, cr * 40)))

        if not peer_df.empty and len(peer_df) > 1:
            target_rg = peer_df.iloc[0]["revenue_growth_pct"]
            median_rg = peer_df["revenue_growth_pct"].median()
            if median_rg > 0:
                rel = min(100, (target_rg / median_rg) * 50)
                scores.append(rel)

        return round(float(np.mean(scores)) if scores else 50.0, 1)

    def _build_summary(self, metrics: dict[str, Any], score: float) -> str:
        name = metrics.get("company_name", self.data.ticker)
        rg = metrics.get("revenue_growth_pct")
        r40 = metrics.get("rule_of_40")
        parts = [f"{name} 基本面評分 {score}/100。"]
        if rg is not None:
            parts.append(f"營收成長率 {rg:.1f}%。")
        if r40 is not None:
            parts.append(f"Rule of 40 為 {r40:.1f}（{'達標' if r40 >= 40 else '未達標'}）。")
        gm = metrics.get("gross_margin_pct")
        if gm is not None:
            parts.append(f"毛利率 {gm:.1f}%。")
        return "".join(parts)

    def _plot_margins(self, metrics: dict[str, Any]) -> str | None:
        trend = metrics.get("margin_trend", [])
        if not trend:
            return None

        df = pd.DataFrame(trend).iloc[::-1]
        fig, ax = plt.subplots(figsize=(10, 5))
        if df["gross_margin_pct"].notna().any():
            ax.plot(df.index, df["gross_margin_pct"], marker="o", label="毛利率 (%)")
        if df["operating_margin_pct"].notna().any():
            ax.plot(df.index, df["operating_margin_pct"], marker="s", label="營業利益率 (%)")
        ax.set_title(f"{self.data.ticker} 利潤率趨勢")
        ax.set_xlabel("季度（由舊到新）")
        ax.set_ylabel("%")
        ax.legend()
        ax.grid(True, alpha=0.3)
        plt.tight_layout()

        path = self.figures_dir / f"{self.data.ticker}_fundamental_margins.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        return str(path)

    def _extract_series(self, df: pd.DataFrame, row_name: str) -> list[float | None]:
        if df.empty:
            return []
        for name in [row_name, row_name.replace(" ", "")]:
            if name in df.index:
                return [float(v) if pd.notna(v) else None for v in df.loc[name].values]
        return []

    def _extract_value(self, df: pd.DataFrame, row_name: str) -> float | None:
        series = self._extract_series(df, row_name)
        return series[0] if series else None

    def _yoy_growth(self, series: list[float | None]) -> float | None:
        if len(series) < 5 or series[0] is None or series[4] is None or series[4] == 0:
            return None
        return (series[0] / series[4] - 1) * 100

    def _compute_fcf_series(self, qcf: pd.DataFrame) -> list[float | None]:
        ocf = self._extract_series(qcf, "Operating Cash Flow")
        capex = self._extract_series(qcf, "Capital Expenditure")
        if not ocf:
            return []
        result = []
        for i, op in enumerate(ocf):
            cap = capex[i] if i < len(capex) else None
            if op is not None and cap is not None:
                result.append(op + cap)
            else:
                result.append(None)
        return result