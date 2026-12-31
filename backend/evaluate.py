"""Check forecast quality on real history: python evaluate.py AAPL BTC-USD"""
import sys
from modules.forecaster import forecast
from modules.stock_data import StockDataManager

for ticker in sys.argv[1:] or ["BTC-USD", "AAPL"]:
    df = StockDataManager().fetch_data(ticker)
    if df is None:
        print(ticker, "no data")
        continue
    df = df[df["Close"].notna() & (df["Close"] > 0)]
    closes = df["Close"].astype(float).to_numpy()
    opens = df["Open"].astype(float).to_numpy() if "Open" in df else None
    highs = df["High"].astype(float).to_numpy() if "High" in df else None
    lows = df["Low"].astype(float).to_numpy() if "Low" in df else None
    trades_weekends = any(d.weekday() >= 5 for d in df.index[-30:])
    spans = (1, 7, 30) if trades_weekends else (1, 5, 21)
    for bars in spans:
        bt = forecast(closes, bars, opens=opens, highs=highs, lows=lows)["backtest"]
        print(ticker, f"{bars} rows ahead", bt)
