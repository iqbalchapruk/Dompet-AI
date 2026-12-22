"""Konfigurasi tes: satu DB SQLite sementara per sesi pytest, direset tiap tes."""

import atexit
import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

# Set DATABASE_URL sebelum app diimpor agar pakai file sementara.
with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as _tmp:
    _TMP_PATH = Path(_tmp.name)
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_PATH}"
os.environ.setdefault("APP_ACCESS_TOKEN", "")


def _cleanup_tmp_db() -> None:
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{_TMP_PATH}{suffix}")
        try:
            candidate.unlink(missing_ok=True)
        except OSError:
            pass


atexit.register(_cleanup_tmp_db)

import pytest
from app.database import get_connection, init_db
from app.main import app

init_db()  # pastikan skema + seed awal siap


@pytest.fixture(autouse=True)
def _reset_db():
    """Hapus seluruh data lalu seed ulang agar tiap tes mulai dari state bersih."""
    with get_connection() as conn:
        conn.executescript(
            "DELETE FROM transactions;"
            "DELETE FROM chat_messages;"
            "DELETE FROM categories;"
            "DELETE FROM wallets;"
            "DELETE FROM settings;"
        )
    init_db()
    yield


def client() -> TestClient:
    return TestClient(app)
