"""Configuration and defaults for stock analysis."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

# Benchmark for beta / correlation
BENCHMARK_TICKER = "SPY"

# Risk-free rate (annualized) for Sharpe ratio
RISK_FREE_RATE = 0.045

# DCF defaults
DCF_WACC = 0.10
DCF_TERMINAL_GROWTH = 0.03
DCF_PROJECTION_YEARS = 5

# Peer groups by ticker
PEERS: dict[str, list[str]] = {
    "SNOW": ["MDB", "DDOG", "CRM", "ORCL"],
    "MDB": ["SNOW", "DDOG", "CRM", "ORCL"],
    "DDOG": ["SNOW", "MDB", "CRM", "ORCL"],
    "CRM": ["SNOW", "MDB", "DDOG", "ORCL"],
    "ORCL": ["SNOW", "MDB", "DDOG", "CRM"],
    "NOK": ["ERIC", "CSCO", "QCOM", "LITE"],
    "ERIC": ["NOK", "CSCO", "QCOM", "LITE"],
}

DEFAULT_PEERS = ["SPY"]

# Recommendation weights
RECOMMENDATION_WEIGHTS = {
    "fundamental": 0.30,
    "valuation": 0.25,
    "technical": 0.20,
    "risk": 0.15,
    "growth": 0.10,
}

# Price history lookback
PRICE_LOOKBACK_YEARS = 2

# VCP pattern detection (Mark Minervini style)
VCP_CONFIG = {
    "pullback_lookback": 180,
    "pivot_lookback": 60,
    "atr_lookback_days": 60,
    "pivot_distance_pct": 8.0,
    "tightness_pct": 5.0,
    "volume_dryup_ratio": 0.85,
    "atr_contraction_ratio": 0.85,
    "breakout_volume_ratio": 1.3,
    "match_threshold": 60,
    "partial_threshold": 40,
    "check_weights": {
        "stage2": 20,
        "contracting": 25,
        "atr_contracting": 15,
        "volume_dryup": 15,
        "near_pivot": 15,
        "tightness": 10,
    },
}