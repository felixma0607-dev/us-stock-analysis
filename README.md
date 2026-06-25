# 美股分析框架 (US Stock Analysis)

模組化 Python 框架，支援基本面、技術面、風險、估值與投資建議五維度分析。

## 快速開始

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.cli SNOW
```

報告將產出至 `reports/SNOW_analysis.md`，圖表存於 `reports/figures/`。

## 專案結構

```
src/
├── config.py           # 預設參數、同業清單
├── data/fetcher.py     # yfinance 資料抓取
├── analysis/           # 五大分析模組
├── report/generator.py # Markdown 報告生成
└── cli.py              # 命令列入口
notebooks/              # Jupyter 示範
```

## 分析維度

| 模組 | 指標 |
|------|------|
| 基本面 | 毛利率、成長率、Rule of 40、同業比較 |
| 技術面 | SMA、RSI、MACD、布林帶、趨勢 |
| 形態分析 | VCP 波動收縮、Pivot 突破、杯柄、雙底、旗形等 |
| 風險 | Beta、波動率、最大回撤、VaR、Sharpe |
| 估值 | P/E、P/S、同業溢價、簡化 DCF |
| 投資建議 | 加權評分、多空論點 |

## 使用其他股票

```bash
python -m src.cli AAPL --output reports/AAPL_analysis.md
```

同業清單可在 `src/config.py` 的 `PEERS` 字典中設定。VCP 偵測參數（Pivot 距離、評分門檻等）可在 `VCP_CONFIG` 調整。

## 資料來源與限制

- 資料來自 [yfinance](https://github.com/ranaroussi/yfinance)（免費、可能有延遲）
- 部分 SaaS 指標（如 NRR）yfinance 不提供，報告中標示為 N/A
- DCF 為簡化模型，僅供相對參考
- **本框架產出之報告不構成投資建議**

## 測試

```bash
pytest tests/
```

## 美股篩選網站（Netlify + Render）

深色主題 Web App，支援搜尋、篩選可買入/即將買入標的。

```bash
# 產出資料
python scripts/build_universe.py
python scripts/scan_universe.py --limit 30

# 啟動 API（即時單股分析）
uvicorn api.main:app --reload --port 8000

# 啟動前端
cd frontend && npm install
VITE_API_URL=http://localhost:8000 npm run dev
```

部署說明見 [docs/DEPLOY.md](docs/DEPLOY.md)。