"""
API Key authentication, rate limiting and usage tracking.
Uses SQLite for simple, file-based persistence.
"""

import os
import sqlite3
import secrets
from datetime import datetime
from typing import Optional
from contextlib import contextmanager
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

DB_PATH = os.getenv("API_DB_PATH", "api_keys.db")
API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)

# Tier limits (requests per month)
TIER_LIMITS = {
    "free": 50,
    "basic": 500,
    "pro": 2000,
}


@contextmanager
def get_db():
    """Get database connection as context manager."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                key TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                tier TEXT NOT NULL DEFAULT 'free',
                requests_this_month INTEGER DEFAULT 0,
                month_reset TEXT,
                created_at TEXT NOT NULL,
                last_used TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS usage_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                api_key TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                response_time_ms INTEGER
            )
        """)
        conn.commit()
        yield conn
    finally:
        conn.close()


def create_api_key(email: str, tier: str = "free") -> dict:
    """Create a new API key for the given email."""
    with get_db() as conn:
        key = "cvr_" + secrets.token_urlsafe(32)
        now = datetime.utcnow().isoformat()
        month = datetime.utcnow().strftime("%Y-%m")

        conn.execute(
            "INSERT INTO api_keys (key, email, tier, requests_this_month, month_reset, created_at) VALUES (?, ?, ?, 0, ?, ?)",
            (key, email, tier, month, now),
        )
        conn.commit()

    return {
        "api_key": key,
        "email": email,
        "tier": tier,
        "requests_remaining": TIER_LIMITS.get(tier, 50),
    }


def validate_api_key(api_key: str = Security(API_KEY_HEADER)) -> dict:
    """Validate API key and check rate limits. Returns key info."""
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key. Include X-API-Key header.")

    with get_db() as conn:
        row = conn.execute("SELECT * FROM api_keys WHERE key = ?", (api_key,)).fetchone()

        if not row:
            raise HTTPException(status_code=401, detail="Invalid API key.")

        # Check month reset
        current_month = datetime.utcnow().strftime("%Y-%m")
        if row["month_reset"] != current_month:
            conn.execute(
                "UPDATE api_keys SET requests_this_month = 0, month_reset = ? WHERE key = ?",
                (current_month, api_key),
            )
            conn.commit()
            requests_used = 0
        else:
            requests_used = row["requests_this_month"]

        # Check rate limit
        limit = TIER_LIMITS.get(row["tier"], 50)
        if requests_used >= limit:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded. {row['tier']} tier allows {limit} requests/month. "
                       f"Upgrade at https://cvr-ai.streamlit.app/api",
            )

        # Increment usage
        conn.execute(
            "UPDATE api_keys SET requests_this_month = requests_this_month + 1, last_used = ? WHERE key = ?",
            (datetime.utcnow().isoformat(), api_key),
        )
        conn.commit()

        info = {
            "key": api_key,
            "email": row["email"],
            "tier": row["tier"],
            "requests_used": requests_used + 1,
            "requests_remaining": limit - requests_used - 1,
            "limit": limit,
        }
    return info


def log_usage(api_key: str, endpoint: str, response_time_ms: int = 0):
    """Log API usage."""
    with get_db() as conn:
        conn.execute(
            "INSERT INTO usage_log (api_key, endpoint, timestamp, response_time_ms) VALUES (?, ?, ?, ?)",
            (api_key, endpoint, datetime.utcnow().isoformat(), response_time_ms),
        )
        conn.commit()


def get_usage_stats(api_key: str) -> dict:
    """Get usage statistics for an API key."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM api_keys WHERE key = ?", (api_key,)).fetchone()
        if not row:
            return {}

        limit = TIER_LIMITS.get(row["tier"], 50)
        logs = conn.execute(
            "SELECT endpoint, COUNT(*) as count FROM usage_log WHERE api_key = ? GROUP BY endpoint",
            (api_key,),
        ).fetchall()

        return {
            "tier": row["tier"],
            "requests_this_month": row["requests_this_month"],
            "limit": limit,
            "remaining": max(0, limit - row["requests_this_month"]),
            "usage_pct": round(row["requests_this_month"] / limit * 100, 1) if limit > 0 else 0,
            "endpoints": {r["endpoint"]: r["count"] for r in logs},
            "created_at": row["created_at"],
            "last_used": row["last_used"],
        }
