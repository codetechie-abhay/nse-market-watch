# NSE Market Watch — Personal Upstox Terminal

A personal NSE Market Watch web application replicating the 4 core NSE market sections from `NSE data.docx`, powered by the **Upstox API v2** (free monthly API access):

1. **Market Data > Pre-Open Market** — Advances / Declines / Unchanged summary, `F&O` / `NIFTY 50` / `ALL` filter, symbol search, and **Download CSV**.
2. **Market Data > Advances / Declines** — Full market breadth, `Advance` / `Decline` / `Unchanged` / `All` tabs, pagination, and **Download (.csv)**.
3. **Volume Gainers & Volume Spurts** — Compares today's live volume against **1-Week (5 trading days)** and **2-Week (10 trading days)** historical average volume (`No. of times` spike), across `F&O`, `Main Board`, and `SME`, with **Download (.csv)**.
4. **List of F&O Stocks** — Live list of NSE Equity & Index F&O underlyings directly from Upstox's official `NSE.json.gz` master file (lot size, freeze quantity, tick size, futures/options contract counts, nearest expiry, spot LTP), with **Download (.csv)**.

---

## Setup & Run

### 1. Backend (Python FastAPI)
```bash
cd /home/ayush/Downloads/nse-dashboard/backend
cp .env.example .env   # optional: paste UPSTOX_ACCESS_TOKEN or API Key/Secret
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)
```bash
cd /home/ayush/Downloads/nse-dashboard/frontend
npm run dev
```

Open **http://localhost:5173** in your browser.

---

## Connecting Your Upstox Account (Free)
- **Quickest method:** Generate a daily Access Token from the [Upstox Developer Apps](https://account.upstox.com/developer/apps) portal, click **"Demo Mode • Connect Upstox"** in the top-right header, paste the token, and click **Verify & Connect**.
- **OAuth Login method:** Add `UPSTOX_API_KEY`, `UPSTOX_API_SECRET`, and `UPSTOX_REDIRECT_URI=http://localhost:8000/api/auth/upstox/callback` inside `backend/.env`, restart the backend, and click **OAuth Login** in the connection modal.
- **Without a token:** The F&O Stocks list uses Upstox's public `NSE.json.gz` instrument master directly, while quote tables run in Demo/Preview mode until you connect a token.
