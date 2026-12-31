"""Run: python test_forecaster.py (no network needed)."""
import os
import tempfile
import numpy as np
from modules.backtest_tracker import BacktestTracker
from modules.forecaster import forecast


def series(n=900, seed=0, momentum=0.0, start=100.0, vol=0.02):
    rng, r = np.random.default_rng(seed), np.zeros(n)
    for i in range(1, n):
        r[i] = momentum * r[i - 1] + rng.normal(0, vol)
    return start * np.exp(np.cumsum(r))


random = [forecast(series(seed=s), 7) for s in range(20)]
coverage = np.mean([f["backtest"]["rangeCoverage"] for f in random])
used = sum(f["usesModel"] for f in random)
print(f"random data: range coverage {coverage:.1f}%, model switched on {used}/20")
assert 70 < coverage < 90 and used <= 5

trending = [forecast(series(seed=s, momentum=0.4), 1) for s in range(10)]
on = sum(f["usesModel"] for f in trending)
print(f"data with a momentum pattern: model switched on {on}/10")
assert on >= 7

reverting = [forecast(series(seed=s, momentum=-0.3), 1) for s in range(10)]
on_rev = sum(f["usesModel"] for f in reverting)
print(f"data with a mean-reversion pattern: model switched on {on_rev}/10")
assert on_rev >= 7

# OHLC path including malformed bars must fall back cleanly
c = series(seed=42)
o = c * 0.998
h = np.maximum(o, c) * 1.005
l = np.minimum(o, c) * 0.995
h[10] = l[10] - 1.0  # invalid bar
o[20] = np.nan
ohlc_res = forecast(c, 5, opens=o, highs=h, lows=l)
assert 0 < ohlc_res["low"] < ohlc_res["expected"] < ohlc_res["high"]

cheap = forecast(series(start=0.17, vol=0.01), 7)
assert 0 < cheap["low"] < cheap["expected"] < cheap["high"]
assert abs(cheap["probUp"] + cheap["probDown"] + cheap["probFlat"] - 100) < 0.2

try:
    forecast(series(50), 1)
    raise AssertionError("short history accepted")
except ValueError:
    pass

try:
    forecast(series(200), 0)
    raise AssertionError("bars=0 accepted")
except ValueError:
    pass

path = os.path.join(tempfile.mkdtemp(), "p.json")
t = BacktestTracker(path)
row = {"asOf": "2026-01-01", "bars": 1, "expected": 10, "low": 9, "high": 11}
t.update("A", {"2026-01-01": 10}, [row])
t.update("A", {"2026-01-01": 10}, [row])
assert len(t.history) == 1
assert t.update("B", {"2026-01-01": 5, "2026-01-02": 50}, [])["graded"] == 0
assert BacktestTracker(path).update("A", {"2026-01-01": 10, "2026-01-02": 10.5}, [])["graded"] == 1
print("ALL TESTS PASSED")
