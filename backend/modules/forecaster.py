"""Price forecasting: likely ranges first, direction only when it proves itself.

Ranges combine intraday OHLC variance (when available) with a mean-reverting
volatility term structure. Direction tilts use heavily regularized ridge
regression and/or shrunk historical drift, switched on only when they beat the
"no change" baseline in strict walk-forward testing.
"""
import numpy as np

MIN_HISTORY = 150
TEST_POINTS = 500
QUANTILE_WINDOW = 1250
LOW_Q, HIGH_Q = 0.10, 0.90  # 80% range
MIN_INDEPENDENT_PERIODS = 6


def _ewma(values, lam):
    out = np.empty(len(values))
    init = float(np.mean(values[1:min(31, len(values))])) if len(values) > 2 else (float(values[0]) if len(values) else 1e-8)
    out[0] = max(init, 1e-10)
    for i in range(1, len(values)):
        out[i] = lam * out[i - 1] + (1.0 - lam) * values[i]
    return np.maximum(out, 1e-10)


def _daily_variance(closes, r, opens=None, highs=None, lows=None):
    """Blend overnight+Garman-Klass intraday variance with close-to-close when valid."""
    cc = r ** 2
    if opens is None or highs is None or lows is None:
        return cc
    o = np.asarray(opens, dtype=float)
    h = np.asarray(highs, dtype=float)
    l = np.asarray(lows, dtype=float)
    if not (len(o) == len(h) == len(l) == len(closes)):
        return cc
    ok = (
        np.isfinite(o) & np.isfinite(h) & np.isfinite(l)
        & (o > 0) & (l > 0) & (h >= l)
        & (h >= np.minimum(o, closes)) & (l <= np.maximum(o, closes))
    )
    if not np.any(ok):
        return cc
    safe_l = np.where(ok, l, 1.0)
    safe_o = np.where(ok, o, closes)
    log_hl = np.where(ok, np.log(np.maximum(h / safe_l, 1.0)), 0.0)
    log_co = np.where(ok, np.log(closes / safe_o), 0.0)
    log_oc = np.zeros(len(closes))
    pair_ok = ok[1:] & ok[:-1]
    log_oc[1:] = np.where(
        pair_ok,
        np.log(np.where(pair_ok, o[1:], 1.0) / np.where(pair_ok, closes[:-1], 1.0)),
        0.0,
    )
    gk = np.maximum(0.5 * log_hl ** 2 - (2.0 * np.log(2.0) - 1.0) * log_co ** 2, 0.0)
    return np.where(ok, 0.5 * (log_oc ** 2 + gk) + 0.5 * cc, cc)


def _features(logp, r, vol_fast):
    n = len(logp)
    X = np.zeros((n, 5))
    X[:, 0] = r / vol_fast
    X[5:, 1] = (logp[5:] - logp[:-5]) / (vol_fast[5:] * 5.0 ** 0.5)
    X[20:, 2] = (logp[20:] - logp[:-20]) / (vol_fast[20:] * 20.0 ** 0.5)
    cs = np.cumsum(np.r_[0.0, logp])
    for col, k in ((3, 20), (4, 50)):
        ma = (cs[k + 1:] - cs[1:-k]) / k
        X[k:, col] = (logp[k:] - ma) / (vol_fast[k:] * k ** 0.5)
    return np.clip(np.nan_to_num(X), -5.0, 5.0)


def _fit_candidates(Xk, yk, x, penalty=250.0, drift_shrink=0.5):
    """Return (pattern_pred, drift_pred) from strictly past rows."""
    yt = np.clip(yk, -4.0, 4.0)
    mu = Xk.mean(axis=0)
    sd = Xk.std(axis=0)
    sd = np.where(sd < 1e-8, 1.0, sd)
    Xs = (Xk - mu) / sd
    xs = (x - mu) / sd
    A = np.column_stack([np.ones(len(Xs)), Xs])
    reg = penalty * np.eye(A.shape[1])
    reg[0, 0] = 1e6  # keep ridge focused on price patterns, separate from drift
    w = np.linalg.solve(A.T @ A + reg, A.T @ yt)
    pattern = float(np.r_[1.0, xs] @ w)
    drift = float(drift_shrink * np.median(yk))
    return pattern, drift


def forecast(closes, bars, opens=None, highs=None, lows=None):
    """Forecast `bars` rows ahead. `closes` (and optional OHLC) is oldest-first."""
    if bars < 1:
        raise ValueError(f"bars must be >= 1, got {bars}")
    p_raw = np.asarray(closes, dtype=float)
    mask = np.isfinite(p_raw) & (p_raw > 0)
    p = p_raw[mask]
    if len(p) < MIN_HISTORY:
        raise ValueError(f"Need at least {MIN_HISTORY} closing prices, got {len(p)}")

    def align(arr):
        if arr is None:
            return None
        a = np.asarray(arr, dtype=float)
        return a[mask] if len(a) == len(p_raw) else None

    o, h, l = align(opens), align(highs), align(lows)
    logp = np.log(p)
    r = np.diff(logp, prepend=logp[0])
    r2 = _daily_variance(p, r, o, h, l)

    # Mean-reverting volatility term structure: fast reacts to shocks, slow anchors longer spans.
    var_fast = _ewma(r2, 0.94)
    var_slow = _ewma(r2, 0.990)
    phi = 0.93
    w_ts = 0.85 if bars <= 1 else (1.0 - phi ** bars) / (bars * (1.0 - phi))
    vol = np.sqrt(np.maximum(w_ts * var_fast + (1.0 - w_ts) * var_slow, 1e-10))
    vol_fast = np.sqrt(var_fast)

    X = _features(logp, r, vol_fast)
    n = len(p)
    scale = vol * (bars ** 0.5)
    z = np.full(n, np.nan)
    z[:n - bars] = (logp[bars:] - logp[:-bars]) / scale[:n - bars]

    def known(t):
        """Rows whose outcome was already known at time t."""
        return slice(max(50, t - bars - QUANTILE_WINDOW), t - bars + 1)

    def quantiles(t):
        past = z[known(t)]
        past = past - np.median(past)
        return past, np.quantile(past, [LOW_Q, HIGH_Q])

    start = max(50 + bars + 100, n - bars - TEST_POINTS)
    rows = []
    for t in range(start, n - bars):
        s = known(t)
        pat, dr = _fit_candidates(X[s], z[s], X[t])
        _, (lo, hi) = quantiles(t)
        rows.append((pat, dr, z[t], scale[t], lo <= z[t] <= hi))

    # First half picks the candidate and weight; second half grades it out-of-sample.
    mode, weight = "none", 0.0
    report = {"tested": 0, "modelType": "none"}
    if len(rows) >= 60:
        half = len(rows) // 2
        pick, grade = rows[:half], rows[half:]
        indep_grade = max(1, len(grade) // bars)

        def error(part, pred_fn):
            return float(np.mean([abs(np.expm1((a - pred_fn(pat, dr)) * s)) for pat, dr, a, s, _ in part]))

        def make_fn(m, w):
            if m == "pattern":
                return lambda pat, dr: w * pat
            if m == "drift":
                return lambda pat, dr: w * dr
            if m == "both":
                return lambda pat, dr: w * (pat + dr)
            return lambda pat, dr: 0.0

        nc_pick = error(pick, make_fn("none", 0.0))
        candidates = []
        for w in (0.25, 0.5, 1.0):
            for m in ("pattern", "drift", "both"):
                candidates.append((m, w, error(pick, make_fn(m, w))))
        best_m, best_w, best_err = min(candidates, key=lambda c: c[2])
        min_ratio = 0.999 if best_m == "drift" else 0.99
        if best_err < min_ratio * nc_pick and indep_grade >= MIN_INDEPENDENT_PERIODS:
            mode, weight = best_m, best_w

        pred_fn = make_fn(mode, weight)
        nc_grade = error(grade, make_fn("none", 0.0))
        model_grade = error(grade, pred_fn)
        # Switch off anything that fails its own out-of-sample exam.
        if mode != "none" and model_grade >= nc_grade:
            mode, weight = "none", 0.0
            pred_fn = make_fn("none", 0.0)
            model_grade = nc_grade

        hits = [np.sign(pred_fn(pat, dr)) == np.sign(a) for pat, dr, a, _, _ in grade if pred_fn(pat, dr) != 0]
        report = {
            "tested": len(grade),
            "independentPeriods": indep_grade,
            "modelError": round(100 * model_grade, 2),
            "noChangeError": round(100 * nc_grade, 2),
            "rangeCoverage": round(100 * float(np.mean([c for *_, c in grade])), 1),
            "directionHitRate": round(100 * float(np.mean(hits)), 1) if (mode != "none" and hits) else None,
            "modelType": mode,
        }

    t = n - 1
    past, (lo, hi) = quantiles(t)
    if mode != "none":
        pat, dr = _fit_candidates(X[known(t)], z[known(t)], X[t])
        tilt = weight * (pat if mode == "pattern" else dr if mode == "drift" else (pat + dr))
    else:
        tilt = 0.0
    moves = past + tilt
    up = float(np.mean(moves > 0.25))
    down = float(np.mean(moves < -0.25))
    price = lambda q: float(p[-1] * np.exp((q + tilt) * scale[t]))

    return {
        "expected": price(0.0),
        "low": price(lo),
        "high": price(hi),
        "probUp": round(100 * up, 1),
        "probDown": round(100 * down, 1),
        "probFlat": round(100 * (1 - up - down), 1),
        "usesModel": mode != "none",
        "dailyVolatility": float(vol[-1]),
        "backtest": report,
    }
