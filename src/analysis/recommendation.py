"""Investment recommendation engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.analysis.fundamental import FundamentalResult
from src.analysis.patterns import PatternResult
from src.analysis.risk import RiskResult
from src.analysis.technical import TechnicalResult
from src.analysis.valuation import ValuationResult
from src.config import RECOMMENDATION_WEIGHTS
from src.data.fetcher import StockData


@dataclass
class RecommendationResult:
    composite_score: float
    rating: str
    summary: str
    bull_points: list[str]
    bear_points: list[str]
    watch_items: list[str]
    dimension_scores: dict[str, float]
    disclaimer: str = (
        "本報告由自動化框架產出，僅供研究參考，不構成投資建議。"
        "投資有風險，請自行判斷並諮詢專業顧問。"
    )
    details: dict[str, Any] = field(default_factory=dict)


class RecommendationEngine:
    RATING_THRESHOLDS = [
        (80, "強力買入"),
        (65, "買入"),
        (45, "持有"),
        (30, "減碼"),
        (0, "賣出"),
    ]

    def __init__(self, data: StockData):
        self.data = data

    def generate(
        self,
        fundamental: FundamentalResult,
        technical: TechnicalResult,
        risk: RiskResult,
        valuation: ValuationResult,
        patterns: PatternResult | None = None,
    ) -> RecommendationResult:
        growth_score = self._growth_score(fundamental)
        dimension_scores = {
            "fundamental": fundamental.score,
            "valuation": valuation.score,
            "technical": technical.score,
            "risk": risk.score,
            "growth": growth_score,
        }

        composite = sum(
            dimension_scores[k] * RECOMMENDATION_WEIGHTS[k]
            for k in RECOMMENDATION_WEIGHTS
        )
        composite = round(composite, 1)
        rating = self._rating(composite)

        bull_points = self._bull_points(fundamental, technical, valuation, risk, patterns)
        bear_points = self._bear_points(fundamental, technical, valuation, risk, patterns)
        watch_items = self._watch_items(patterns)
        summary = self._build_summary(composite, rating, fundamental, valuation, technical, patterns)

        return RecommendationResult(
            composite_score=composite,
            rating=rating,
            summary=summary,
            bull_points=bull_points,
            bear_points=bear_points,
            watch_items=watch_items,
            dimension_scores=dimension_scores,
        )

    def _growth_score(self, fundamental: FundamentalResult) -> float:
        rg = fundamental.metrics.get("revenue_growth_pct")
        r40 = fundamental.metrics.get("rule_of_40")
        scores = []
        if rg is not None:
            scores.append(min(100, max(0, rg * 3)))
        if r40 is not None:
            scores.append(min(100, max(0, r40 * 2)))
        return round(sum(scores) / len(scores), 1) if scores else 50.0

    def _rating(self, score: float) -> str:
        for threshold, label in self.RATING_THRESHOLDS:
            if score >= threshold:
                return label
        return "賣出"

    def _bull_points(
        self,
        f: FundamentalResult,
        t: TechnicalResult,
        v: ValuationResult,
        r: RiskResult,
        patterns: PatternResult | None = None,
    ) -> list[str]:
        points = []
        rg = f.metrics.get("revenue_growth_pct")
        if rg and rg > 20:
            points.append(f"營收維持高成長（{rg:.1f}%），雲端數據平台需求持續擴張。")

        r40 = f.metrics.get("rule_of_40")
        if r40 and r40 >= 40:
            points.append(f"Rule of 40 達標（{r40:.1f}），成長與獲利效率兼顯。")

        gm = f.metrics.get("gross_margin_pct")
        if gm and gm > 60:
            points.append(f"毛利率 {gm:.1f}%，展現 SaaS 規模經濟優勢。")

        if v.verdict == "低估":
            points.append("相對同業及 DCF 模型顯示估值具吸引力。")

        if t.signal == "偏多":
            points.append(f"技術面偏多，趨勢為{t.metrics.get('trend_label', '多頭')}。")

        if patterns and patterns.vcp_match:
            points.append(
                f"VCP 形態成立（{patterns.vcp_score}/100），"
                f"接近 Pivot ${patterns.metrics['pivot']:.2f}，具突破潛力。"
            )

        if patterns:
            for p in patterns.patterns:
                if p.signal == "買入" and "VCP" not in p.name:
                    points.append(f"{p.name}：{p.detail}")

        cash = f.metrics.get("total_cash")
        if cash and cash > 1e9:
            points.append(f"現金充裕（${cash/1e9:.1f}B），財務彈性高。")

        if len(points) < 3:
            points.append("產品差異化與生態系整合能力為長期護城河。")
        if len(points) < 3:
            points.append("企業數位轉型與 AI 數據需求為結構性順風。")

        return points[:3]

    def _bear_points(
        self,
        f: FundamentalResult,
        t: TechnicalResult,
        v: ValuationResult,
        r: RiskResult,
        patterns: PatternResult | None = None,
    ) -> list[str]:
        points = []

        if v.verdict == "高估":
            prem = v.metrics.get("ps_premium_pct")
            if prem:
                points.append(f"估值偏高，P/S 相對同業溢價 {prem:.1f}%。")

        nm = f.metrics.get("net_margin_pct")
        if nm is not None and nm < 0:
            points.append("尚未穩定獲利，營運槓桿轉正進度為關鍵。")

        if r.risk_level == "高":
            beta = r.metrics.get("beta_252d")
            beta_str = f"{beta:.2f}" if beta is not None else "N/A"
            points.append(f"風險等級偏高（Beta {beta_str}），波動劇烈。")

        if t.signal == "偏空":
            points.append("技術面偏空，短期動能疲弱。")

        if patterns:
            for p in patterns.patterns:
                if p.signal == "回避":
                    points.append(f"{p.name}：{p.detail}")
            if not patterns.vcp_match and patterns.vcp_score < 40:
                points.append(
                    f"VCP 未成型（{patterns.vcp_score}/100），"
                    f"距 Pivot 還有 {patterns.metrics['dist_pivot_pct']:.1f}%，不宜追高。"
                )

        mdd = r.metrics.get("max_drawdown_pct")
        if mdd and mdd < -30:
            points.append(f"歷史最大回撤達 {mdd:.1f}%，下行風險顯著。")

        if len(points) < 3:
            points.append("股權激勵與稀釋可能壓縮每股價值。")

        return points[:3]

    def _watch_items(self, patterns: PatternResult | None = None) -> list[str]:
        info = self.data.info
        items = [
            "下次財報：關注營收指引與獲利能力",
            "非 GAAP 營業利潤率與 FCF 改善進度",
        ]
        if patterns:
            pivot = patterns.metrics.get("pivot")
            items.insert(0, f"VCP Pivot 突破點：${pivot:.2f}（現距 {patterns.metrics['dist_pivot_pct']:.1f}%）")
            observe = [p for p in patterns.patterns if p.signal in ("觀察", "偏多")]
            for p in observe[:2]:
                items.append(f"形態觀察 — {p.name}：{p.detail}")
        ex_date = info.get("exDividendDate")
        if ex_date:
            items.append(f"除息日：{ex_date}")
        return items

    def _build_summary(
        self,
        composite: float,
        rating: str,
        f: FundamentalResult,
        v: ValuationResult,
        t: TechnicalResult,
        patterns: PatternResult | None = None,
    ) -> str:
        name = f.metrics.get("company_name", self.data.ticker)
        base = (
            f"{name}（{self.data.ticker}）綜合評分 {composite}/100，"
            f"投資建議「{rating}」。"
            f"基本面 {f.score}、估值 {v.score}（{v.verdict}）、"
            f"技術面 {t.score}（{t.signal}）"
        )
        if patterns:
            base += f"、VCP {patterns.vcp_verdict}（{patterns.vcp_score}/100）"
        return base + "。"