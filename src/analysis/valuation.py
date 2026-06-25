"""Valuation analysis module."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import DCF_PROJECTION_YEARS, DCF_TERMINAL_GROWTH, DCF_WACC, FIGURES_DIR
from src.data.fetcher import StockData

plt.rcParams["font.sans-serif"] = ["Arial Unicode MS", "PingFang TC", "Heiti TC", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False


@dataclass
class ValuationResult:
    score: float
    verdict: str
    summary: str
    metrics: dict[str, Any]
    dcf_scenarios: dict[str, float]
    chart_path: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class ValuationAnalyzer:
    def __init__(self, data: StockData, figures_dir: Path = FIGURES_DIR):
        self.data = data
        self.figures_dir = figures_dir
        self.figures_dir.mkdir(parents=True, exist_ok=True)

    def analyze(self) -> ValuationResult:
        relative = self._relative_valuation()
        dcf = self._dcf_valuation()
        metrics = {**relative, "dcf": dcf}
        verdict = self._verdict(relative, dcf)
        score = self._score(relative, verdict)
        summary = self._build_summary(relative, dcf, verdict, score)
        chart_path = self._plot_valuation(relative)

        return ValuationResult(
            score=score,
            verdict=verdict,
            summary=summary,
            metrics=metrics,
            dcf_scenarios=dcf,
            chart_path=chart_path,
            details={"verdict": verdict, "dcf_assumptions": dcf.get("assumptions", {})},
        )

    def _relative_valuation(self) -> dict[str, Any]:
        info = self.data.info
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        pe_trailing = info.get("trailingPE")
        pe_forward = info.get("forwardPE")
        ps = info.get("priceToSalesTrailing12Months")
        pb = info.get("priceToBook")
        ev = info.get("enterpriseValue")
        revenue = info.get("totalRevenue")
        ev_revenue = (ev / revenue) if ev and revenue else None

        peer_ps = []
        peer_pe = []
        for pinfo in self.data.peers.values():
            if pinfo.get("priceToSalesTrailing12Months"):
                peer_ps.append(pinfo["priceToSalesTrailing12Months"])
            if pinfo.get("forwardPE"):
                peer_pe.append(pinfo["forwardPE"])

        median_ps = float(np.median(peer_ps)) if peer_ps else None
        median_pe = float(np.median(peer_pe)) if peer_pe else None

        ps_premium = ((ps / median_ps - 1) * 100) if ps and median_ps else None
        pe_premium = ((pe_forward / median_pe - 1) * 100) if pe_forward and median_pe else None

        hist_ps_pct = self._historical_ps_percentile(ps)

        peg = None
        eps_growth = info.get("earningsGrowth")
        if pe_forward and eps_growth and eps_growth > 0:
            peg = pe_forward / (eps_growth * 100)

        return {
            "current_price": price,
            "pe_trailing": pe_trailing,
            "pe_forward": pe_forward,
            "ps_ratio": ps,
            "pb_ratio": pb,
            "ev_revenue": ev_revenue,
            "peer_median_ps": median_ps,
            "peer_median_pe": median_pe,
            "ps_premium_pct": ps_premium,
            "pe_premium_pct": pe_premium,
            "historical_ps_percentile": hist_ps_pct,
            "peg_ratio": peg,
            "total_revenue": revenue,
            "market_cap": info.get("marketCap"),
            "enterprise_value": ev,
        }

    def _historical_ps_percentile(self, current_ps: float | None) -> float | None:
        if not current_ps:
            return None
        revenue = self.data.info.get("totalRevenue")
        if not revenue:
            return None
        close = self.data.prices["Close"]
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        shares = self.data.info.get("sharesOutstanding")
        if not shares:
            return None
        historical_ps = (close.astype(float) * shares) / revenue
        if len(historical_ps) < 20:
            return None
        return float((historical_ps < current_ps).mean() * 100)

    def _dcf_valuation(self) -> dict[str, Any]:
        info = self.data.info
        revenue = info.get("totalRevenue") or 0
        shares = info.get("sharesOutstanding") or 1
        total_debt = info.get("totalDebt") or 0
        total_cash = info.get("totalCash") or 0
        hist_growth = info.get("revenueGrowth") or 0.20

        scenarios = {
            "optimistic": {"growth": min(hist_growth * 1.2, 0.35), "fcf_margin_end": 0.25, "wacc": DCF_WACC - 0.01},
            "base": {"growth": hist_growth, "fcf_margin_end": 0.18, "wacc": DCF_WACC},
            "conservative": {"growth": max(hist_growth * 0.6, 0.08), "fcf_margin_end": 0.12, "wacc": DCF_WACC + 0.01},
        }

        prices = {}
        for name, params in scenarios.items():
            prices[name] = self._run_dcf(
                revenue, shares, total_debt, total_cash,
                cagr=params["growth"],
                fcf_margin_end=params["fcf_margin_end"],
                wacc=params["wacc"],
            )

        current = info.get("currentPrice") or info.get("regularMarketPrice") or 0
        return {
            "optimistic": prices["optimistic"],
            "base": prices["base"],
            "conservative": prices["conservative"],
            "current_price": current,
            "upside_base_pct": ((prices["base"] / current - 1) * 100) if current else None,
            "assumptions": {
                "projection_years": DCF_PROJECTION_YEARS,
                "terminal_growth": DCF_TERMINAL_GROWTH,
                "scenarios": scenarios,
            },
        }

    def _run_dcf(
        self,
        revenue: float,
        shares: float,
        debt: float,
        cash: float,
        cagr: float,
        fcf_margin_end: float,
        wacc: float,
    ) -> float:
        if revenue <= 0 or shares <= 0:
            return 0.0

        fcf_margins = np.linspace(max(0.05, fcf_margin_end * 0.5), fcf_margin_end, DCF_PROJECTION_YEARS)
        rev = revenue
        pv_fcf = 0.0
        for year in range(1, DCF_PROJECTION_YEARS + 1):
            rev *= (1 + cagr)
            fcf = rev * fcf_margins[year - 1]
            pv_fcf += fcf / ((1 + wacc) ** year)

        terminal_fcf = rev * (1 + DCF_TERMINAL_GROWTH) * fcf_margin_end
        terminal_value = terminal_fcf / (wacc - DCF_TERMINAL_GROWTH)
        pv_terminal = terminal_value / ((1 + wacc) ** DCF_PROJECTION_YEARS)

        equity_value = pv_fcf + pv_terminal + cash - debt
        return max(0.0, equity_value / shares)

    def _verdict(self, relative: dict[str, Any], dcf: dict[str, Any]) -> str:
        signals = []
        ps_prem = relative.get("ps_premium_pct")
        if ps_prem is not None:
            if ps_prem > 30:
                signals.append("高估")
            elif ps_prem < -15:
                signals.append("低估")
            else:
                signals.append("合理")

        upside = dcf.get("upside_base_pct")
        if upside is not None:
            if upside > 20:
                signals.append("低估")
            elif upside < -20:
                signals.append("高估")

        hist_pct = relative.get("historical_ps_percentile")
        if hist_pct is not None and hist_pct > 80:
            signals.append("高估")
        elif hist_pct is not None and hist_pct < 20:
            signals.append("低估")

        if signals.count("高估") >= 2:
            return "高估"
        if signals.count("低估") >= 2:
            return "低估"
        return "合理"

    def _score(self, relative: dict[str, Any], verdict: str) -> float:
        base = {"低估": 75, "合理": 50, "高估": 25}[verdict]
        upside = relative.get("ps_premium_pct")
        if upside is not None:
            base -= upside * 0.3
        peg = relative.get("peg_ratio")
        if peg is not None:
            if peg < 1:
                base += 10
            elif peg > 2:
                base -= 10
        return round(float(np.clip(base, 0, 100)), 1)

    def _build_summary(self, relative: dict, dcf: dict, verdict: str, score: float) -> str:
        ps = relative.get("ps_ratio")
        base_dcf = dcf.get("base")
        current = relative.get("current_price")
        parts = [f"估值評分 {score}/100，結論「{verdict}」。"]
        if ps is not None:
            parts.append(f"P/S = {ps:.1f}x。")
        if base_dcf and current:
            parts.append(f"DCF 基準情境內在價值 ${base_dcf:.2f}（現價 ${current:.2f}）。")
        prem = relative.get("ps_premium_pct")
        if prem is not None:
            parts.append(f"相對同業 P/S {'溢價' if prem > 0 else '折價'} {abs(prem):.1f}%。")
        return "".join(parts)

    def _plot_valuation(self, relative: dict[str, Any]) -> str | None:
        labels = []
        values = []
        if relative.get("ps_ratio"):
            labels.append("P/S")
            values.append(relative["ps_ratio"])
        if relative.get("pe_forward"):
            labels.append("Forward P/E")
            values.append(relative["pe_forward"])
        if relative.get("ev_revenue"):
            labels.append("EV/Revenue")
            values.append(relative["ev_revenue"])
        if relative.get("pb_ratio"):
            labels.append("P/B")
            values.append(relative["pb_ratio"])

        if not labels:
            return None

        fig, ax = plt.subplots(figsize=(8, 5))
        ax.bar(labels, values, color="steelblue", alpha=0.8)
        ax.set_title(f"{self.data.ticker} 估值倍數")
        ax.set_ylabel("倍數")
        ax.grid(True, axis="y", alpha=0.3)
        plt.tight_layout()

        path = self.figures_dir / f"{self.data.ticker}_valuation.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        return str(path)