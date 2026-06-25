"""Live stock analysis API for Render deployment."""

from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("MPLBACKEND", "Agg")
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.classifier import classify_stock, result_to_dict  # noqa: E402
from src.analysis import (  # noqa: E402
    FundamentalAnalyzer,
    PatternAnalyzer,
    RecommendationEngine,
    RiskAnalyzer,
    TechnicalAnalyzer,
    ValuationAnalyzer,
)
from src.data import StockDataFetcher  # noqa: E402

app = FastAPI(title="US Stock Analysis API", version="1.0.0")

ALLOWED_ORIGINS = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://localhost:8888,https://*.netlify.app",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "time": datetime.now(timezone.utc).isoformat()}


@app.get("/api/stocks/{ticker}")
def analyze_stock(ticker: str, light: bool = Query(True)):
    ticker = ticker.upper()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = StockDataFetcher(ticker).fetch_all()

            fundamental = FundamentalAnalyzer(data, tmp_path).analyze()
            technical = TechnicalAnalyzer(data, tmp_path).analyze()
            patterns = PatternAnalyzer(data, tmp_path).analyze()
            risk = RiskAnalyzer(data, tmp_path).analyze()
            valuation = ValuationAnalyzer(data, tmp_path).analyze()
            recommendation = RecommendationEngine(data).generate(
                fundamental, technical, risk, valuation, patterns
            )

            pattern_dicts = [{"name": p.name, "signal": p.signal} for p in patterns.patterns]
            category = classify_stock(
                rating=recommendation.rating,
                composite_score=recommendation.composite_score,
                vcp_score=patterns.vcp_score,
                vcp_match=patterns.vcp_match,
                dist_pivot_pct=patterns.metrics.get("dist_pivot_pct"),
                rsi=technical.metrics.get("rsi"),
                patterns=pattern_dicts,
                trend_label=technical.metrics.get("trend_label"),
            )

            result = result_to_dict(
                ticker,
                data.info.get("longName", ticker),
                data.info.get("sector"),
                [],
                fundamental, technical, risk, valuation, patterns,
                recommendation, category, light=light,
            )
            result["source"] = "live"
            result["scanned_at"] = datetime.now(timezone.utc).isoformat()
            return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e