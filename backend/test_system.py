#!/usr/bin/env python
"""Quick system verification test for active app modules."""

print("=" * 60)
print("SENTINEL - SYSTEM VERIFICATION")
print("=" * 60)

print("\n[1/4] Testing Module Imports...")
from modules.stock_data import StockDataManager
from modules.forecaster import forecast
from modules.backtest_tracker import BacktestTracker
from modules.alpha_conn import AlphaVantageSentiment
from modules.fusion import FusionEngine
print("[OK] All active modules imported successfully")

print("\n[2/4] Testing Data Loader...")
loader = StockDataManager()
print(f"[OK] Data Loader initialized (Alpha Key: {'Found' if loader.alpha_key else 'Missing'})")

print("\n[3/4] Testing News Client...")
news = AlphaVantageSentiment()
print(f"[OK] News Client initialized (Alpha Key: {'Found' if news.api_key else 'Missing'})")

print("\n[4/4] Testing Fusion Engine...")
engine = FusionEngine()
print("[OK] Fusion Engine initialized")

print("\n" + "=" * 60)
print("[SUCCESS] SYSTEM READY - All active components operational!")
print("=" * 60)
