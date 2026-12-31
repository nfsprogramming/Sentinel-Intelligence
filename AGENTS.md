# Instructions for the coding agent

Read this before changing anything. Where README.md, SYSTEM_GUIDE.md, TRANSCENDENT_VISION.md
or PRODUCTION_DEPLOYMENT.md disagree with this file, trust this file and the code.

## Prompt

> This is my first project: Sentinel, a market forecasting web app (FastAPI backend,
> Next.js frontend). Read AGENTS.md first. Work through "Remaining tasks" in order.
> Run the checks after each task, fix what fails, and tell me plainly what you could
> not verify. Follow the rules. Explain changes in simple language. Ask me before
> deleting files or changing the design.

## How it works

- `backend/main.py`: API. `POST /predict` with `{"ticker","name"}`.
- `backend/modules/fusion.py`: builds the response.
- `backend/modules/forecaster.py`: 80% ranges, up/flat/down odds, walk-forward test.
- `backend/modules/backtest_tracker.py`: saves forecasts in `backend/data/predictions.json`
  and grades them on later requests.
- `backend/modules/stock_data.py`: prices from Yahoo Finance, Alpha Vantage as fallback.
- `backend/modules/alpha_conn.py`: news mood, shown separately from the forecast.
- `frontend/app/page.tsx`, `frontend/components/Charts.tsx`: the whole UI (one page).
- `frontend/lib/types.ts`: response shape. Keep it in step with `fusion.py`.

Other files in `backend/modules/` (LSTM, FinBERT, "elite", "omega", "transcendent" and so on)
are **not used** by the app. `test_system.py` still imports some of them.

## Run and check

    cd backend
    pip install -r requirements_lite.txt
    python test_forecaster.py          # no network needed
    python test_system.py
    python evaluate.py BTC-USD AAPL "^NSEI"   # needs internet
    python main.py                     # port 8000

    cd frontend
    npm ci
    npm run lint
    npm run build
    npm run dev                        # port 3000

Copy `.env.example` files as needed. `ALPHA_VANTAGE_KEY` is optional.

## Status

Verified:
- `test_forecaster.py` passed on made-up data: ranges held the real price about 78% of
  the time; the model switched on for 10/10 series with a planted pattern and 2/20 random ones.
- The page, bundled without Next.js or Tailwind and with stand-in data, loaded,
  switched assets and showed errors with no script errors.

Not verified:
- `npm ci`, lint, type check and `next build` (no internet where this was written).
- Styled appearance and mobile layout.
- The running API server, live market data, live news, Docker and CI.
- Forecast accuracy on real markets.

## Remaining tasks

1. Run every command above and fix failures.
2. Start both servers, check the page with real data on desktop and mobile widths.
3. Improve rate limiting: the backend sees only the Next.js server's IP, so the limit
   (now 120 per minute) is still shared by all visitors. Fix properly before going public.
4. Check the 5-minute result cache in `fusion.py` with real data.
5. Run `evaluate.py` on several tickers and report the results honestly.
6. Check the "Forecast starts from" date label with real data.
7. README.md is rewritten. Update or remove the older docs (ask me first).
8. After asking me: remove unused modules, old `backtest_history.json` files, and unused
   frontend packages (check `axios`, `recharts`, `framer-motion`, `lucide-react`,
   `clsx`, `tailwind-merge`) and `frontend/lib/utils.ts` if nothing imports it.
9. Add API tests for `/predict` (bad ticker, short history, wrong API key).

## Rules

- Never show sample or made-up data as real. A failed request must show an error.
- Never claim a direction unless the model beats the "no change" guess in testing.
- Always show ranges and test results. No "guaranteed", no fake confidence scores.
- Every forecast test must be walk-forward: no future data.
- Never commit `.env` files or API keys.
- Keep the footer saying this is not financial advice.

## Design

Light "newspaper" style: paper `#fbf9f4`, ink `#141414`, muted `#6b665c`, dividers `#d8d3c7`,
red `#b3261e`, green `#2f6b4f`. One font (Helvetica/Arial), 1px dividers, aligned columns.
No gradients, glow, pill cards or emoji. Plain-English headline.
