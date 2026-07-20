import sqlite3
import os
import json
import time

DB_PATH = "backend/data/library.db"


def _get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS library (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doi TEXT UNIQUE,
            title TEXT,
            metadata_json TEXT,
            added_at REAL
        )
    """)
    return conn


def add_reference(doi: str, title: str, metadata: dict):
    conn = _get_conn()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO library (doi, title, metadata_json, added_at) VALUES (?, ?, ?, ?)",
            (doi, title, json.dumps(metadata), time.time())
        )
        conn.commit()
    finally:
        conn.close()


def list_references():
    conn = _get_conn()
    rows = conn.execute(
        "SELECT id, doi, title, metadata_json FROM library ORDER BY title"
    ).fetchall()
    conn.close()
    return [{"id": r[0], "doi": r[1], "title": r[2], "metadata": json.loads(r[3])} for r in rows]


def remove_reference(ref_id: int):
    conn = _get_conn()
    conn.execute("DELETE FROM library WHERE id = ?", (ref_id,))
    conn.commit()
    conn.close()