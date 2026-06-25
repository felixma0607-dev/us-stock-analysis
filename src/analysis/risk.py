"""Risk analysis module."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import FIGURES_DIR, RISK_FREE_RATE
from src.data.fetcher import StockData

plt.rcParams["font.sans-serif"] = ["Arial Unicode MS", "PingFang TC", "Heiti TC", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False


@dataclass
class RiskResult:
    score: float
    risk_level: str
    summary: str
    metrics: dict[str, Any]
    chart_path: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class RiskAnalyzer:
    def __init__(self, data: StockData, figures_dir: Path = FIGURES_DIR):
        self.data = data
        self.figures_dir = figures_dir
        self.figures_dir.mkdir(parents=True, exist_ok=True)

    def analyze(self) -> RiskResult:
        metrics = self._compute_metrics()
        risk_level = self._risk_level(metrics)
        score = self._score(metrics)
        summary = self._build_summary(metrics, risk_level, score)
        chart_path = self._plot_risk(metrics)

        return RiskResult(
            score=score,
            risk_level=risk_level,
            summary=summary,
            metrics=metrics,
            chart_path=chart_path,
            details={"risk_level": risk_level},
        )

    def _returns(self, prices: pd.DataFrame) -> pd.Series:
        close = prices["Close"]
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        return close.astype(float).pct_change().dropna()

    def _compute_metrics(self) -> dict[str, Any]:
        stock_ret = self._returns(self.data.prices)
        bench_ret = self._returns(self.data.benchmark_prices)

        aligned = pd.concat([stock_ret, bench_ret], axis=1, join="inner").dropna()
        aligned.columns = ["stock", "bench"]

        beta_60 = self._beta(aligned.tail(60))
        beta_252 = self._beta(aligned)

        vol_30 = float(stock_ret.tail(30).std() * np.sqrt(252) * 100) if len(stock_ret) >= 30 else None
        vol_90 = float(stock_ret.tail(90).std() * np.sqrt(252) * 100) if len(stock_ret) >= 90 else None
        vol_252 = float(stock_ret.std() * np.sqrt(252) * 100) if len(stock_ret) >= 20 else None

        close = self.data.prices["Close"]
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        close = close.astype(float)
        rolling_max = close.cummax()
        drawdown = (close - rolling_max) / rolling_max
        max_drawdown = float(drawdown.min() * 100)

        var_95 = float(np.percentile(stock_ret.tail(252), 5) * 100) if len(stock_ret) >= 20 else None

        annual_return = float(stock_ret.mean() * 252)
        sharpe = ((annual_return - RISK_FREE_RATE) / (stock_ret.std() * np.sqrt(252))) if stock_ret.std() > 0 else None

        corr_spy = float(aligned["stock"].corr(aligned["bench"])) if len(aligned) > 20 else None

        peer_corrs = []
        for peer, pprices in self.data.peer_prices.items():
            try:
                peer_ret = self._returns(pprices)
                merged = pd.concat([stock_ret, peer_ret], axis=1, join="inner").dropna()
                if len(merged) > 20:
                    peer_corrs.append(float(merged.iloc[:, 0].corr(merged.iloc[:, 1])))
            except Exception:
                continue
        corr_peers = float(np.mean(peer_corrs)) if peer_corrs else None

        return {
            "beta_60d": beta_60,
            "beta_252d": beta_252,
            "volatility_30d": vol_30,
            "volatility_90d": vol_90,
            "volatility_252d": vol_252,
            "max_drawdown_pct": max_drawdown,
            "var_95_pct": var_95,
            "sharpe_ratio": float(sharpe) if sharpe is not None else None,
            "correlation_spy": corr_spy,
            "correlation_peers": corr_peers,
            "annual_return_pct": annual_return * 100,
            "_drawdown_series": drawdown,
        }

    def _beta(self, aligned: pd.DataFrame) -> float | None:
        if len(aligned) < 20:
            return None
        cov = aligned["stock"].cov(aligned["bench"])
        var = aligned["bench"].var()
        return float(cov / var) if var > 0 else None

    def _risk_level(self, metrics: dict[str, Any]) -> str:
        risk_points = 0
        beta = metrics.get("beta_252d") or metrics.get("beta_60d")
        if beta and beta > 1.3:
            risk_points += 2
        elif beta and beta > 1.0:
            risk_points += 1

        vol = metrics.get("volatility_252d")
        if vol and vol > 50:
            risk_points += 2
        elif vol and vol > 35:
            risk_points += 1

        mdd = metrics.get("max_drawdown_pct")
        if mdd and mdd < -40:
            risk_points += 2
        elif mdd and mdd < -25:
            risk_points += 1

        if risk_points >= 4:
            return "高"
        if risk_points >= 2:
            return "中"
        return "低"

    def _score(self, metrics: dict[str, Any]) -> float:
        """Higher score = lower risk (better)."""
        score = 70.0
        beta = metrics.get("beta_252d") or 1.0
        score -= max(0, (beta - 1) * 15)

        vol = metrics.get("volatility_252d") or 30
        score -= max(0, (vol - 30) * 0.5)

        mdd = metrics.get("max_drawdown_pct") or -20
        score -= max(0, abs(mdd + 20) * 0.3)

        sharpe = metrics.get("sharpe_ratio")
        if sharpe is not None:
            score += sharpe * 5

        return round(float(np.clip(score, 0, 100)), 1)

    def _build_summary(self, metrics: dict[str, Any], risk_level: str, score: float) -> str:
        beta = metrics.get("beta_252d") or metrics.get("beta_60d")
        vol = metrics.get("volatility_252d")
        mdd = metrics.get("max_drawdown_pct")
        parts = [f"風險評分 {score}/100，風險等級「{risk_level}」。"]
        if beta is not None:
            parts.append(f"Beta = {beta:.2f}。")
        if vol is not None:
            parts.append(f"年化波動率 {vol:.1f}%。")
        if mdd is not None:
            parts.append(f"最大回撤 {mdd:.1f}%。")
        return "".join(parts)

    def _plot_risk(self, metrics: dict[str, Any]) -> str:
        labels = ["Beta", "波動率", "最大回撤", "Sharpe", "SPY相關"]
        beta = metrics.get("beta_252d") or 1.0
        vol = (metrics.get("volatility_252d") or 30) / 50
        mdd = abs(metrics.get("max_drawdown_pct") or 20) / 50
        sharpe = metrics.get("sharpe_ratio") or 0
        corr = abs(metrics.get("correlation_spy") or 0.5)
        values = [min(beta, 2) / 2, min(vol, 1), min(mdd, 1), min(max(sharpe, 0), 2) / 2, corr]

        fig, ax = plt.subplots(figsize=(8, 5))
        bars = ax.barh(labels, values, color=["#e74c3c", "#e67e22", "#c0392b", "#27ae60", "#3498db"])
        ax.set_xlim(0, 1.2)
        ax.set_title(f"{self.data.ticker} 風險指標")
        ax.set_xlabel("標準化風險值（0-1）")
        for bar, val in zip(bars, values):
            ax.text(bar.get_width() + 0.02, bar.get_y() + bar.get_height() / 2, f"{val:.2f}", va="center")
        plt.tight_layout()

        path = self.figures_dir / f"{self.data.ticker}_risk.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        return str(path)