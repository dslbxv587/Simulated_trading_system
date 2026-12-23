"""Keep the last validated SPY closes in SQLite, so reruns work offline."""

import sqlite3
from contextlib import closing

import pandas as pd


def load_closes(path, timezone):
    """Return the saved closes, oldest first, or None if nothing is saved."""
    if not path.exists():
        return None
    with closing(sqlite3.connect(path)) as database:
        rows = database.execute(
            "SELECT session, close FROM closes ORDER BY session"
        ).fetchall()
    index = pd.DatetimeIndex([session for session, _ in rows]).tz_localize(timezone)
    return pd.Series([close for _, close in rows], index=index, dtype=float)


def save_closes(closes, path):
    """Replace the whole series: a dividend changes every earlier adjusted close."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [(f"{date:%Y-%m-%d}", float(close)) for date, close in closes.items()]
    with closing(sqlite3.connect(path)) as database, database:
        database.execute(
            "CREATE TABLE IF NOT EXISTS closes (session TEXT PRIMARY KEY, close REAL NOT NULL)"
        )
        database.execute("DELETE FROM closes")
        database.executemany("INSERT INTO closes VALUES (?, ?)", rows)
