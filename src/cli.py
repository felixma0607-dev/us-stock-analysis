"""CLI entry point for stock analysis."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.analysis import (
    FundamentalAnalyzer,
    PatternAnalyzer,
    RecommendationEngine,
    RiskAnalyzer,
    TechnicalAnalyzer,
    ValuationAnalyzer,
)
from src.config import FIGURES_DIR, REPORTS_DIR
from src.data import StockDataFetcher
from src.report import ReportGenerator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="美股分析框架")
    parser.add_argument("ticker", help="股票代碼，例如 SNOW")
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=None,
        help="報告輸出路徑（預設 reports/{TICKER}_analysis.md）",
    )
    parser.add_argument(
        "--figures-dir",
        type=Path,
        default=FIGURES_DIR,
        help="圖表輸出目錄",
    )
    args = parser.parse_args(argv)

    ticker = args.ticker.upper()
    output = args.output or (REPORTS_DIR / f"{ticker}_analysis.md")

    print(f"正在分析 {ticker}...")
    print("  [1/7] 抓取資料...")
    data = StockDataFetcher(ticker).fetch_all()

    print("  [2/7] 基本面分析...")
    fundamental = FundamentalAnalyzer(data, args.figures_dir).analyze()

    print("  [3/7] 技術面分析...")
    technical = TechnicalAnalyzer(data, args.figures_dir).analyze()

    print("  [4/7] 形態分析 (VCP)...")
    patterns = PatternAnalyzer(data, args.figures_dir).analyze()

    print("  [5/7] 風險分析...")
    risk = RiskAnalyzer(data, args.figures_dir).analyze()

    print("  [6/7] 估值分析...")
    valuation = ValuationAnalyzer(data, args.figures_dir).analyze()

    print("  [7/7] 產出投資建議與報告...")
    recommendation = RecommendationEngine(data).generate(
        fundamental, technical, risk, valuation, patterns
    )
    report_path = ReportGenerator().generate(
        data, fundamental, technical, risk, valuation, recommendation, patterns, output
    )

    buy_patterns = [p.name for p in patterns.patterns if p.signal == "買入"]
    print()
    print("=" * 50)
    print(f"  {ticker} 分析完成")
    print(f"  綜合評分：{recommendation.composite_score}/100")
    print(f"  投資建議：{recommendation.rating}")
    print(f"  VCP 形態：{patterns.vcp_verdict}（{patterns.vcp_score}/100）")
    if buy_patterns:
        print(f"  買入形態：{', '.join(buy_patterns)}")
    print(f"  報告路徑：{report_path}")
    print("=" * 50)
    return 0


if __name__ == "__main__":
    sys.exit(main())