"""VCP and buy pattern detection (Mark Minervini style)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import FIGURES_DIR, VCP_CONFIG
from src.data.fetcher import StockData

plt.rcParams["font.sans-serif"] = ["Arial Unicode MS", "PingFang TC", "Heiti TC", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False


@dataclass
class PatternSignal:
    name: str
    signal: str  # 買入 / 偏多 / 觀察 / 不符合 / 回避
    detail: str


@dataclass
class PatternResult:
    vcp_score: float
    vcp_match: bool
    vcp_verdict: str
    summary: str
    checks: dict[str, bool]
    metrics: dict[str, Any]
    patterns: list[PatternSignal]
    chart_path: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class PatternAnalyzer:
    def __init__(self, data: StockData, figures_dir: Path = FIGURES_DIR):
        self.data = data
        self.figures_dir = figures_dir
        self.figures_dir.mkdir(parents=True, exist_ok=True)
        self.cfg = VCP_CONFIG

    def analyze(self) -> PatternResult:
        df = self._prepare_data()
        vcp_metrics = self._analyze_vcp(df)
        patterns = self._detect_patterns(df, vcp_metrics)
        verdict = self._verdict(vcp_metrics["vcp_score"], vcp_metrics["vcp_match"])
        summary = self._build_summary(vcp_metrics, verdict, patterns)
        chart_path = self._plot_vcp(df, vcp_metrics)

        return PatternResult(
            vcp_score=vcp_metrics["vcp_score"],
            vcp_match=vcp_metrics["vcp_match"],
            vcp_verdict=verdict,
            summary=summary,
            checks=vcp_metrics["checks"],
            metrics=vcp_metrics,
            patterns=patterns,
            chart_path=chart_path,
        )

    def _prepare_data(self) -> pd.DataFrame:
        df = self.data.prices.copy().sort_index()
        for col in ("Close", "High", "Low", "Volume"):
            if col in df.columns:
                val = df[col]
                if isinstance(val, pd.DataFrame):
                    val = val.iloc[:, 0]
                df[col] = val.astype(float)
        if "High" not in df.columns:
            df["High"] = df["Close"]
        if "Low" not in df.columns:
            df["Low"] = df["Close"]
        return df

    def _sma(self, series: pd.Series, n: int) -> pd.Series:
        return series.rolling(n).mean()

    def _atr(self, df: pd.DataFrame, n: int = 14) -> pd.Series:
        h, l, c = df["High"], df["Low"], df["Close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(n).mean()

    def _swing_lows(self, series: pd.Series, window: int = 8) -> list[tuple[pd.Timestamp, float]]:
        lows = []
        arr = series.values
        idx = series.index
        for i in range(window, len(arr) - window):
            if arr[i] == min(arr[i - window : i + window + 1]):
                lows.append((idx[i], float(arr[i])))
        return lows

    def _swing_highs(self, series: pd.Series, window: int = 8) -> list[tuple[pd.Timestamp, float]]:
        highs = []
        arr = series.values
        idx = series.index
        for i in range(window, len(arr) - window):
            if arr[i] == max(arr[i - window : i + window + 1]):
                highs.append((idx[i], float(arr[i])))
        return highs

    def _pullback_depths(self, close: pd.Series, lookback: int) -> list[dict[str, Any]]:
        recent = close.tail(lookback)
        highs = self._swing_highs(recent, window=8)
        lows = self._swing_lows(recent, window=8)
        if len(highs) < 2:
            return []

        depths = []
        for i, (hd, hp) in enumerate(highs[:-1]):
            subsequent = [(d, p) for d, p in lows if d > hd]
            if i + 1 < len(highs):
                subsequent = [(d, p) for d, p in subsequent if d < highs[i + 1][0]]
            if subsequent:
                ld, lp = min(subsequent, key=lambda x: x[1])
                depths.append({
                    "high_date": hd,
                    "low_date": ld,
                    "depth_pct": (hp - lp) / hp * 100,
                    "high": hp,
                    "low": lp,
                })
        return depths[-4:]

    def _analyze_vcp(self, df: pd.DataFrame) -> dict[str, Any]:
        close = df["Close"]
        vol = df["Volume"]
        price = float(close.iloc[-1])

        sma50 = float(self._sma(close, 50).iloc[-1])
        sma150 = float(self._sma(close, 150).iloc[-1]) if len(close) >= 150 else None
        sma200 = float(self._sma(close, 200).iloc[-1]) if len(close) >= 200 else None

        atr14 = self._atr(df, 14)
        atr_pct_now = float(atr14.iloc[-1] / price * 100)
        atr_pct_ago = (
            float(atr14.iloc[-self.cfg["atr_lookback_days"]] / close.iloc[-self.cfg["atr_lookback_days"]] * 100)
            if len(close) >= self.cfg["atr_lookback_days"]
            else None
        )

        depths = self._pullback_depths(close, self.cfg["pullback_lookback"])
        depth_values = [d["depth_pct"] for d in depths]
        contracting = (
            len(depth_values) >= 2
            and all(depth_values[i] >= depth_values[i + 1] for i in range(len(depth_values) - 1))
        )

        tightness = float((close.tail(10).max() - close.tail(10).min()) / price * 100)
        pivot = float(close.tail(self.cfg["pivot_lookback"]).max())
        dist_pivot = (pivot - price) / pivot * 100

        vol_20 = float(vol.tail(20).mean())
        vol_50 = float(vol.tail(50).mean())
        vol_dryup = vol_20 < vol_50 * self.cfg["volume_dryup_ratio"]

        stage2 = (
            price > sma50
            and (sma150 is None or sma50 > sma150)
            and (sma200 is None or price > sma200 * 0.9)
        )

        high_52w = float(close.tail(252).max()) if len(close) >= 60 else float(close.max())
        pct_from_high = (high_52w - price) / high_52w * 100

        checks: dict[str, bool] = {}
        score = 0
        weights = self.cfg["check_weights"]

        checks["上升趨勢 (Stage 2)"] = stage2
        if stage2:
            score += weights["stage2"]

        checks["回撤遞減 (VCP 核心)"] = contracting and len(depth_values) >= 2
        if checks["回撤遞減 (VCP 核心)"]:
            score += weights["contracting"]

        atr_contracting = (
            atr_pct_ago is not None and atr_pct_now < atr_pct_ago * self.cfg["atr_contraction_ratio"]
        )
        checks["波動收斂 (ATR 下降)"] = atr_contracting
        if atr_contracting:
            score += weights["atr_contracting"]

        checks["量縮 (洗盤)"] = vol_dryup
        if vol_dryup:
            score += weights["volume_dryup"]

        checks[f"接近 Pivot (<{self.cfg['pivot_distance_pct']}%)"] = dist_pivot < self.cfg["pivot_distance_pct"]
        if checks[f"接近 Pivot (<{self.cfg['pivot_distance_pct']}%)"]:
            score += weights["near_pivot"]

        checks[f"價格緊縮 (<{self.cfg['tightness_pct']}% 十日振幅)"] = tightness < self.cfg["tightness_pct"]
        if checks[f"價格緊縮 (<{self.cfg['tightness_pct']}% 十日振幅)"]:
            score += weights["tightness"]

        vcp_match = score >= self.cfg["match_threshold"]

        return {
            "price": price,
            "sma50": sma50,
            "sma150": sma150,
            "sma200": sma200,
            "stage2": stage2,
            "depths": depths,
            "depth_values": depth_values,
            "contracting": contracting,
            "atr_pct_now": atr_pct_now,
            "atr_pct_ago": atr_pct_ago,
            "tightness_10d": tightness,
            "pivot": pivot,
            "dist_pivot_pct": dist_pivot,
            "vol_dryup": vol_dryup,
            "high_52w": high_52w,
            "pct_from_high": pct_from_high,
            "vcp_score": score,
            "vcp_match": vcp_match,
            "checks": checks,
        }

    def _detect_patterns(self, df: pd.DataFrame, vcp: dict[str, Any]) -> list[PatternSignal]:
        close = df["Close"]
        vol = df["Volume"]
        price = float(close.iloc[-1])
        patterns: list[PatternSignal] = []

        pivot_20 = float(close.tail(20).max())
        vol_avg = float(vol.tail(50).mean())
        vol_today = float(vol.iloc[-1])

        if price >= pivot_20 * 0.98 and price < pivot_20:
            dist = (pivot_20 - price) / pivot_20 * 100
            patterns.append(PatternSignal(
                "Pivot 突破",
                "觀察",
                f"距 20 日高點 {dist:.1f}%，待放量突破 ${pivot_20:.2f}",
            ))
        elif price >= pivot_20 and vol_today > vol_avg * self.cfg["breakout_volume_ratio"]:
            patterns.append(PatternSignal(
                "Pivot 突破",
                "買入",
                f"突破 20 日高 ${pivot_20:.2f}，成交量放大",
            ))
        elif price >= pivot_20:
            patterns.append(PatternSignal(
                "Pivot 突破",
                "觀察",
                "價格過 20 日高但量能未放大，留意假突破",
            ))

        if len(close) >= 200:
            s50 = self._sma(close, 50)
            s200 = self._sma(close, 200)
            if s50.iloc[-1] > s200.iloc[-1] and s50.iloc[-5] <= s200.iloc[-5]:
                patterns.append(PatternSignal("黃金交叉", "買入", "SMA50 上穿 SMA200"))
            elif s50.iloc[-1] < s200.iloc[-1] and s50.iloc[-5] >= s200.iloc[-5]:
                patterns.append(PatternSignal("死亡交叉", "回避", "SMA50 下穿 SMA200"))
            elif s50.iloc[-1] > s200.iloc[-1]:
                patterns.append(PatternSignal("多頭排列", "偏多", "SMA50 > SMA200，中期趨勢向上"))
            else:
                patterns.append(PatternSignal("空頭排列", "回避", "SMA50 < SMA200，中期趨勢向下"))

        if len(close) >= 120:
            seg = close.tail(120)
            left_high = float(seg.iloc[:30].max())
            bottom = float(seg.iloc[30:90].min())
            right_high = float(seg.iloc[90:].max())
            handle_low = float(seg.tail(15).min())
            cup_depth = (left_high - bottom) / left_high * 100
            handle_depth = (right_high - handle_low) / right_high * 100
            if 12 < cup_depth < 35 and handle_depth < 15 and price >= right_high * 0.95:
                patterns.append(PatternSignal(
                    "杯柄形態 (Cup & Handle)",
                    "觀察",
                    f"杯深 {cup_depth:.0f}%，柄深 {handle_depth:.0f}%，接近突破 ${right_high:.2f}",
                ))

        lows = self._swing_lows(close.tail(120), 8)
        if len(lows) >= 2:
            l1, l2 = lows[-2][1], lows[-1][1]
            start, end = lows[-2][0], lows[-1][0]
            if start < end:
                mid_high = float(close.loc[start:end].max())
                if abs(l1 - l2) / l1 < 0.05 and price > mid_high * 0.97:
                    patterns.append(PatternSignal(
                        "雙底 (W 底)",
                        "買入",
                        f"兩底 ${l1:.2f} / ${l2:.2f}，頸線 ${mid_high:.2f}",
                    ))

        if len(close) >= 60:
            gain_8w = (price / float(close.iloc[-40]) - 1) * 100
            flag_range = (close.tail(15).max() - close.tail(15).min()) / price * 100
            if gain_8w > 25 and flag_range < 8:
                patterns.append(PatternSignal(
                    "高而窄旗形 (HTF)",
                    "買入",
                    f"8 週漲 {gain_8w:.0f}%，旗形振幅 {flag_range:.1f}%",
                ))

        base = close.tail(35)
        base_range = (base.max() - base.min()) / base.min() * 100
        base_top = float(base.max())
        if base_range < 15 and price >= base_top * 0.97:
            patterns.append(PatternSignal(
                "平底突破 (Base Breakout)",
                "觀察",
                f"35 日整理振幅 {base_range:.1f}%，接近箱頂 ${base_top:.2f}",
            ))

        s50v = vcp["sma50"]
        s20 = float(self._sma(close, 20).iloc[-1])
        if s50v < price < s50v * 1.03 and price > s20:
            patterns.append(PatternSignal(
                "50 日均線回踩",
                "買入",
                f"價格在 SMA50 (${s50v:.2f}) 附近獲支撐",
            ))

        if vcp["vcp_match"]:
            patterns.append(PatternSignal(
                "VCP 波動收縮",
                "買入",
                f"評分 {vcp['vcp_score']}/100，Pivot ${vcp['pivot']:.2f}",
            ))
        elif vcp["vcp_score"] >= self.cfg["partial_threshold"]:
            patterns.append(PatternSignal(
                "VCP 波動收縮",
                "觀察",
                f"評分 {vcp['vcp_score']}/100，部分條件成立",
            ))
        else:
            patterns.append(PatternSignal(
                "VCP 波動收縮",
                "不符合",
                f"評分 {vcp['vcp_score']}/100",
            ))

        return patterns

    def _verdict(self, score: float, match: bool) -> str:
        if match:
            return "符合 VCP"
        if score >= self.cfg["partial_threshold"]:
            return "部分成立"
        return "不符合"

    def _build_summary(
        self, vcp: dict[str, Any], verdict: str, patterns: list[PatternSignal]
    ) -> str:
        buy_signals = [p for p in patterns if p.signal == "買入"]
        parts = [
            f"形態分析：VCP 評分 {vcp['vcp_score']}/100，結論「{verdict}」。",
            f"現價 ${vcp['price']:.2f}，距 Pivot ${vcp['pivot']:.2f} 還有 {vcp['dist_pivot_pct']:.1f}%。",
        ]
        if vcp["depth_values"]:
            depths = ", ".join(f"{d:.1f}%" for d in vcp["depth_values"])
            parts.append(f"回撤序列：{depths}（{'遞減' if vcp['contracting'] else '未遞減'}）。")
        if buy_signals:
            names = "、".join(p.name for p in buy_signals)
            parts.append(f"觸發買入形態：{names}。")
        return "".join(parts)

    def _plot_vcp(self, df: pd.DataFrame, vcp: dict[str, Any]) -> str | None:
        close = df["Close"].tail(180)
        if close.empty:
            return None

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), gridspec_kw={"height_ratios": [3, 1]}, sharex=True)

        ax1.plot(close.index, close.values, color="black", linewidth=1.2, label="收盤價")
        sma50 = self._sma(df["Close"], 50).tail(180)
        ax1.plot(sma50.index, sma50.values, label="SMA50", alpha=0.8)
        if len(df) >= 200:
            sma200 = self._sma(df["Close"], 200).tail(180)
            ax1.plot(sma200.index, sma200.values, label="SMA200", alpha=0.8)

        ax1.axhline(vcp["pivot"], color="red", linestyle="--", alpha=0.6, label=f"Pivot ${vcp['pivot']:.2f}")

        for d in vcp.get("depths", []):
            ax1.annotate(
                f"-{d['depth_pct']:.0f}%",
                xy=(d["low_date"], d["low"]),
                fontsize=8,
                color="green",
                ha="center",
            )

        ax1.set_title(f"{self.data.ticker} VCP 形態分析（評分 {vcp['vcp_score']}/100）")
        ax1.legend(loc="upper left", fontsize=8)
        ax1.grid(True, alpha=0.3)

        vol = df["Volume"].tail(180)
        colors = ["steelblue" if v < vol.mean() else "orange" for v in vol.values]
        ax2.bar(vol.index, vol.values, color=colors, alpha=0.6, width=1)
        ax2.set_ylabel("成交量")
        ax2.grid(True, alpha=0.3)

        plt.tight_layout()
        path = self.figures_dir / f"{self.data.ticker}_vcp.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        return str(path)