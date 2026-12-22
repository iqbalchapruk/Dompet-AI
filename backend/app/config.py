"""Konfigurasi lingkungan (load dari .env via python-dotenv).

Seluruh getter membaca os.getenv(...) secara lazy pada setiap pemanggilan
agar tes (monkeypatch.setenv) selalu mendapat nilai terbaru tanpa reload modul.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - fallback untuk environment minimal
    load_dotenv = None

ROOT = Path(__file__).resolve().parents[1]  # backend/
if load_dotenv is not None:
    load_dotenv(ROOT / ".env", override=False)

_PLACEHOLDER_API_KEYS = frozenset({"your_api_key_here"})


def get_db_url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///./data/money_tracker.db")


def resolve_db_path() -> Path:
    db_url = get_db_url()
    db_path = db_url.removeprefix("sqlite:///")
    p = Path(db_path)
    if not p.is_absolute():
        return ROOT / p
    return p


def get_app_access_token() -> str:
    return os.getenv("APP_ACCESS_TOKEN", "")


def get_cors_origins() -> list[str]:
    return [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]


def get_app_timezone() -> str:
    return os.getenv("APP_TIMEZONE", "Asia/Jakarta")


def get_llm_model() -> str:
    return os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")


def get_vision_model() -> str:
    return os.getenv("VISION_MODEL", "gemini-3.5-flash-lite")


def get_openai_api_key() -> str:
    return os.getenv("OPENAI_API_KEY", "").strip()


def is_llm_configured() -> bool:
    key = get_openai_api_key()
    return bool(key) and key not in _PLACEHOLDER_API_KEYS


def get_openai_base_url() -> str:
    return os.getenv(
        "OPENAI_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    ).strip()


def get_max_receipt_size_mb() -> int:
    return int(os.getenv("MAX_RECEIPT_SIZE_MB", "5"))


def get_llm_timeout_seconds() -> float:
    return float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))


# Konstanta kompatibilitas (modul internal wajib memakai getter lazy di atas)
DB_URL = get_db_url()
APP_ACCESS_TOKEN = get_app_access_token()
CORS_ORIGINS = get_cors_origins()
APP_TIMEZONE = get_app_timezone()
LLM_MODEL = get_llm_model()
VISION_MODEL = get_vision_model()
OPENAI_API_KEY = get_openai_api_key()
OPENAI_BASE_URL = get_openai_base_url()
MAX_RECEIPT_SIZE_MB = get_max_receipt_size_mb()
LLM_TIMEOUT_SECONDS = get_llm_timeout_seconds()
