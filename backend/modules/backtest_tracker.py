"""Saves each forecast and grades it once enough trading days have passed."""
import json
import os
import tempfile
import threading

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "predictions.json")


class BacktestTracker:
    def __init__(self, storage_path=DEFAULT_PATH, limit=5000):
        self.path = os.path.abspath(storage_path)
        self.limit = limit
        self.lock = threading.Lock()
        try:
            with open(self.path, encoding="utf-8") as f:
                loaded = json.load(f)
            if not isinstance(loaded, list) or not all(isinstance(r, dict) for r in loaded):
                raise ValueError("Invalid predictions history format")
            self.history = loaded
        except FileNotFoundError:
            self.history = []
        except (OSError, ValueError):
            try:
                os.replace(self.path, self.path + ".corrupt")  # keep it for inspection
            except OSError:
                pass
            self.history = []

    def _save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.history, f)
            os.replace(tmp, self.path)
        except Exception:
            if os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
            raise

    def update(self, ticker, closes_by_date, forecasts):
        """Grade matured forecasts, store new ones, return this ticker's record.

        closes_by_date: completed days only, oldest first, {"YYYY-MM-DD": close}.
        """
        dates = list(closes_by_date)
        with self.lock:
            for row in self.history:
                if row.get("ticker") != ticker or row.get("actual") is not None or row.get("asOf") not in closes_by_date:
                    continue
                target = dates.index(row["asOf"]) + row["bars"]
                if target < len(dates):
                    row["actual"] = closes_by_date[dates[target]]

            seen = {(r.get("ticker"), r.get("asOf"), r.get("bars")) for r in self.history}
            for f in forecasts:
                if f["asOf"] in closes_by_date and (ticker, f["asOf"], f["bars"]) not in seen:
                    self.history.append({"ticker": ticker, "actual": None, **f})
            self.history = self.history[-self.limit:]
            self._save()
            return self.stats(ticker)

    def stats(self, ticker):
        done = [r for r in self.history if r.get("ticker") == ticker and r.get("actual") is not None]
        if not done:
            return {"graded": 0, "rangeCoverage": None, "avgError": None}
        inside = sum(r["low"] <= r["actual"] <= r["high"] for r in done)
        error = sum(abs(r["expected"] / r["actual"] - 1) for r in done)
        return {
            "graded": len(done),
            "rangeCoverage": round(100 * inside / len(done), 1),
            "avgError": round(100 * error / len(done), 2),
        }
