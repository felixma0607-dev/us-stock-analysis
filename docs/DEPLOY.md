# 部署指南（Netlify + Render）

## 架構

- **Netlify**：React 前端 + 靜態 `screener.json`
- **Render**：FastAPI 即時單股分析 API
- **GitHub Actions**：每 4 小時批次掃描更新 JSON

## 1. 部署即時 API（Render）

1. 登入 [Render](https://render.com) → New Web Service
2. 連接 GitHub repo
3. 設定：
   - Root Directory: 留空（使用 `render.yaml`）
   - 或手動：Build `pip install -r api/requirements.txt -r requirements.txt`
   - Start: `uvicorn api.main:app --host 0.0.0.0 --port $PORT`
4. 部署完成後取得 URL，例如 `https://us-stock-api.onrender.com`

## 2. 部署前端（Netlify）

1. 登入 [Netlify](https://netlify.com) → Add new site → Import from Git
2. 設定：
   - Base directory: `frontend`
   - Build command: `npm run build`
   - Publish directory: `frontend/dist`
3. 環境變數：
   ```
   VITE_API_URL=https://us-stock-api.onrender.com
   ```
4. Deploy

## 3. 首次產出資料

在本地或等 GitHub Actions 跑完：

```bash
pip install -r requirements.txt lxml html5lib
python scripts/build_universe.py
python scripts/scan_universe.py --limit 30   # 測試用
# 或全量：python scripts/scan_universe.py
git add frontend/public/data/
git commit -m "Add initial screener data"
git push
```

## 4. 本地開發

```bash
# 終端 1：API
cd /path/to/us-stock-analysis
source .venv/bin/activate
pip install -r api/requirements.txt
uvicorn api.main:app --reload --port 8000

# 終端 2：產資料
python scripts/build_universe.py
python scripts/scan_universe.py --limit 20

# 終端 3：前端
cd frontend
npm install
VITE_API_URL=http://localhost:8000 npm run dev
```

開啟 http://localhost:5173

## 5. GitHub Actions

推送至 GitHub 後，Actions 會每 4 小時（平日）自動掃描並 commit 更新 `frontend/public/data/`，Netlify 會自動 rebuild。

手動觸發：GitHub → Actions → Scan Universe → Run workflow