"""Tes integritas koneksi SQLite: rollback atomik dan readonly pada DB non-WAL."""

import sqlite3

import pytest
from app.database import get_connection, init_db


def test_get_connection_rolls_back_on_exception():
    with pytest.raises(RuntimeError, match="simulasi gagal"), get_connection() as conn:
        conn.execute("INSERT INTO wallets (name) VALUES ('GhostWallet')")
        raise RuntimeError("simulasi gagal")

    with get_connection(readonly=True) as conn:
        row = conn.execute(
            "SELECT name FROM wallets WHERE name = 'GhostWallet'"
        ).fetchone()
        assert row is None


def test_get_connection_readonly_on_non_wal_db(tmp_path, monkeypatch):
    db_file = tmp_path / "nonwal copy.db"  # termasuk spasi untuk uji URI escaping
    raw = sqlite3.connect(db_file)
    raw.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    raw.execute("INSERT INTO settings (key, value) VALUES ('schema_version', '2')")
    raw.commit()
    raw.close()

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    with get_connection(readonly=True) as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = 'schema_version'"
        ).fetchone()
        assert row["value"] == "2"


def test_init_db_idempotent_on_new_file(tmp_path, monkeypatch):
    db_file = tmp_path / "fresh.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    init_db()
    init_db()
    with get_connection(readonly=True) as conn:
        count_wallets = conn.execute("SELECT COUNT(*) FROM wallets").fetchone()[0]
        count_cats = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
    assert count_wallets == 5
    assert count_cats == 9
