"""Markdown report generator."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Template

from src.analysis.fundamental import FundamentalResult
from src.analysis.patterns import PatternResult
from src.analysis.recommendation import RecommendationResult
from src.analysis.risk import RiskResult
from src.analysis.technical import TechnicalResult
from src.analysis.valuation import ValuationResult
from src.config import REPORTS_DIR, VCP_CONFIG
from src.data.fetcher import StockData

REPORT_TEMPLATE = """# {{ ticker }} 美股分析報告

**{{ company_name }}** | 產出日期：{{ report_date }}

---

## 執行摘要

| 項目 | 結果 |
|------|------|
| 綜合評分 | **{{ recommendation.composite_score }}/100** |
| 投資建議 | **{{ recommendation.rating }}** |
| 現價 | ${{ technical.metrics.latest_price | round(2) }} |
| 基本面 | {{ fundamental.score }}/100 |
| 技術面 | {{ technical.score }}/100（{{ technical.signal }}） |
| 風險 | {{ risk.score }}/100（{{ risk.risk_level }}風險） |
| 估值 | {{ valuation.score }}/100（{{ valuation.verdict }}） |
| VCP 形態 | {{ patterns.vcp_score }}/100（{{ patterns.vcp_verdict }}） |

{{ recommendation.summary }}

---

## 公司概況

| 欄位 | 內容 |
|------|------|
| 代碼 | {{ ticker }} |
| 公司 | {{ company_name }} |
| 產業 | {{ fundamental.metrics.industry }} |
| 板塊 | {{ fundamental.metrics.sector }} |
| 市值 | {{ market_cap_str }} |

---

## 一、基本面分析

{{ fundamental.summary }}

### 關鍵指標

| 指標 | 數值 |
|------|------|
| 營收成長率 | {{ fmt_pct(fundamental.metrics.revenue_growth_pct) }} |
| 毛利率 | {{ fmt_pct(fundamental.metrics.gross_margin_pct) }} |
| 營業利益率 | {{ fmt_pct(fundamental.metrics.operating_margin_pct) }} |
| 淨利率 | {{ fmt_pct(fundamental.metrics.net_margin_pct) }} |
| FCF 利潤率 | {{ fmt_pct(fundamental.metrics.fcf_margin_pct) }} |
| Rule of 40 | {{ fmt_num(fundamental.metrics.rule_of_40) }} |
| 流動比率 | {{ fmt_num(fundamental.metrics.current_ratio) }} |
| 負債/權益 | {{ fmt_num(fundamental.metrics.debt_to_equity) }} |
| 現金 | {{ fmt_money(fundamental.metrics.total_cash) }} |

### 同業比較

{{ peer_table }}

{% if fundamental.chart_path %}
![基本面圖表]({{ rel_chart(fundamental.chart_path) }})
{% endif %}

---

## 二、技術面分析

{{ technical.summary }}

### 技術指標

| 指標 | 數值 |
|------|------|
| RSI(14) | {{ fmt_num(technical.metrics.rsi) }} |
| SMA 20 | ${{ fmt_num(technical.metrics.sma20) }} |
| SMA 50 | ${{ fmt_num(technical.metrics.sma50) }} |
| SMA 200 | ${{ fmt_num(technical.metrics.sma200) }} |
| 52週高 | ${{ fmt_num(technical.metrics.high_52w) }} |
| 52週低 | ${{ fmt_num(technical.metrics.low_52w) }} |
| 趨勢 | {{ technical.metrics.trend_label }} |
| 黃金交叉 | {{ "是" if technical.metrics.golden_cross else "否" }} |
| 死亡交叉 | {{ "是" if technical.metrics.death_cross else "否" }} |

{% if technical.chart_path %}
![技術分析圖表]({{ rel_chart(technical.chart_path) }})
{% endif %}

---

## 三、形態分析（VCP & 買入形態）

{{ patterns.summary }}

### VCP 條件檢查

| 條件 | 結果 |
|------|------|
{% for check, passed in patterns.checks.items() %}
| {{ check }} | {{ "✓ 通過" if passed else "✗ 未通過" }} |
{% endfor %}

### VCP 關鍵數據

| 指標 | 數值 |
|------|------|
| VCP 評分 | {{ patterns.vcp_score }}/100 |
| 結論 | {{ patterns.vcp_verdict }} |
| Pivot ({{ config.pivot_lookback }}日高) | ${{ fmt_num(patterns.metrics.pivot) }} |
| 距 Pivot | {{ fmt_pct(patterns.metrics.dist_pivot_pct) }} |
| 10 日振幅 | {{ fmt_pct(patterns.metrics.tightness_10d) }} |
| ATR% (現/60日前) | {{ fmt_num(patterns.metrics.atr_pct_now) }}% / {{ fmt_num(patterns.metrics.atr_pct_ago) }}% |
| 52 週高 | ${{ fmt_num(patterns.metrics.high_52w) }} |
| 距 52 週高 | {{ fmt_pct(patterns.metrics.pct_from_high) }} |
{% if depth_sequence %}
| 回撤序列 | {{ depth_sequence }} |
| 回撤遞減 | {{ "是" if patterns.metrics.contracting else "否" }} |
{% endif %}

### 買入形態檢測

| 形態 | 信號 | 說明 |
|------|------|------|
{% for p in patterns.patterns %}
| {{ p.name }} | {{ p.signal }} | {{ p.detail }} |
{% endfor %}

{% if patterns.chart_path %}
![VCP 形態圖表]({{ rel_chart(patterns.chart_path) }})
{% endif %}

---

## 四、風險分析

{{ risk.summary }}

### 風險指標

| 指標 | 數值 |
|------|------|
| Beta (252日) | {{ fmt_num(risk.metrics.beta_252d) }} |
| Beta (60日) | {{ fmt_num(risk.metrics.beta_60d) }} |
| 波動率 (30日) | {{ fmt_pct(risk.metrics.volatility_30d) }} |
| 波動率 (252日) | {{ fmt_pct(risk.metrics.volatility_252d) }} |
| 最大回撤 | {{ fmt_pct(risk.metrics.max_drawdown_pct) }} |
| VaR 95% (日) | {{ fmt_pct(risk.metrics.var_95_pct) }} |
| Sharpe 比率 | {{ fmt_num(risk.metrics.sharpe_ratio) }} |
| 與 SPY 相關性 | {{ fmt_num(risk.metrics.correlation_spy) }} |

{% if risk.chart_path %}
![風險圖表]({{ rel_chart(risk.chart_path) }})
{% endif %}

---

## 五、估值分析

{{ valuation.summary }}

### 相對估值

| 指標 | 數值 |
|------|------|
| P/E (Trailing) | {{ fmt_num(valuation.metrics.pe_trailing) }}x |
| P/E (Forward) | {{ fmt_num(valuation.metrics.pe_forward) }}x |
| P/S | {{ fmt_num(valuation.metrics.ps_ratio) }}x |
| P/B | {{ fmt_num(valuation.metrics.pb_ratio) }}x |
| EV/Revenue | {{ fmt_num(valuation.metrics.ev_revenue) }}x |
| 同業 P/S 中位數 | {{ fmt_num(valuation.metrics.peer_median_ps) }}x |
| P/S 相對溢價 | {{ fmt_pct(valuation.metrics.ps_premium_pct) }} |
| PEG | {{ fmt_num(valuation.metrics.peg_ratio) }} |

### DCF 情境分析（簡化模型）

| 情境 | 內在價值/股 |
|------|------------|
| 樂觀 | ${{ fmt_num(valuation.dcf_scenarios.optimistic) }} |
| 基準 | ${{ fmt_num(valuation.dcf_scenarios.base) }} |
| 保守 | ${{ fmt_num(valuation.dcf_scenarios.conservative) }} |

> DCF 假設：5 年營收 CAGR 依情境調整、FCF margin 逐年提升、WACC 9-11%、終值永續成長 3%。

{% if valuation.chart_path %}
![估值圖表]({{ rel_chart(valuation.chart_path) }})
{% endif %}

---

## 六、投資建議

### 綜合評分

| 維度 | 分數 | 權重 |
|------|------|------|
| 基本面 | {{ recommendation.dimension_scores.fundamental }} | 30% |
| 估值 | {{ recommendation.dimension_scores.valuation }} | 25% |
| 技術面 | {{ recommendation.dimension_scores.technical }} | 20% |
| 風險 | {{ recommendation.dimension_scores.risk }} | 15% |
| 成長動能 | {{ recommendation.dimension_scores.growth }} | 10% |
| **綜合** | **{{ recommendation.composite_score }}** | 100% |

### 多頭論點

{% for point in recommendation.bull_points %}
- {{ point }}
{% endfor %}

### 空頭論點

{% for point in recommendation.bear_points %}
- {{ point }}
{% endfor %}

### 關鍵觀察指標

{% for item in recommendation.watch_items %}
- {{ item }}
{% endfor %}

---

## 附錄

- **資料來源**：yfinance（免費資料，可能有延遲）
- **DCF 模型**：簡化營收+FCF 模型，非完整財務模型
- **免責聲明**：{{ recommendation.disclaimer }}
"""


class ReportGenerator:
    def __init__(self, output_dir: Path = REPORTS_DIR):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        data: StockData,
        fundamental: FundamentalResult,
        technical: TechnicalResult,
        risk: RiskResult,
        valuation: ValuationResult,
        recommendation: RecommendationResult,
        patterns: PatternResult,
        output_path: Path | None = None,
    ) -> Path:
        output_path = output_path or self.output_dir / f"{data.ticker}_analysis.md"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        peer_table = self._peer_table(fundamental)
        market_cap = data.info.get("marketCap")
        market_cap_str = self._fmt_money(market_cap) if market_cap else "N/A"
        depth_vals = patterns.metrics.get("depth_values", [])
        depth_sequence = (
            " → ".join(f"{d:.1f}%" for d in depth_vals) if depth_vals else ""
        )

        template = Template(REPORT_TEMPLATE)
        content = template.render(
            ticker=data.ticker,
            company_name=fundamental.metrics.get("company_name", data.ticker),
            report_date=datetime.now().strftime("%Y-%m-%d"),
            market_cap_str=market_cap_str,
            fundamental=fundamental,
            technical=technical,
            risk=risk,
            valuation=valuation,
            recommendation=recommendation,
            patterns=patterns,
            config=VCP_CONFIG,
            depth_sequence=depth_sequence,
            peer_table=peer_table,
            fmt_pct=self._fmt_pct,
            fmt_num=self._fmt_num,
            fmt_money=self._fmt_money,
            rel_chart=lambda p: self._rel_chart(p, output_path),
        )

        output_path.write_text(content, encoding="utf-8")
        return output_path

    def _peer_table(self, fundamental: FundamentalResult) -> str:
        df = fundamental.peer_comparison
        if df.empty:
            return "_無同業資料_"
        lines = ["| 代碼 | 毛利率 | 營收成長 | P/S |", "|------|--------|----------|-----|"]
        for _, row in df.iterrows():
            lines.append(
                f"| {row['ticker']} | {self._fmt_pct(row['gross_margin_pct'])} "
                f"| {self._fmt_pct(row['revenue_growth_pct'])} "
                f"| {self._fmt_num(row['ps_ratio'])}x |"
            )
        return "\n".join(lines)

    def _fmt_pct(self, val: Any) -> str:
        if val is None or (isinstance(val, float) and val != val):
            return "N/A"
        return f"{float(val):.1f}%"

    def _fmt_num(self, val: Any) -> str:
        if val is None or (isinstance(val, float) and val != val):
            return "N/A"
        return f"{float(val):.2f}"

    def _fmt_money(self, val: Any) -> str:
        if val is None:
            return "N/A"
        v = float(val)
        if abs(v) >= 1e12:
            return f"${v/1e12:.2f}T"
        if abs(v) >= 1e9:
            return f"${v/1e9:.2f}B"
        if abs(v) >= 1e6:
            return f"${v/1e6:.2f}M"
        return f"${v:,.0f}"

    def _rel_chart(self, chart_path: str, output_path: Path) -> str:
        if not chart_path:
            return ""
        chart = Path(chart_path)
        try:
            return str(chart.relative_to(output_path.parent))
        except ValueError:
            return chart.name