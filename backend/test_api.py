"""Unit tests for API validation, auth, rate limiting, and fusion cache.

Run: python test_api.py (no network or httpx required).
"""
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
from fastapi import HTTPException
from pydantic import ValidationError

import main
from modules.fusion import FusionEngine


def _req(host="127.0.0.1", headers=None):
    return SimpleNamespace(client=SimpleNamespace(host=host), headers=headers or {})


class ApiTests(unittest.TestCase):
    def setUp(self):
        main._rate_limit_store.clear()

    def test_bad_ticker_rejected(self):
        for bad in ("", "bad/ticker", "TOOLONGTICKERNAME", "aapl"):
            with self.assertRaises(ValidationError):
                main.PredictionRequest(ticker=bad, name="Test")

    def test_valid_ticker_accepted(self):
        req = main.PredictionRequest(ticker="^NSEI", name="Nifty 50")
        self.assertEqual(req.ticker, "^NSEI")

    def test_wrong_api_key_rejected(self):
        with patch.dict(os.environ, {"SENTINEL_API_KEY": "secret-key"}):
            with self.assertRaises(HTTPException) as ctx:
                main.verify_api_key("wrong-key")
            self.assertEqual(ctx.exception.status_code, 401)
            with self.assertRaises(HTTPException) as ctx:
                main.verify_api_key(None)
            self.assertEqual(ctx.exception.status_code, 401)
            main.verify_api_key("secret-key")  # should not raise

    def test_short_history_returns_404(self):
        with patch.object(main.engine, "run_analysis", return_value=None):
            with self.assertRaises(HTTPException) as ctx:
                main.predict_stock(main.PredictionRequest(ticker="SHORT", name="Short"))
            self.assertEqual(ctx.exception.status_code, 404)

    def test_rate_limit_per_forwarded_ip_only_when_trusted(self):
        with patch.object(main, "RATE_LIMIT_MAX_REQUESTS", 2):
            with patch.object(main, "TRUST_PROXY_HEADERS", False):
                main.rate_limit(_req(headers={"x-forwarded-for": "1.1.1.1"}))
                main.rate_limit(_req(headers={"x-forwarded-for": "2.2.2.2"}))
                with self.assertRaises(HTTPException) as ctx:
                    main.rate_limit(_req(headers={"x-forwarded-for": "3.3.3.3"}))
                self.assertEqual(ctx.exception.status_code, 429)

            main._rate_limit_store.clear()
            with patch.object(main, "TRUST_PROXY_HEADERS", True):
                main.rate_limit(_req(headers={"x-forwarded-for": "1.1.1.1"}))
                main.rate_limit(_req(headers={"x-forwarded-for": "1.1.1.1"}))
                with self.assertRaises(HTTPException):
                    main.rate_limit(_req(headers={"x-forwarded-for": "1.1.1.1"}))
                # Distinct forwarded visitor is not blocked.
                main.rate_limit(_req(headers={"x-forwarded-for": "2.2.2.2"}))

    def test_fusion_short_history_and_cache(self):
        path = os.path.join(tempfile.mkdtemp(), "p.json")
        engine = FusionEngine(backtest_file=path)
        short_df = pd.DataFrame(
            {"Close": [100.0 + i for i in range(50)]},
            index=pd.date_range("2025-01-01", periods=50),
        )
        with patch.object(engine.data_loader, "fetch_data", return_value=short_df):
            self.assertIsNone(engine.run_analysis("SHORT"))

        dates = pd.date_range("2024-01-01", periods=220)
        closes = [100.0 * (1.001 ** i) for i in range(220)]
        good_df = pd.DataFrame(
            {"Open": closes, "High": [c * 1.01 for c in closes], "Low": [c * 0.99 for c in closes], "Close": closes},
            index=dates,
        )
        with patch.object(engine.data_loader, "fetch_data", return_value=good_df) as fetch:
            r1 = engine.run_analysis("TEST")
            r2 = engine.run_analysis("TEST")
            self.assertIsNotNone(r1)
            self.assertEqual(r1, r2)
            self.assertEqual(fetch.call_count, 1)

    def test_quotes_validation_and_response(self):
        with self.assertRaises(HTTPException) as ctx:
            main.get_live_quotes(main.QuotesRequest(tickers=["bad/ticker"]))
        self.assertEqual(ctx.exception.status_code, 422)

        sample = {"BTC-USD": {"price": 50000.0, "previousClose": 49000.0, "asOf": "2026-12-31", "updatedAt": "2026-12-31T00:00:00+00:00"}}
        with patch.object(main.engine.data_loader, "fetch_live_quotes", return_value=sample):
            resp = main.get_live_quotes(main.QuotesRequest(tickers=["btc-usd"]))
            self.assertEqual(resp["quotes"]["BTC-USD"]["price"], 50000.0)
            self.assertIn("serverTime", resp)


if __name__ == "__main__":
    unittest.main(verbosity=2)
