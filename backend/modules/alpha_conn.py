"""News sentiment from Alpha Vantage, averaged over all returned articles."""
import logging
import os
import re
import threading
import time

import requests
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger("sentinel.news")
UNAVAILABLE = {"available": False, "label": "Unavailable", "score": None, "articles": 0, "headline": None}
CACHE_SECONDS = 3600
CACHE_LIMIT = 200
_TICKER_RE = re.compile(r"^[A-Z0-9.\-^=]{1,15}$")


class AlphaVantageSentiment:
    def __init__(self):
        self.api_key = os.getenv("ALPHA_VANTAGE_KEY")
        self.cache = {}
        self._lock = threading.Lock()

    def get_sentiment(self, ticker):
        clean = ticker.strip().upper()
        if not self.api_key or clean.startswith("^") or not _TICKER_RE.match(clean):
            return UNAVAILABLE
        now = time.monotonic()
        with self._lock:
            cached = self.cache.get(clean)
            if cached and now - cached[0] < CACHE_SECONDS:
                return cached[1]
        symbol = f"CRYPTO:{clean[:-4]}" if clean.endswith("-USD") else clean
        try:
            response = requests.get(
                "https://www.alphavantage.co/query",
                params={"function": "NEWS_SENTIMENT", "tickers": symbol, "apikey": self.api_key,
                        "sort": "LATEST", "limit": 50},
                timeout=10,
            )
            response.raise_for_status()
            feed = response.json().get("feed")
            if not isinstance(feed, list) or not feed:
                return UNAVAILABLE
            scores = []
            for article in feed:
                if not isinstance(article, dict):
                    continue
                for item in article.get("ticker_sentiment", []):
                    if isinstance(item, dict) and item.get("ticker") == symbol:
                        scores.append(float(item["ticker_sentiment_score"]))
            if not scores:
                return UNAVAILABLE
            score = sum(scores) / len(scores)
            label = "Bullish" if score >= 0.15 else "Bearish" if score <= -0.15 else "Neutral"
            headline = feed[0].get("title") if isinstance(feed[0], dict) else None
            result = {"available": True, "label": label, "score": round(score, 3),
                      "articles": len(scores), "headline": headline}
            now = time.monotonic()
            with self._lock:
                if len(self.cache) >= CACHE_LIMIT:
                    expired = [k for k, v in self.cache.items() if now - v[0] >= CACHE_SECONDS]
                    for k in expired:
                        del self.cache[k]
                    if len(self.cache) >= CACHE_LIMIT:
                        self.cache.clear()
                self.cache[clean] = (now, result)
            return result
        except Exception as e:  # the message can contain the API key, so log only the type
            logger.warning("News request failed: %s", type(e).__name__)
            return UNAVAILABLE
