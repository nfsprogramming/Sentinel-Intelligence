import io
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pandas as pd
import requests
import yfinance as yf
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger("sentinel.data")

QUOTE_CACHE_SECONDS = 10
QUOTE_CACHE_LIMIT = 500
_TICKER_RE = re.compile(r"^[A-Z0-9.\-^=]{1,15}$")


def _normalize_df(df):
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    if "Close" not in df.columns:
        return None
    df = df.copy()
    idx = pd.to_datetime(df.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    df.index = idx
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]
    for col in ("Open", "High", "Low", "Close", "Volume"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


class StockDataManager:
    def __init__(self):
        self.alpha_key = os.getenv("ALPHA_VANTAGE_KEY")
        self._quote_cache = {}
        self._quote_lock = threading.Lock()

    def fetch_live_quote(self, ticker):
        """Fetch latest quote for a single ticker via Yahoo Finance fast_info."""
        clean = ticker.strip().upper()
        if not _TICKER_RE.match(clean):
            return None
        now = time.monotonic()
        with self._quote_lock:
            hit = self._quote_cache.get(clean)
            if hit and now - hit[0] < QUOTE_CACHE_SECONDS:
                return hit[1]
        try:
            fi = yf.Ticker(clean).fast_info
            last = getattr(fi, "last_price", None)
            prev = getattr(fi, "previous_close", None)
            if last is None or not (float(last) > 0):
                return None
            price = float(f"{float(last):.6g}")
            prev_close = float(f"{float(prev):.6g}") if (prev is not None and float(prev) > 0) else None
            quote = {
                "price": price,
                "previousClose": prev_close,
                "asOf": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "updatedAt": datetime.now(timezone.utc).isoformat(),
            }
            now = time.monotonic()
            with self._quote_lock:
                if len(self._quote_cache) >= QUOTE_CACHE_LIMIT:
                    expired = [k for k, v in self._quote_cache.items() if now - v[0] >= QUOTE_CACHE_SECONDS]
                    for k in expired:
                        del self._quote_cache[k]
                    if len(self._quote_cache) >= QUOTE_CACHE_LIMIT:
                        self._quote_cache.clear()
                self._quote_cache[clean] = (now, quote)
            return quote
        except Exception as e:
            logger.warning("Live quote failed for %s: %s", clean, type(e).__name__)
            return None

    def fetch_live_quotes(self, tickers):
        """Fetch latest quotes concurrently for multiple tickers."""
        unique = list(dict.fromkeys(t.strip().upper() for t in tickers if _TICKER_RE.match(t.strip().upper())))
        if not unique:
            return {}
        results = {}
        with ThreadPoolExecutor(max_workers=min(6, len(unique))) as pool:
            futures = {t: pool.submit(self.fetch_live_quote, t) for t in unique}
            for t, fut in futures.items():
                q = fut.result()
                if q is not None:
                    results[t] = q
        return results

    def fetch_data(self, ticker, start_date="2018-01-01"):
        """Fetch OHLCV data from Yahoo Finance, fallback to Alpha Vantage."""
        clean = ticker.strip().upper()
        if not _TICKER_RE.match(clean):
            logger.warning("Rejected invalid ticker format")
            return None
        logger.info("Fetching data for %s via Yahoo Finance", clean)
        try:
            df = yf.download(clean, start=start_date, progress=False, auto_adjust=True, timeout=15)
            if df is not None and not df.empty:
                df = _normalize_df(df)
                if df is not None and not df.empty:
                    logger.info("Fetched %d records for %s from Yahoo Finance", len(df), clean)
                    return df
        except Exception as e:
            logger.warning("Yahoo fetch failed for %s: %s", clean, type(e).__name__)

        if self.alpha_key:
            logger.info("Fallback: fetching %s from Alpha Vantage", clean)
            try:
                resp = requests.get(
                    "https://www.alphavantage.co/query",
                    params={
                        "function": "TIME_SERIES_DAILY",
                        "symbol": clean,
                        "outputsize": "full",
                        "apikey": self.alpha_key,
                        "datatype": "csv",
                    },
                    timeout=15,
                )
                resp.raise_for_status()
                df = pd.read_csv(io.StringIO(resp.text))
                if "timestamp" not in df.columns:
                    logger.warning("Alpha Vantage returned no time series for %s", clean)
                    return None
                df["Date"] = pd.to_datetime(df["timestamp"])
                df.set_index("Date", inplace=True)
                df.rename(
                    columns={"close": "Close", "open": "Open", "high": "High", "low": "Low", "volume": "Volume"},
                    inplace=True,
                )
                df = _normalize_df(df)
                if df is not None:
                    df = df[df.index >= start_date]
                    if not df.empty:
                        logger.info("Fetched %d records for %s from Alpha Vantage", len(df), clean)
                        return df
            except Exception as e:
                logger.warning("Alpha Vantage fetch failed for %s: %s", clean, type(e).__name__)

        return None
