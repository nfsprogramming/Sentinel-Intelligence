from fastapi import FastAPI, HTTPException, Depends, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from collections import defaultdict
import hmac
import logging
import sys
import os
import threading
import time

# Ensure modules are in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from modules.fusion import FusionEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sentinel.api")

# Disable interactive API docs in production unless explicitly enabled
is_prod = os.getenv("ENVIRONMENT", "development").lower() == "production"
app = FastAPI(
    title="Sentinel Intelligence API",
    version="4.0.1",
    docs_url=None if is_prod else "/docs",
    redoc_url=None if is_prod else "/redoc",
    openapi_url=None if is_prod else "/openapi.json",
)

# Restrict CORS to explicit allowed origins
raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


# Optional API key authentication (enforced when SENTINEL_API_KEY is set)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str = Depends(api_key_header)):
    expected_key = os.getenv("SENTINEL_API_KEY")
    if not expected_key:
        if is_prod:
            logger.error("SENTINEL_API_KEY is not configured in production")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Service authentication not configured",
            )
        return
    if not api_key or not hmac.compare_digest(api_key, expected_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )


# Simple in-memory sliding-window rate limiter per client IP
RATE_LIMIT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "20"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
_rate_limit_store: dict[str, list[float]] = defaultdict(list)
_rate_limit_lock = threading.Lock()


def rate_limit(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    with _rate_limit_lock:
        timestamps = [t for t in _rate_limit_store[client_ip] if t > cutoff]
        if len(timestamps) >= RATE_LIMIT_MAX_REQUESTS:
            _rate_limit_store[client_ip] = timestamps
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again later.",
            )
        timestamps.append(now)
        _rate_limit_store[client_ip] = timestamps


# Global Engine Instance (Loads models once) and lock for thread-safe state updates
logger.info("Initializing Fusion Engine...")
engine = FusionEngine()
engine_lock = threading.Lock()
logger.info("Fusion Engine Ready.")


class PredictionRequest(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=15, pattern=r"^[A-Z0-9.\-^=]+$")
    name: str = Field(..., min_length=1, max_length=100)


@app.get("/")
def health_check():
    return {"status": "active", "system": "Sentinel Cortex v4.0"}


@app.post("/predict", dependencies=[Depends(verify_api_key), Depends(rate_limit)])
def predict_stock(request: PredictionRequest):
    try:
        logger.info("Analyzing ticker %s", request.ticker)
        with engine_lock:
            result = engine.run_analysis(request.ticker)

        if not result:
            raise HTTPException(status_code=404, detail="Analysis failed or returned no data")

        result["ticker"] = request.ticker
        result["name"] = request.name
        return result
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unhandled error during prediction for %s", request.ticker)
        raise HTTPException(status_code=500, detail="Internal server error")


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
