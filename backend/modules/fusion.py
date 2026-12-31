"""Fetch prices, forecast several horizons, attach news and track record."""
import threading
import time
from datetime import datetime, timezone

from modules.alpha_conn import AlphaVantageSentiment
from modules.backtest_tracker import BacktestTracker
from modules.forecaster import MIN_HISTORY, forecast
from modules.stock_data import StockDataManager


def _price(x):
    return float(f"{x:.6g}")  # keeps cheap assets from rounding to 0


CACHE_SECONDS = 300
CACHE_LIMIT = 200


class FusionEngine:
    def __init__(self, backtest_file=None):
        self.data_loader = StockDataManager()
        self.news = AlphaVantageSentiment()
        self.tracker = BacktestTracker(backtest_file) if backtest_file else BacktestTracker()
        self.cache = {}
        self._cache_lock = threading.Lock()

    def run_analysis(self, ticker):
        """Return a recent result if there is one, so repeat visits stay fast."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        now = time.monotonic()
        with self._cache_lock:
            hit = self.cache.get(ticker)
            if hit and hit[2] == today and now - hit[0] < CACHE_SECONDS:
                return hit[1]
        result = self._analyse(ticker, today)
        if result:  # failures are not cached, so they can be retried at once
            now = time.monotonic()
            with self._cache_lock:
                if len(self.cache) >= CACHE_LIMIT:
                    expired = [k for k, v in self.cache.items() if now - v[0] >= CACHE_SECONDS or v[2] != today]
                    for k in expired:
                        del self.cache[k]
                    if len(self.cache) >= CACHE_LIMIT:
                        self.cache.clear()
                self.cache[ticker] = (now, result, today)
        return result

    def _analyse(self, ticker, today=None):
        df = self.data_loader.fetch_data(ticker)
        if df is None:
            return None
        df = df[df["Close"].notna() & (df["Close"] > 0)]
        if len(df) < MIN_HISTORY:
            return None

        closes = df["Close"].astype(float)
        dates = [d.strftime("%Y-%m-%d") for d in df.index]
        trades_weekends = any(d.weekday() >= 5 for d in df.index[-30:])
        spans = (("1D", 1), ("7D", 7), ("30D", 30)) if trades_weekends else (("1D", 1), ("7D", 5), ("30D", 21))

        # Today's bar may still be moving, so it is never stored or used for grading.
        today = today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        complete_mask = [d < today for d in dates]
        complete_df = df.iloc[complete_mask]
        if len(complete_df) < MIN_HISTORY:
            return None
        complete_dates = [d for d, ok in zip(dates, complete_mask) if ok]
        complete_closes = complete_df["Close"].astype(float).tolist()
        complete = dict(zip(complete_dates, complete_closes))
        as_of = complete_dates[-1]

        opens = complete_df["Open"].astype(float).to_numpy() if "Open" in complete_df else None
        highs = complete_df["High"].astype(float).to_numpy() if "High" in complete_df else None
        lows = complete_df["Low"].astype(float).to_numpy() if "Low" in complete_df else None

        horizons, records = [], []
        for name, bars in spans:
            f = forecast(complete_closes, bars, opens=opens, highs=highs, lows=lows)
            for key in ("expected", "low", "high"):
                f[key] = _price(f[key])
            horizons.append({"horizon": name, **f})
            records.append({"asOf": as_of, "bars": bars, "horizon": name,
                            "expected": f["expected"], "low": f["low"], "high": f["high"]})
        track = self.tracker.update(ticker, complete, records)

        week = horizons[1]
        edge = week["probUp"] - week["probDown"]
        if week["usesModel"] and abs(edge) >= 10:
            bias = "Bullish Bias" if edge > 0 else "Bearish Bias"
            verb = "Leaning Bullish" if edge > 0 else "Leaning Bearish"
        else:
            bias, verb = "Neutral", "No clear direction"
        strength = "Medium" if abs(edge) >= 20 and week["usesModel"] else "Low"

        vol = week["dailyVolatility"]
        risk = "Elevated" if vol > 0.03 else "Low" if vol < 0.012 else "Moderate"
        model_type = week["backtest"].get("modelType", "none")
        if model_type == "drift":
            reason = "A slight long-run drift beat the no-change guess in testing, so the forecast leans slightly on it."
        elif model_type == "both":
            reason = "A price pattern and long-run drift beat the no-change guess in testing, so the forecast leans on them."
        elif week["usesModel"]:
            reason = "A price pattern beat the no-change guess in testing, so the forecast leans on it."
        else:
            reason = "No price pattern beat the no-change guess in testing, so no direction is claimed."
        summary = f"Typical daily swing is about {vol:.1%}. {reason}"

        return {
            "currentPrice": _price(closes.iloc[-1]),
            "asOf": dates[-1],
            "forecastFrom": as_of,
            "history": [{"date": d, "close": _price(c)} for d, c in zip(dates[-29:], closes.iloc[-29:])],
            "predictedPrice": week["expected"],
            "rangeLow": week["low"],
            "rangeHigh": week["high"],
            "scenarios": {"best": week["high"], "base": week["expected"], "worst": week["low"]},
            "timeframe": "7D",
            "horizons": horizons,
            "recommendation": bias,
            "actionVerb": verb,
            "signalStrength": strength,
            "signalValue": round(abs(edge) / 100, 2),
            "bayesianBeliefs": {"beliefs": {"Bullish": week["probUp"], "Neutral": week["probFlat"],
                                            "Bearish": week["probDown"]}},
            "regime": {"type": f"{risk} volatility", "risk": risk, "description": summary},
            "explanation": {"summary": summary},
            "news": self.news.get_sentiment(ticker),  # shown separately, not mixed into the price forecast
            "trackRecord": track,
            "predictionTime": datetime.now(timezone.utc).isoformat(),
        }
