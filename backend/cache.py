import sqlite3
import time
import hashlib
import os

DB_PATH = "backend/data/cache.db"
CACHE_TTL_SECONDS = 7 * 24 * 60 * 60  # 7 days


def _get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS cache (
            cache_key TEXT PRIMARY KEY,
            module TEXT,
            topic TEXT,
            result TEXT,
            created_at REAL
        )
    """)
    return conn


def _make_key(module: str, topic: str) -> str:
    normalized = topic.strip().lower()
    return hashlib.sha256(f"{module}:{normalized}".encode()).hexdigest()


def get_cached(module: str, topic: str):
    conn = _get_conn()
    key = _make_key(module, topic)
    row = conn.execute(
        "SELECT result, created_at FROM cache WHERE cache_key = ?", (key,)
    ).fetchone()
    conn.close()
    if not row:
        return None
    result, created_at = row
    if time.time() - created_at > CACHE_TTL_SECONDS:
        return None
    return result


def set_cached(module: str, topic: str, result: str):
    conn = _get_conn()
    key = _make_key(module, topic)
    conn.execute(
        "INSERT OR REPLACE INTO cache (cache_key, module, topic, result, created_at) VALUES (?, ?, ?, ?, ?)",
        (key, module, topic.strip(), result, time.time())
    )
    conn.commit()
    conn.close()