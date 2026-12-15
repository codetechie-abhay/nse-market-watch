import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from app.config import DATA_DIR

DB_PATH = DATA_DIR / "market_cache.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS avg_volumes (
                instrument_key TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                avg_1w_volume REAL NOT NULL,
                avg_2w_volume REAL NOT NULL,
                sample_days_1w INTEGER NOT NULL,
                sample_days_2w INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def get_cached_avg_volumes(instrument_keys: list[str], trade_date: str) -> dict[str, dict]:
    if not instrument_keys:
        return {}
    result: dict[str, dict] = {}
    with _connect() as conn:
        # Query in chunks to stay well below SQLite's parameter limit
        for i in range(0, len(instrument_keys), 400):
            chunk = instrument_keys[i : i + 400]
            placeholders = ",".join("?" for _ in chunk)
            rows = conn.execute(
                f"""
                SELECT instrument_key, symbol, trade_date, avg_1w_volume, avg_2w_volume,
                       sample_days_1w, sample_days_2w, updated_at
                FROM avg_volumes
                WHERE trade_date = ? AND instrument_key IN ({placeholders})
                """,
                [trade_date, *chunk],
            ).fetchall()
            for r in rows:
                result[r["instrument_key"]] = dict(r)
    return result


def upsert_avg_volumes(records: list[dict]) -> None:
    if not records:
        return
    now_iso = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.executemany(
            """
            INSERT INTO avg_volumes (
                instrument_key, symbol, trade_date,
                avg_1w_volume, avg_2w_volume,
                sample_days_1w, sample_days_2w, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(instrument_key) DO UPDATE SET
                symbol = excluded.symbol,
                trade_date = excluded.trade_date,
                avg_1w_volume = excluded.avg_1w_volume,
                avg_2w_volume = excluded.avg_2w_volume,
                sample_days_1w = excluded.sample_days_1w,
                sample_days_2w = excluded.sample_days_2w,
                updated_at = excluded.updated_at
            """,
            [
                (
                    rec["instrument_key"],
                    rec["symbol"],
                    rec["trade_date"],
                    rec["avg_1w_volume"],
                    rec["avg_2w_volume"],
                    rec["sample_days_1w"],
                    rec["sample_days_2w"],
                    now_iso,
                )
                for rec in records
            ],
        )
        conn.commit()
