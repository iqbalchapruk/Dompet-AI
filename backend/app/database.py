"""Koneksi SQLite sesuai SPEC §3:

Setiap koneksi tulis wajib:
  PRAGMA foreign_keys = ON;
  PRAGMA journal_mode = WAL;
  PRAGMA busy_timeout = 5000;

Koneksi read-only (`readonly=True`) tidak menjalankan PRAGMA journal_mode = WAL
dan tidak memanggil commit() agar aman terhadap file DB non-WAL.
Init skema (idempotent) di startup via init_db().
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .config import resolve_db_path

READ_PRAGMAS = (
    "PRAGMA foreign_keys = ON;",
    "PRAGMA busy_timeout = 5000;",
)

WRITE_PRAGMAS = (
    "PRAGMA foreign_keys = ON;",
    "PRAGMA journal_mode = WAL;",
    "PRAGMA busy_timeout = 5000;",
)


@contextmanager
def get_connection(readonly: bool = False):
    path = resolve_db_path().resolve()
    if not readonly:
        path.parent.mkdir(parents=True, exist_ok=True)
    mode = "ro" if readonly else "rwc"
    uri = f"{path.as_uri()}?mode={mode}"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        pragmas = READ_PRAGMAS if readonly else WRITE_PRAGMAS
        for pragma in pragmas:
            conn.execute(pragma)
        yield conn
        if not readonly:
            conn.commit()
    except Exception:
        if not readonly:
            conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Jalankan schema.sql lalu seed.sql (keduanya idempotent)."""
    base = Path(__file__).resolve().parent.parent  # backend/
    with get_connection() as conn:
        conn.executescript((base / "schema.sql").read_text(encoding="utf-8"))
        conn.executescript((base / "seed.sql").read_text(encoding="utf-8"))


def get_schema_version() -> str | None:
    with get_connection(readonly=True) as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = 'schema_version'"
        ).fetchone()
        return row["value"] if row else None
