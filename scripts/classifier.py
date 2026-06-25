"""Buy category classification for screener."""

from __future__ import annotations

from typing import Any, Literal

Category = Literal["buy_now", "watch", "other"]

BUY_THRESHOLDS = {
    "vcp_buy_now": 55,
    "vcp_watch_min": 35,
    "vcp_watch_max": 54,
    "vcp_watch_pivot_min": 30,
    "pivot_distance_watch_pct": 15.0,
    "pivot_distance_momentum_pct": 20.0,
    "composite_with_vcp": 60,
    "buy_patterns_min": 2,
    "rsi_momentum_min": 40,
    "rsi_momentum_max": 60,
}


def classify_stock(
    rating: str,
    composite_score: float,
    vcp_score: float,
    vcp_match: bool,
    dist_pivot_pct: float | None,
    rsi: float | None,
    patterns: list[dict[str, str]],
    trend_label: str | None = None,
) -> Category:
    buy_signals = [p for p in patterns if p.get("signal") == "買入"]
    watch_signals = [p for p in patterns if p.get("signal") in ("觀察", "偏多")]

    is_buy_now = (
        rating in ("買入", "強力買入")
        or vcp_score >= BUY_THRESHOLDS["vcp_buy_now"]
        or len(buy_signals) >= BUY_THRESHOLDS["buy_patterns_min"]
        or (vcp_match and composite_score >= BUY_THRESHOLDS["composite_with_vcp"])
    )
    if is_buy_now:
        return "buy_now"

    dist = dist_pivot_pct if dist_pivot_pct is not None else 999.0
    vcp_partial = BUY_THRESHOLDS["vcp_watch_min"] <= vcp_score <= BUY_THRESHOLDS["vcp_watch_max"]
    near_pivot = (
        dist < BUY_THRESHOLDS["pivot_distance_watch_pct"]
        and vcp_score >= BUY_THRESHOLDS["vcp_watch_pivot_min"]
    )
    has_watch_pattern = len(watch_signals) >= 1
    momentum_setup = (
        trend_label in ("強勢多頭", "盤整", "多頭")
        and rsi is not None
        and BUY_THRESHOLDS["rsi_momentum_min"] <= rsi <= BUY_THRESHOLDS["rsi_momentum_max"]
        and dist < BUY_THRESHOLDS["pivot_distance_momentum_pct"]
    )

    if vcp_partial or near_pivot or has_watch_pattern or momentum_setup:
        return "watch"

    return "other"


def result_to_dict(
    ticker: str,
    name: str,
    sector: str | None,
    indices: list[str],
    fundamental,
    technical,
    risk,
    valuation,
    patterns,
    recommendation,
    category: Category,
    light: bool = True,
) -> dict[str, Any]:
    buy_pats = [p.name for p in patterns.patterns if p.signal == "買入"]
    watch_pats = [p.name for p in patterns.patterns if p.signal in ("觀察", "偏多")]

    return {
        "ticker": ticker,
        "name": name,
        "sector": sector,
        "indices": indices,
        "price": technical.metrics.get("latest_price"),
        "composite_score": recommendation.composite_score,
        "rating": recommendation.rating,
        "category": category,
        "fundamental_score": fundamental.score,
        "technical_score": technical.score,
        "technical_signal": technical.signal,
        "risk_score": risk.score,
        "risk_level": risk.risk_level,
        "valuation_score": valuation.score,
        "valuation_verdict": valuation.verdict,
        "vcp_score": patterns.vcp_score,
        "vcp_verdict": patterns.vcp_verdict,
        "vcp_match": patterns.vcp_match,
        "pivot": patterns.metrics.get("pivot"),
        "dist_pivot_pct": patterns.metrics.get("dist_pivot_pct"),
        "rsi": technical.metrics.get("rsi"),
        "trend_label": technical.metrics.get("trend_label"),
        "buy_patterns": buy_pats,
        "watch_patterns": watch_pats,
        "patterns": [
            {"name": p.name, "signal": p.signal, "detail": p.detail}
            for p in patterns.patterns
        ],
        "summary": recommendation.summary,
        "light": light,
    }