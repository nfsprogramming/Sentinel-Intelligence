# Sentinel

Sentinel is a market forecasting web app (FastAPI backend, Next.js frontend) that estimates 80% price ranges for stocks, indices, and crypto across 1, 7, and 30 days, tests every forecast walk-forward against a "no change" baseline, and syncs live Yahoo Finance quotes while the page is open.

It is an educational project, **not financial advice**.

## Features (Implemented)

- **Walk-forward range forecasting:** Combines intraday OHLC volatility (Garman-Klass + overnight gap variance, with close-to-close fallback) and a mean-reverting volatility term structure (`ewma(0.94)` + `ewma(0.990)`).
- **Honest direction gating:** Heavily regularized standardized ridge regression (`penalty=250`) and a shrunk historical drift candidate (`0.5 × median`) are switched on only when they beat the "no change" guess out-of-sample over at least 6 independent test periods.
- **Persistent forecast grading:** Completed-day forecasts are saved to `backend/data/predictions.json` and automatically graded once target dates mature.
- **Real-time quote sync:** Polls `POST /quotes` every 15 seconds while the browser tab is visible (using Yahoo Finance `fast_info` with a 10-second thread-safe server cache).
- **Optional news sentiment:** Displays Alpha Vantage news mood separately when `ALPHA_VANTAGE_KEY` is configured; it never modifies the price forecast.
- **Security controls:** Strict ticker regex validation, optional constant-time API key authentication (`SENTINEL_API_KEY`, required in production), per-IP sliding-window rate limiting with opt-in trusted proxy headers, restrictive CORS, CSP, and hardened security headers.

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Uvicorn/Gunicorn, NumPy, Pandas, yfinance, Requests, python-dotenv
- **Frontend:** Next.js 16 (App Router, standalone output), React 19, TypeScript, Tailwind CSS v4
- **Data:** Yahoo Finance (primary + live quotes), Alpha Vantage (optional fallback prices and news sentiment)

## Prerequisites

- **Local run:** Python 3.12+, Node.js 20+ (22 recommended)
- **Docker run:** Docker Engine / Docker Desktop with Compose v2

## Quick Start (Local)

### Backend
```bash
cd backend
python -m venv venv
# Windows PowerShell: .\venv\Scripts\Activate.ps1
# macOS/Linux:        source venv/bin/activate
pip install -r requirements_lite.txt
cp .env.example .env
python main.py
```
The API runs at `http://127.0.0.1:8000` (health check: `GET /`).

### Frontend
```bash
cd frontend
npm ci
npm run dev
```
Open `http://localhost:3000`.

## Configuration

Copy `.env.example` to `.env` and replace placeholders. Never commit `.env` files or API keys.

| Variable | Default | Purpose |
|---|---|---|
| `SENTINEL_API_KEY` | empty (required in production) | Shared key between Next.js server actions and FastAPI (`X-API-Key`) |
| `ENVIRONMENT` | `development` (`production` in Docker) | Disables `/docs`, `/redoc`, `/openapi.json` and enforces `SENTINEL_API_KEY` in production |
| `ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated CORS allowlist |
| `RATE_LIMIT_MAX_REQUESTS` | `120` | Requests allowed per IP per window |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding rate-limit window length in seconds |
| `TRUST_PROXY_HEADERS` | `false` (`true` in Docker Compose) | Trust validated `X-Forwarded-For` client IP only behind a trusted proxy |
| `ENABLE_HSTS` | `false` | Enable `Strict-Transport-Security` header (set `true` only behind HTTPS) |
| `ALPHA_VANTAGE_KEY` | empty | Optional fallback daily prices and news sentiment |

## Docker

Both services run as non-root users on read-only root filesystems with dropped capabilities, pinned slim/alpine base images, and Gunicorn (`UvicornWorker`) + Next.js standalone server (no dev servers). Only port `3000` is published; the FastAPI backend stays on the private Docker network.

```bash
# 1. Configure secrets
cp .env.example .env
# Edit .env and set SENTINEL_API_KEY (e.g. openssl rand -hex 32)

# 2. Build and start
docker compose up --build -d

# 3. View logs
docker compose logs -f

# 4. Stop
docker compose down

# 5. Reset persisted forecast history volume
docker compose down -v
```

Open **http://localhost:3000** once healthy.

Scan built images for vulnerabilities:
```bash
docker scout cves sentinel-intelligence-backend sentinel-intelligence-frontend
# or with Trivy:
trivy image sentinel-intelligence-backend
trivy image sentinel-intelligence-frontend
```

## Testing & Verification

```bash
cd backend
python test_system.py       # active module smoke check
python test_forecaster.py   # synthetic random-walk, pattern, OHLC & tracker tests
python test_api.py          # validation, auth, rate-limit, quotes & cache tests
python evaluate.py BTC-USD AAPL "^NSEI"   # live walk-forward check (needs internet)

cd frontend
npm run lint
npx tsc --noEmit
npm run build
npm audit
```

## Project Structure

```text
backend/
  main.py                  # FastAPI server (/, /predict, /quotes)
  evaluate.py              # Walk-forward real-market evaluation CLI
  test_system.py           # Active module smoke check
  test_forecaster.py       # Offline forecaster & tracker tests
  test_api.py              # API validation, auth, rate-limit & cache tests
  requirements_lite.txt    # Active runtime dependencies
  modules/
    forecaster.py          # OHLC + term-structure volatility, ridge + drift gating
    fusion.py              # Orchestration, 5-min thread-safe cache, summary text
    stock_data.py          # Yahoo Finance history/live quotes + Alpha Vantage fallback
    alpha_conn.py          # Optional Alpha Vantage news sentiment
    backtest_tracker.py    # Atomic JSON storage and grading of past forecasts
frontend/
  app/
    page.tsx               # Main UI with 15s live quote sync
    actions.ts             # Server Actions (/predict, /quotes) with IP forwarding
    layout.tsx             # Root layout and metadata
    globals.css            # Newspaper palette and focus rules
  components/Charts.tsx    # PriceChart, Ranges, and Sparkline SVG components
  lib/format.ts            # Currency, percent, and date formatting
  lib/types.ts             # Shared TypeScript response types
```

> Note: Older documents (`README_OLD.md`, `SYSTEM_GUIDE.md`, `TRANSCENDENT_VISION.md`, `PRODUCTION_DEPLOYMENT.md`) and unused legacy modules in `backend/modules/` describe features the active app no longer uses.

## Limitations

- Past-price volatility models cannot foresee sudden news, earnings surprises, or regime shifts (e.g., 30-day crypto range coverage can lag after major crashes or rallies).
- Yahoo Finance `fast_info` quotes may be delayed depending on exchange and market hours.
- Rate limiting and caches are in-memory (single-worker deployment).
- Not financial advice.

## License

MIT — see [LICENSE](LICENSE).
