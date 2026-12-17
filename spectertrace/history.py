"""SQLite lookup history — every run (ok or error) is recorded for review."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from spectertrace.config import RESULTS_DIR

_SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    kind    TEXT NOT NULL,
    target  TEXT NOT NULL,
    status  TEXT NOT NULL,
    summary TEXT,
    payload TEXT
);
CREATE INDEX IF NOT EXISTS idx_history_kind ON history(kind);
CREATE INDEX IF NOT EXISTS idx_history_target ON history(target);
"""


class History:
    """Append-only lookup log backed by a SQLite database.

    ``record()`` never raises: a broken database must not take the tool down.
    """

    def __init__(self, db_path: str | Path | None = None, enabled: bool = True):
        self.db_path = Path(db_path) if db_path is not None else RESULTS_DIR / "history.db"
        self.enabled = enabled

    # --- internals -----------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.executescript(_SCHEMA)
        return conn

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict:
        payload = None
        raw = row["payload"]
        if raw:
            try:
                payload = json.loads(raw)
            except ValueError:
                payload = None
        return {
            "id": row["id"],
            "ts": row["ts"],
            "kind": row["kind"],
            "target": row["target"],
            "status": row["status"],
            "summary": row["summary"] or "",
            "payload": payload,
        }

    # --- write ---------------------------------------------------------

    def record(
        self,
        *,
        kind: str,
        target: str,
        status: str,
        summary: str = "",
        payload: Any = None,
    ) -> bool:
        if not self.enabled:
            return False
        try:
            ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
            blob = json.dumps(payload, ensure_ascii=False, default=str) if payload is not None else None
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO history (ts, kind, target, status, summary, payload)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (ts, kind, str(target), status, summary, blob),
                )
            return True
        except (sqlite3.Error, OSError, ValueError):
            return False

    # --- read ----------------------------------------------------------

    def recent(self, limit: int = 10, kind: str | None = None) -> list[dict]:
        if not self.db_path.is_file():
            return []
        try:
            with self._connect() as conn:
                if kind:
                    rows = conn.execute(
                        "SELECT * FROM history WHERE kind = ? ORDER BY id DESC LIMIT ?",
                        (kind, limit),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,)
                    ).fetchall()
            return [self._row_to_dict(row) for row in rows]
        except (sqlite3.Error, OSError):
            return []

    def search(self, term: str, limit: int = 20) -> list[dict]:
        if not self.db_path.is_file() or not term.strip():
            return []
        try:
            needle = f"%{term.strip()}%"
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM history WHERE target LIKE ? OR payload LIKE ?"
                    " ORDER BY id DESC LIMIT ?",
                    (needle, needle, limit),
                ).fetchall()
            return [self._row_to_dict(row) for row in rows]
        except (sqlite3.Error, OSError):
            return []

    def count(self) -> int:
        if not self.db_path.is_file():
            return 0
        try:
            with self._connect() as conn:
                row = conn.execute("SELECT COUNT(*) AS n FROM history").fetchone()
            return int(row["n"]) if row else 0
        except (sqlite3.Error, OSError):
            return 0

    def clear(self) -> int:
        if not self.db_path.is_file():
            return 0
        try:
            with self._connect() as conn:
                cursor = conn.execute("DELETE FROM history")
            return cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0
        except (sqlite3.Error, OSError):
            return 0


def make_history(opts: Any) -> History:
    """Build a History from an argparse namespace (uses --output / --no-history)."""
    db_path = Path(getattr(opts, "output", str(RESULTS_DIR))) / "history.db"
    enabled = not getattr(opts, "no_history", False)
    return History(db_path, enabled=enabled)
