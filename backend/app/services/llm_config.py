"""Resolver konfigurasi LLM runtime (prioritas: tabel SQLite `settings` -> `.env`).

Menyimpan pengaturan LLM (base_url, api_key, llm_model, vision_model) di tabel
`settings` yang sudah ada sehingga user bisa mengganti provider/URL/key langsung
dari aplikasi tanpa edit `.env` atau restart container.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from ..config import (
    get_llm_model,
    get_openai_api_key,
    get_openai_base_url,
    get_vision_model,
)
from ..database import get_connection

_SETTING_KEYS = (
    "llm_base_url",
    "llm_api_key",
    "llm_model",
    "vision_model",
)
_PLACEHOLDER_KEYS = frozenset({"your_api_key_here"})


@dataclass(frozen=True)
class EffectiveLLMConfig:
    base_url: str
    api_key: str
    llm_model: str
    vision_model: str
    source: str  # "db" | "env" | "none"
    has_db_overrides: bool

    @property
    def configured(self) -> bool:
        return bool(self.api_key) and self.api_key not in _PLACEHOLDER_KEYS


def mask_api_key(key: str) -> str | None:
    """Masking aman untuk ditampilkan di UI — jangan pernah kirim raw key ke klien."""
    clean = (key or "").strip()
    if not clean or clean in _PLACEHOLDER_KEYS:
        return None
    if len(clean) <= 8:
        return "****"
    return f"{clean[:4]}...{clean[-4:]}"


def _read_db_overrides(conn: sqlite3.Connection) -> dict[str, str]:
    placeholders = ",".join("?" for _ in _SETTING_KEYS)
    rows = conn.execute(
        f"SELECT key, value FROM settings WHERE key IN ({placeholders})",
        _SETTING_KEYS,
    ).fetchall()
    return {row["key"]: (row["value"] or "").strip() for row in rows}


def get_effective_llm_config() -> EffectiveLLMConfig:
    overrides: dict[str, str] = {}
    try:
        with get_connection(readonly=True) as conn:
            overrides = _read_db_overrides(conn)
    except sqlite3.Error:
        # Bila DB belum terinisialisasi (mis. tes awal), fallback aman ke .env.
        overrides = {}

    db_base_url = overrides.get("llm_base_url", "")
    db_api_key = overrides.get("llm_api_key", "")
    db_llm_model = overrides.get("llm_model", "")
    db_vision_model = overrides.get("vision_model", "")

    has_db_overrides = any((db_base_url, db_api_key, db_llm_model, db_vision_model))

    base_url = db_base_url or get_openai_base_url()
    api_key = db_api_key or get_openai_api_key()
    llm_model = db_llm_model or get_llm_model()
    vision_model = db_vision_model or get_vision_model()

    if db_api_key and db_api_key not in _PLACEHOLDER_KEYS:
        source = "db"
    elif api_key and api_key not in _PLACEHOLDER_KEYS:
        source = "env"
    else:
        source = "none"

    return EffectiveLLMConfig(
        base_url=base_url,
        api_key=api_key,
        llm_model=llm_model,
        vision_model=vision_model,
        source=source,
        has_db_overrides=has_db_overrides,
    )


def save_llm_overrides(
    conn: sqlite3.Connection,
    *,
    base_url: str | None = None,
    api_key: str | None = None,
    llm_model: str | None = None,
    vision_model: str | None = None,
    clear_api_key: bool = False,
) -> None:
    """Simpan override LLM ke tabel `settings` dalam transaksi caller."""

    def _upsert(key: str, value: str) -> None:
        conn.execute(
            """INSERT INTO settings (key, value) VALUES (?, ?)
               ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')""",
            (key, value),
        )

    def _delete(key: str) -> None:
        conn.execute("DELETE FROM settings WHERE key = ?", (key,))

    if base_url is not None:
        clean = base_url.strip().rstrip("/")
        if clean:
            _upsert("llm_base_url", clean)
        else:
            _delete("llm_base_url")

    if clear_api_key:
        _delete("llm_api_key")
    elif api_key is not None and api_key.strip():
        _upsert("llm_api_key", api_key.strip())

    if llm_model is not None:
        clean = llm_model.strip()
        if clean:
            _upsert("llm_model", clean)
        else:
            _delete("llm_model")

    if vision_model is not None:
        clean = vision_model.strip()
        if clean:
            _upsert("vision_model", clean)
        else:
            _delete("vision_model")


def reset_llm_overrides(conn: sqlite3.Connection) -> None:
    """Hapus semua override LLM dari DB sehingga kembali memakai nilai `.env`."""
    placeholders = ",".join("?" for _ in _SETTING_KEYS)
    conn.execute(
        f"DELETE FROM settings WHERE key IN ({placeholders})",
        _SETTING_KEYS,
    )
