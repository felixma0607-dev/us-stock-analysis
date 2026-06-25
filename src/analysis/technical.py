"""Technical analysis module."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import ta

from src.config import FIGURES_DIR
from src.data.fetcher import StockData

plt.rcParams["font.sans-serif"] = ["Arial Unicode MS", "PingFang TC", "Heiti TC", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False


@dataclass
class TechnicalResult:
    score: float
    signal: str
    summary: str
    metrics: dict[str, Any]
    chart_path: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class TechnicalAnalyzer:
    def __init__(self, data: StockData, figures_dir: Path = FIGURES_DIR):
        self.data = data
        self.figures_dir = figures_dir
        self.figures_dir.mkdir(parents=True, exist_ok=True)

    def analyze(self) -> TechnicalResult:
        df = self._prepare_data()
        metrics = self._compute_metrics(df)
        signal = self._determine_signal(metrics)
        score = self._score(metrics, signal)
        summary = self._build_summary(metrics, signal, score)
        chart_path = self._plot_chart(df, metrics)

        return TechnicalResult(
            score=score,
            signal=signal,
            summary=summary,
            metrics=metrics,
            chart_path=chart_path,
            details={"trend": metrics.get("trend_label")},
        )

    def _prepare_data(self) -> pd.DataFrame:
        df = self.data.prices.copy()
        df = df.sort_index()
        close = df["Close"]
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        df["Close"] = close.astype(float)
        df["Volume"] = df["Volume"].astype(float) if "Volume" in df.columns else 0.0
        return df

    def _compute_metrics(self, df: pd.DataFrame) -> dict[str, Any]:
        close = df["Close"]
        volume = df["Volume"]

        sma20 = close.rolling(20).mean()
        sma50 = close.rolling(50).mean()
        sma200 = close.rolling(200).mean()

        rsi = ta.momentum.RSIIndicator(close, window=14).rsi()
        macd_ind = ta.trend.MACD(close)
        bb = ta.volatility.BollingerBands(close, window=20, window_dev=2)

        latest_price = float(close.iloc[-1])
        latest_rsi = float(rsi.iloc[-1]) if pd.notna(rsi.iloc[-1]) else None
        latest_sma20 = float(sma20.iloc[-1]) if pd.notna(sma20.iloc[-1]) else None
        latest_sma50 = float(sma50.iloc[-1]) if pd.notna(sma50.iloc[-1]) else None
        latest_sma200 = float(sma200.iloc[-1]) if pd.notna(sma200.iloc[-1]) else None

        golden_cross = False
        death_cross = False
        if pd.notna(sma50.iloc[-1]) and pd.notna(sma200.iloc[-1]) and len(sma50) > 2:
            golden_cross = sma50.iloc[-1] > sma200.iloc[-1] and sma50.iloc[-2] <= sma200.iloc[-2]
            death_cross = sma50.iloc[-1] < sma200.iloc[-1] and sma50.iloc[-2] >= sma200.iloc[-2]

        avg_vol_20 = float(volume.rolling(20).mean().iloc[-1]) if len(volume) >= 20 else None
        latest_vol = float(volume.iloc[-1])
        vol_ratio = (latest_vol / avg_vol_20) if avg_vol_20 else None

        high_52w = float(close.tail(252).max()) if len(close) >= 20 else latest_price
        low_52w = float(close.tail(252).min()) if len(close) >= 20 else latest_price

        short_trend = "多頭" if latest_sma20 and latest_price > latest_sma20 else "空頭"
        mid_trend = "多頭" if latest_sma50 and latest_price > latest_sma50 else "空頭"
        long_trend = "多頭" if latest_sma200 and latest_price > latest_sma200 else "空頭"

        if short_trend == mid_trend == long_trend == "多頭":
            trend_label = "強勢多頭"
        elif short_trend == mid_trend == long_trend == "空頭":
            trend_label = "強勢空頭"
        else:
            trend_label = "盤整"

        return {
            "latest_price": latest_price,
            "rsi": latest_rsi,
            "sma20": latest_sma20,
            "sma50": latest_sma50,
            "sma200": latest_sma200,
            "macd": float(macd_ind.macd().iloc[-1]) if pd.notna(macd_ind.macd().iloc[-1]) else None,
            "macd_signal": float(macd_ind.macd_signal().iloc[-1]) if pd.notna(macd_ind.macd_signal().iloc[-1]) else None,
            "macd_hist": float(macd_ind.macd_diff().iloc[-1]) if pd.notna(macd_ind.macd_diff().iloc[-1]) else None,
            "bb_upper": float(bb.bollinger_hband().iloc[-1]) if pd.notna(bb.bollinger_hband().iloc[-1]) else None,
            "bb_lower": float(bb.bollinger_lband().iloc[-1]) if pd.notna(bb.bollinger_lband().iloc[-1]) else None,
            "golden_cross": golden_cross,
            "death_cross": death_cross,
            "volume_ratio": vol_ratio,
            "high_52w": high_52w,
            "low_52w": low_52w,
            "short_trend": short_trend,
            "mid_trend": mid_trend,
            "long_trend": long_trend,
            "trend_label": trend_label,
            "_df_enriched": df.assign(
                SMA20=sma20, SMA50=sma50, SMA200=sma200, RSI=rsi,
                MACD=macd_ind.macd(), MACD_Signal=macd_ind.macd_signal(),
                BB_Upper=bb.bollinger_hband(), BB_Lower=bb.bollinger_lband(),
            ),
        }

    def _determine_signal(self, metrics: dict[str, Any]) -> str:
        bullish = 0
        bearish = 0

        if metrics["latest_price"] and metrics["sma50"]:
            bullish += 1 if metrics["latest_price"] > metrics["sma50"] else -1
        if metrics["rsi"]:
            if metrics["rsi"] < 30:
                bullish += 1
            elif metrics["rsi"] > 70:
                bearish += 1
        if metrics["macd_hist"]:
            bullish += 1 if metrics["macd_hist"] > 0 else -1
        if metrics["golden_cross"]:
            bullish += 2
        if metrics["death_cross"]:
            bearish += 2
        if metrics["trend_label"] == "強勢多頭":
            bullish += 1
        elif metrics["trend_label"] == "強勢空頭":
            bearish += 1

        net = bullish - bearish
        if net >= 2:
            return "偏多"
        if net <= -2:
            return "偏空"
        return "中性"

    def _score(self, metrics: dict[str, Any], signal: str) -> float:
        base = {"偏多": 70, "中性": 50, "偏空": 30}[signal]
        if metrics["rsi"]:
            if 40 <= metrics["rsi"] <= 60:
                base += 5
            elif metrics["rsi"] > 75:
                base -= 10
            elif metrics["rsi"] < 25:
                base += 10
        if metrics["golden_cross"]:
            base += 10
        if metrics["death_cross"]:
            base -= 10
        return round(float(np.clip(base, 0, 100)), 1)

    def _build_summary(self, metrics: dict[str, Any], signal: str, score: float) -> str:
        price = metrics["latest_price"]
        rsi = metrics.get("rsi")
        trend = metrics.get("trend_label", "N/A")
        parts = [
            f"技術面評分 {score}/100，綜合信號「{signal}」。",
            f"現價 ${price:.2f}，趨勢為{trend}。",
        ]
        if rsi is not None:
            parts.append(f"RSI(14) = {rsi:.1f}。")
        if metrics.get("golden_cross"):
            parts.append("出現黃金交叉。")
        if metrics.get("death_cross"):
            parts.append("出現死亡交叉。")
        return "".join(parts)

    def _plot_chart(self, df: pd.DataFrame, metrics: dict[str, Any]) -> str:
        enriched = metrics["_df_enriched"].tail(252)
        fig, axes = plt.subplots(3, 1, figsize=(12, 10), gridspec_kw={"height_ratios": [3, 1, 1]}, sharex=True)

        ax1 = axes[0]
        ax1.plot(enriched.index, enriched["Close"], label="收盤價", color="black", linewidth=1.2)
        ax1.plot(enriched.index, enriched["SMA20"], label="SMA20", alpha=0.8)
        ax1.plot(enriched.index, enriched["SMA50"], label="SMA50", alpha=0.8)
        ax1.plot(enriched.index, enriched["SMA200"], label="SMA200", alpha=0.8)
        ax1.fill_between(enriched.index, enriched["BB_Lower"], enriched["BB_Upper"], alpha=0.1, label="布林帶")
        ax1.set_title(f"{self.data.ticker} 技術分析")
        ax1.legend(loc="upper left", fontsize=8)
        ax1.grid(True, alpha=0.3)

        ax2 = axes[1]
        ax2.bar(enriched.index, enriched["Volume"], color="steelblue", alpha=0.6, width=1)
        ax2.set_ylabel("成交量")
        ax2.grid(True, alpha=0.3)

        ax3 = axes[2]
        ax3.plot(enriched.index, enriched["RSI"], color="purple", linewidth=1)
        ax3.axhline(70, color="red", linestyle="--", alpha=0.5)
        ax3.axhline(30, color="green", linestyle="--", alpha=0.5)
        ax3.set_ylabel("RSI")
        ax3.set_ylim(0, 100)
        ax3.grid(True, alpha=0.3)

        plt.tight_layout()
        path = self.figures_dir / f"{self.data.ticker}_technical.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        return str(path)