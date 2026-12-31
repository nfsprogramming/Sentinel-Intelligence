"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { getLiveQuotes, getMarketPrediction } from "./actions";
import { PriceChart, Ranges, Sparkline } from "@/components/Charts";
import { day, money, percent } from "@/lib/format";
import type { Forecast, LiveQuote } from "@/lib/types";

const ASSETS = [
  { ticker: "BTC-USD", name: "Bitcoin" },
  { ticker: "AAPL", name: "Apple" },
  { ticker: "TSLA", name: "Tesla" },
  { ticker: "MSFT", name: "Microsoft" },
  { ticker: "^NSEI", name: "Nifty 50" },
  { ticker: "^NSEBANK", name: "Bank Nifty" },
];

const QUOTE_POLL_MS = 15_000;

type Result = Forecast | { error: string };

const fetchForecast = async (ticker: string, name: string): Promise<Result> => {
  try {
    return await getMarketPrediction(ticker, name);
  } catch {
    return { error: "The request failed. Check your connection and try again." };
  }
};

function withLiveQuote(data: Forecast, quote?: LiveQuote): Forecast {
  if (!quote || !(quote.price > 0)) return data;
  const last = data.history.at(-1);
  const history =
    last && last.date === quote.asOf
      ? [...data.history.slice(0, -1), { ...last, close: quote.price }]
      : data.history;
  return { ...data, currentPrice: quote.price, history };
}

export default function Page() {
  const [active, setActive] = useState(ASSETS[0]);
  const [results, setResults] = useState<Record<string, Result>>({});
  const [quotes, setQuotes] = useState<Record<string, LiveQuote>>({});
  const [syncText, setSyncText] = useState<string>("");
  const [query, setQuery] = useState("");
  const pending = useRef(new Set<string>());
  const activeTickerRef = useRef(active.ticker);

  const load = useCallback(async (ticker: string, name: string) => {
    if (pending.current.has(ticker)) return;
    pending.current.add(ticker);
    const result = await fetchForecast(ticker, name);
    pending.current.delete(ticker);
    setResults((all) => ({ ...all, [ticker]: result }));
  }, []);

  const syncQuotes = useCallback(async () => {
    if (document.visibilityState !== "visible") return;
    const tickers = [...ASSETS.map((a) => a.ticker), activeTickerRef.current];
    const res = await getLiveQuotes(tickers);
    if ("error" in res) {
      setSyncText("Live sync unavailable");
      return;
    }
    setQuotes((prev) => ({ ...prev, ...res.quotes }));
    const timeLabel = new Date(res.serverTime || Date.now()).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
    setSyncText(`Live • ${timeLabel}`);
  }, []);

  // Fill the markets table one at a time so the backend is not flooded.
  useEffect(() => {
    (async () => {
      for (const asset of ASSETS) await load(asset.ticker, asset.name);
    })();
  }, [load]);

  // Keep prices synced in real time while the tab is visible.
  useEffect(() => {
    const first = window.setTimeout(syncQuotes, 0);
    const timer = window.setInterval(syncQuotes, QUOTE_POLL_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") syncQuotes();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearTimeout(first);
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [syncQuotes]);

  const open = (ticker: string, name: string) => {
    setActive({ ticker, name });
    activeTickerRef.current = ticker;
    const current = results[ticker];
    if (!current || "error" in current) {
      setResults((all) => {
        const rest = { ...all };
        delete rest[ticker];
        return rest;
      });
      load(ticker, name);
    }
    syncQuotes();
    window.scrollTo({ top: 0 });
  };

  const search = (event: FormEvent) => {
    event.preventDefault();
    const ticker = query.trim().toUpperCase();
    if (!ticker) return;
    open(ticker, ASSETS.find((a) => a.ticker === ticker)?.name ?? ticker);
    setQuery("");
  };

  const result = results[active.ticker];
  const rawData = result && !("error" in result) ? result : null;
  const activeQuote = quotes[active.ticker];
  const data = rawData ? withLiveQuote(rawData, activeQuote) : null;
  const week = data?.horizons.find((h) => h.horizon === "7D");
  const previous = activeQuote?.previousClose ?? data?.history.at(-2)?.close;

  return (
    <div className="mx-auto max-w-4xl px-5 pb-10">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-(--rule) py-4">
        <p className="text-xl font-bold">Sentinel</p>
        <nav className="flex flex-wrap gap-4 text-[13px]" aria-label="Assets">
          {ASSETS.map((a) => (
            <button key={a.ticker} onClick={() => open(a.ticker, a.name)} aria-pressed={active.ticker === a.ticker}
              className={`border-b-2 pb-1 ${active.ticker === a.ticker ? "border-(--red) font-bold" : "border-transparent text-(--muted)"}`}>
              {a.name}
            </button>
          ))}
        </nav>
        <form onSubmit={search} role="search">
          <input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search ticker" placeholder="Ticker, e.g. INFY.NS"
            maxLength={15} className="w-44 border-b border-(--rule) bg-transparent py-1 text-[13px] outline-none focus:border-(--ink)" />
        </form>
      </header>

      <main>
        {!result && <p className="py-24 text-(--muted)" role="status">Loading {active.name}…</p>}
        {result && "error" in result && (
          <div className="py-24" role="alert">
            <p>{result.error}</p>
            <button onClick={() => open(active.ticker, active.name)} className="mt-3 underline">Try again</button>
          </div>
        )}
        {data && week && (
          <>
            <section className="py-6">
              <h1 className="max-w-xl text-[26px] font-bold leading-tight">
                {week.usesModel
                  ? `${data.name}: ${data.actionVerb.toLowerCase()} for the week ahead.`
                  : `${data.name}: we can't tell which way it goes next.`}
              </h1>
              <p className="mt-3 text-[13px] text-(--muted)">
                <span className="mr-3 text-[22px] font-bold text-(--ink)">{money(data.ticker, data.currentPrice)}</span>
                {previous && previous > 0 && <span className={`mr-3 ${data.currentPrice < previous ? "text-(--red)" : "text-(--green)"}`}>{percent(data.currentPrice, previous)} on the day</span>}
                Price for {day(data.asOf)}
                {syncText && <> · {syncText}</>}
                {data.forecastFrom !== data.asOf && <>. Forecast starts from the {day(data.forecastFrom)} close.</>}
              </p>
              <div className="mt-4"><PriceChart data={data} /></div>
            </section>

            <div className="grid gap-8 border-t border-(--rule) py-6 md:grid-cols-2">
              <section>
                <h2 className="mb-4 text-[15px] font-bold">Where it could be</h2>
                <Ranges data={data} />
              </section>
              <section className="text-[13px] md:border-l md:border-(--rule) md:pl-8">
                <h2 className="mb-4 text-[15px] font-bold">How far to trust this</h2>
                <p className="mb-4">{data.explanation.summary}</p>
                {week.backtest.tested ? (
                  <dl className="grid grid-cols-[1fr_auto] gap-y-2">
                    <dt>Forecast error in 7-day test</dt><dd className="font-bold">{week.backtest.modelError}%</dd>
                    <dt>“No change” error</dt><dd className="font-bold">{week.backtest.noChangeError}%</dd>
                    <dt>Test prices inside the range</dt><dd className="font-bold">{week.backtest.rangeCoverage}%</dd>
                    {week.backtest.independentPeriods != null && <><dt>Independent test periods</dt><dd className="font-bold">{week.backtest.independentPeriods}</dd></>}
                    {week.backtest.directionHitRate != null && <><dt>Direction right</dt><dd className="font-bold">{week.backtest.directionHitRate}%</dd></>}
                  </dl>
                ) : <p>Not enough history to test this yet.</p>}
                <p className="mt-4">
                  {data.trackRecord.graded
                    ? `Saved forecasts graded so far: ${data.trackRecord.graded}. Inside the range: ${data.trackRecord.rangeCoverage}%.`
                    : "No saved forecasts have been graded yet."}
                </p>
                <p className="mt-4 text-(--muted)">
                  {data.news.available ? `News mood: ${data.news.label.toLowerCase()} (${data.news.articles} articles).` : "News mood is not available."}
                </p>
              </section>
            </div>
          </>
        )}

        <section className="overflow-x-auto border-t border-(--rule) pt-6">
          <h2 className="mb-3 text-[15px] font-bold">Markets</h2>
          <table className="w-full min-w-[520px] text-sm">
            <thead className="text-xs text-(--muted)">
              <tr className="border-b border-(--rule) [&>th]:py-2 [&>th]:font-normal">
                <th className="text-left">Asset</th><th className="text-left">Recent trend</th>
                <th className="text-right">Price</th><th className="text-right">Day</th><th className="text-right">Over chart period</th>
              </tr>
            </thead>
            <tbody>
              {ASSETS.map((a) => {
                const row = results[a.ticker];
                const rawRow = row && !("error" in row) ? row : null;
                const q = quotes[a.ticker];
                const d = rawRow ? withLiveQuote(rawRow, q) : null;
                const prevClose = q?.previousClose ?? (d && d.history.length >= 2 ? d.history.at(-2)!.close : undefined);
                const change = (then: number) => (
                  <td className={`text-right ${d!.currentPrice < then ? "text-(--red)" : "text-(--green)"}`}>{percent(d!.currentPrice, then)}</td>
                );
                return (
                  <tr key={a.ticker} className="border-b border-(--rule) [&>td]:py-2">
                    <td><button onClick={() => open(a.ticker, a.name)} className="hover:underline">{a.name}</button></td>
                    {d ? (
                      <>
                        <td><Sparkline values={d.history.map((h) => h.close)} /></td>
                        <td className="text-right">{money(a.ticker, d.currentPrice)}</td>
                        {prevClose && prevClose > 0 ? change(prevClose) : <td className="text-right text-(--muted)">—</td>}
                        {change(d.history[0].close)}
                      </>
                    ) : <td colSpan={4} className="text-right text-(--muted)">{row ? "Could not load" : "Loading…"}</td>}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      </main>

      <footer className="pt-5 text-xs text-(--muted)">
        Estimates from past prices, which can be delayed. Not financial advice.
      </footer>
    </div>
  );
}
