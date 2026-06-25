# 美股篩選網站建置計畫（Netlify + 即時混合版）

> 最後更新：2026-06-25  
> 狀態：待確認執行

## 目標

建立可部署至 **Netlify** 的美股篩選網站，支援：

1. 搜尋美股（代碼 / 公司名）
2. 篩選 **可買入** 與 **即將買入** 標的
3. 股票池：**S&P 500 + NASDAQ 100**（去重 ~520–600 檔）
4. **混合即時更新**（見下方架構）
5. **深色主題 UI**

---

## 即時更新策略（混合架構）

純 Netlify **無法**在每次開頁時重掃 600 檔（需 20–30 分鐘）。採用 **雙層資料**：

| 層級 | 資料來源 | 更新頻率 | 用途 |
|------|----------|----------|------|
| **快取層** | 靜態 `screener.json`（CI 產出） | 每 **2–4 小時** 重掃 | 篩選器列表、首頁統計 |
| **即時層** | 外部 API（Render/Railway） | **按需**（5–10 秒/股） | 個股詳情、搜尋後即時分析、「重新分析」按鈕 |

```mermaid
flowchart TB
    subgraph user [使用者]
        Browser[React前端_Netlify]
    end
    subgraph cache [快取層_每2-4小時]
        GHA[GitHub_Actions或Render_Cron]
        JSON[screener.json]
    end
    subgraph live [即時層_按需]
        API[FastAPI_on_Render]
        Analysis[src/analysis]
    end
    Browser -->|篩選列表| JSON
    Browser -->|個股/重新分析| API
    GHA --> JSON
    API --> Analysis
    GHA --> Analysis
```

### 使用者體驗

1. **打開篩選器** → 讀取快取 JSON（毫秒級），顯示「資料更新於 2 小時前」
2. **搜尋並點進 AAPL** → 呼叫即時 API，顯示 loading（~8 秒）→ 最新分析結果
3. **點「重新分析」** → 再次呼叫即時 API，覆蓋快取顯示
4. **背景每 2–4 小時** → 重掃 universe，更新 JSON，Netlify 自動 rebuild

---

## 為何需要外部 API？

| 需求 | Netlify  alone | 外部 API（Render 免費層） |
|------|----------------|---------------------------|
| 單股即時分析 ~8 秒 | Function 逾時 10 秒，極限 | FastAPI 長駐，穩定 |
| 600 檔批次掃描 | 不可行 | Cron job 或 GitHub Actions |
| 篩選列表快速載入 | 靜態 JSON ✓ | — |

**Render 免費層**（或 Railway）部署 FastAPI，Netlify 前端透過環境變數 `VITE_API_URL` 連線。

---

## 架構

```mermaid
flowchart LR
    subgraph netlify [Netlify]
        Static[React靜態站]
        Data[(screener.json)]
    end
    subgraph render [Render_API]
        FastAPI[FastAPI]
        LiveAnalyze[即時單股分析]
    end
    subgraph ci [定時掃描_每2-4h]
        Scanner[批次掃描器]
    end
    subgraph core [src/analysis]
        Modules[分析模組]
    end
    Static --> Data
    Static -->|GET /api/stocks/AAPL| FastAPI
    FastAPI --> LiveAnalyze
    LiveAnalyze --> Modules
    Scanner --> Modules
    Scanner --> Data
```

---

## 專案結構

```
us-stock-analysis/
├── netlify.toml                  # Netlify 部署設定
├── render.yaml                   # Render 一鍵部署 API（可選）
├── .github/workflows/
│   └── scan.yml                  # 每 2–4 小時掃描 + 觸發 Netlify 重建
├── api/                          # 即時 API（部署至 Render）
│   ├── main.py                   # FastAPI：GET /stocks/{ticker}
│   ├── requirements.txt
│   └── Dockerfile
├── scripts/
│   ├── build_universe.py         # 產出 universe.json
│   └── scan_universe.py          # 批次掃描 → screener.json
├── frontend/
│   ├── package.json
│   ├── netlify.toml              # 或根目錄統一
│   ├── public/data/              # 掃描產物（git 或 CI 寫入）
│   │   ├── universe.json
│   │   ├── screener.json
│   │   └── meta.json             # 最後更新時間、統計
│   ├── tailwind.config.ts
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx
│       ├── theme.css
│       ├── lib/api.ts            # 呼叫 /.netlify/functions/*
│       ├── pages/
│       │   ├── Home.tsx
│       │   ├── Screener.tsx
│       │   └── StockDetail.tsx
│       └── components/
│           ├── SearchBar.tsx
│           ├── StockTable.tsx
│           ├── FilterPanel.tsx
│           └── DataFreshness.tsx
└── src/                          # 既有 Python 分析框架（掃描腳本沿用）
```

---

## 股票池：S&P 500 + NASDAQ 100

| 來源 | 取得方式 | 預估數量 |
|------|----------|----------|
| S&P 500 | Wikipedia `pd.read_html` | ~503 |
| NASDAQ 100 | Wikipedia `pd.read_html` | ~101 |
| **合併去重** | 以 ticker 為 key union | **~520–600** |

- 產出 `frontend/public/data/universe.json`
- 每筆：`ticker`, `name`, `sector`, `indices`（`sp500` / `nasdaq100`）

---

## 買入分類門檻（平衡模式）

### 可買入 `buy_now`

滿足 **任一** 條件：

| # | 條件 |
|---|------|
| 1 | 投資建議為「買入」或「強力買入」 |
| 2 | VCP 評分 ≥ **55** |
| 3 | ≥ **2 個** 形態信號為「買入」 |
| 4 | VCP 符合 + 綜合評分 ≥ **60** |

### 即將買入 `watch`

**不屬於** `buy_now`，且滿足 **任一** 條件：

| # | 條件 |
|---|------|
| 1 | VCP 評分 **35–54** |
| 2 | 距 Pivot < **15%** 且 VCP ≥ 30 |
| 3 | ≥ **1 個**「觀察」形態 |
| 4 | 多頭排列 + RSI 40–60 + 距 Pivot < 20% |

> 邏輯集中於 `scripts/scan_universe.py`（呼叫 `src/analysis/`）

---

## 資料流程

### 1. 批次掃描（每 2–4 小時，GitHub Actions 或 Render Cron）

```yaml
# .github/workflows/scan.yml
on:
  schedule: [cron: '0 */4 * * 1-5']   # 每 4 小時（交易日）
  workflow_dispatch: {}
```

步驟：
1. `python scripts/build_universe.py`
2. `python scripts/scan_universe.py`（輕量模式，~20–30 分鐘）
3. Commit `frontend/public/data/*.json`
4. Netlify 自動 rebuild

### 2. 即時單股分析（Render API，按需）

```
GET https://your-api.onrender.com/api/stocks/AAPL
→ 5–10 秒回傳完整分析 JSON
```

- 沿用 `src/analysis/` 全模組
- 可加 `?light=true` 跳過圖表生成（加速至 ~5 秒）
- CORS 允許 Netlify 網域

### 3. 前端讀取策略

| 頁面 | 優先資料源 | fallback |
|------|------------|----------|
| 篩選器 | `screener.json`（快取） | — |
| 個股詳情 | **即時 API** | 快取 JSON（API 冷啟動或失敗時） |
| 搜尋 autocomplete | `universe.json`（本地） | — |
| 「重新分析」按鈕 | 強制即時 API | — |

### 4. 部署

**Netlify**（前端）：
```toml
[build]
  base = "frontend"
  command = "npm run build"
  publish = "dist"

[build.environment]
  VITE_API_URL = "https://your-api.onrender.com"

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
```

**Render**（即時 API）：
- Root: `api/`
- Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- 免費層冷啟動 ~30 秒（首次請求較慢，可顯示提示）

---

## API 端點

### 靜態（Netlify 打包）

| 路徑 | 說明 |
|------|------|
| `/data/universe.json` | 股票池 |
| `/data/screener.json` | 批次掃描結果（篩選器用） |
| `/data/meta.json` | `last_updated`、`buy_now_count`、`watch_count` |

### 即時（Render FastAPI）

| 路徑 | 說明 |
|------|------|
| `GET /api/stocks/{ticker}` | 即時完整分析（~5–10 秒） |
| `GET /api/stocks/{ticker}?light=true` | 輕量版（無圖表，~5 秒） |
| `GET /api/health` | 健康檢查 |

---

## 深色主題 UI

| Token | 色碼 | 用途 |
|-------|------|------|
| `bg-primary` | `#0f1117` | 頁面背景 |
| `bg-card` | `#1a1d27` | 卡片 |
| `bg-elevated` | `#242836` | hover / 輸入框 |
| `text-primary` | `#e8eaed` | 主文字 |
| `text-muted` | `#8b919a` | 次要文字 |
| `accent-green` | `#22c55e` | 可買入 |
| `accent-amber` | `#f59e0b` | 即將買入 |
| `accent-red` | `#ef4444` | 回避 |
| `accent-blue` | `#3b82f6` | 強調 |

頁面：首頁搜尋、篩選器 Tabs、個股詳情、**資料更新時間**提示列。

### 前端頁面行為

| 頁面 | 資料來源 |
|------|----------|
| **首頁** | 快取 `meta.json` 統計 + 搜尋 `universe.json` |
| **篩選器** | 快取 `screener.json`，client-side 篩選，顯示更新時間 |
| **個股詳情** | 進頁即呼叫 **Render 即時 API**；失敗時 fallback 快取；支援「重新分析」 |

---

## 部署步驟

### Netlify（前端）

1. 連接 GitHub repo
2. Base: `frontend` / Build: `npm run build` / Publish: `dist`
3. 環境變數：`VITE_API_URL=https://your-api.onrender.com`
4. 首次部署前產出 `public/data/*.json`

### Render（即時 API）

1. New Web Service → 連接 repo，Root Directory: `api`
2. Build: `pip install -r requirements.txt`
3. Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. 設定 CORS 允許 Netlify 網域

---

## 本地開發

```bash
# 終端 1：即時 API
cd api && pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# 終端 2：產出快取資料
python scripts/build_universe.py
python scripts/scan_universe.py --limit 50

# 終端 3：前端
cd frontend && npm install
VITE_API_URL=http://localhost:8000 npm run dev
```

---

## 實作順序

| # | 任務 | 說明 |
|---|------|------|
| 1 | 掃描腳本 | `build_universe.py` + `scan_universe.py` |
| 2 | 即時 API | `api/main.py` FastAPI，封裝 `src/analysis` |
| 3 | 靜態資料 | JSON schema + MVP 範例資料 |
| 4 | React 深色 UI | 篩選（快取）+ 詳情（即時 API） |
| 5 | netlify.toml | 前端部署 + `VITE_API_URL` |
| 6 | render.yaml | API 部署設定 |
| 7 | GitHub Actions | 每 4 小時批次掃描 |
| 8 | 文件 | Netlify + Render 雙平台部署指南 |

---

## 成本估算

| 服務 | 方案 | 費用 |
|------|------|------|
| Netlify | 免費 | $0 |
| Render API | 免費層 | $0（冷啟動、每月 750 小時） |
| GitHub Actions | 免費 | $0（public repo 無限分鐘） |

---

## 限制與取捨

| 項目 | 說明 |
|------|------|
| 篩選列表 | 每 2–4 小時更新（非秒級即時） |
| 個股詳情 | **即時**（按需 API，~5–10 秒） |
| Render 冷啟動 | 免費層閒置 15 分鐘後首請求多等 ~30 秒 |
| 600 檔全即時 | 仍不可行；僅單股按需即時 |
| 免責聲明 | 量化規則，不構成投資建議 |

---

## Todos

- [ ] scan-scripts — 批次掃描 + 平衡門檻分類
- [ ] live-api — FastAPI 即時單股分析（Render）
- [ ] static-data — universe / screener / meta JSON
- [ ] frontend-dark — React 深色 UI（快取篩選 + 即時詳情）
- [ ] netlify-config — 前端部署設定
- [ ] render-config — API 部署設定
- [ ] github-actions — 每 4 小時掃描 workflow
- [ ] integrate — 雙平台部署文件