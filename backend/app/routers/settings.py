"""Endpoint pengaturan runtime LLM (terproteksi APP_ACCESS_TOKEN).

Memungkinkan user mengganti OPENAI_BASE_URL, OPENAI_API_KEY, LLM_MODEL, dan
VISION_MODEL langsung dari aplikasi tanpa edit `.env` atau restart container.
Raw API key TIDAK pernah dikembalikan oleh endpoint GET/PUT.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from fastapi import APIRouter

from ..config import get_llm_timeout_seconds
from ..database import get_connection
from ..schemas import (
    LLMSettingsOut,
    LLMSettingsUpdate,
    LLMTestRequest,
    LLMTestResponse,
)
from ..services.llm_config import (
    get_effective_llm_config,
    mask_api_key,
    reset_llm_overrides,
    save_llm_overrides,
)

router = APIRouter()


def _default_probe(base_url: str, api_key: str, model: str, timeout: float) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url=base_url or None, timeout=timeout)
    resp = client.chat.completions.create(
        model=model,
        temperature=0,
        max_tokens=16,
        messages=[{"role": "user", "content": "Balas OK"}],
    )
    return (resp.choices[0].message.content or "").strip()


# Injectable agar tes tidak membutuhkan API key nyata.
probe_fn: Callable[[str, str, str, float], str] = _default_probe


def _to_out() -> LLMSettingsOut:
    cfg = get_effective_llm_config()
    return LLMSettingsOut(
        base_url=cfg.base_url,
        llm_model=cfg.llm_model,
        vision_model=cfg.vision_model,
        has_api_key=cfg.configured,
        api_key_masked=mask_api_key(cfg.api_key),
        source=cfg.source,  # type: ignore[arg-type]
        has_db_overrides=cfg.has_db_overrides,
    )


@router.get("/llm", response_model=LLMSettingsOut, summary="Lihat konfigurasi LLM aktif (key dimask)")
def get_llm_settings():
    return _to_out()


@router.put("/llm", response_model=LLMSettingsOut, summary="Simpan konfigurasi LLM ke database")
def update_llm_settings(payload: LLMSettingsUpdate):
    with get_connection() as conn:
        save_llm_overrides(
            conn,
            base_url=payload.base_url,
            api_key=payload.api_key,
            llm_model=payload.llm_model,
            vision_model=payload.vision_model,
            clear_api_key=payload.clear_api_key,
        )
    return _to_out()


@router.delete("/llm", response_model=LLMSettingsOut, summary="Reset konfigurasi LLM kembali ke .env")
def reset_llm_settings():
    with get_connection() as conn:
        reset_llm_overrides(conn)
    return _to_out()


@router.post("/llm/test", response_model=LLMTestResponse, summary="Tes koneksi ke provider LLM")
def test_llm_settings(payload: LLMTestRequest | None = None):
    cfg = get_effective_llm_config()
    base_url = (payload.base_url if payload and payload.base_url else cfg.base_url).strip()
    api_key = (
        payload.api_key.strip()
        if payload and payload.api_key and payload.api_key.strip()
        else cfg.api_key
    )
    model = (payload.llm_model if payload and payload.llm_model else cfg.llm_model).strip()

    if not api_key or api_key == "your_api_key_here":
        return LLMTestResponse(
            ok=False,
            model=model,
            base_url=base_url,
            latency_ms=0,
            error="API key belum diisi.",
        )

    started = time.perf_counter()
    try:
        reply = probe_fn(base_url, api_key, model, min(get_llm_timeout_seconds(), 20.0))
        latency_ms = int((time.perf_counter() - started) * 1000)
        return LLMTestResponse(
            ok=True,
            model=model,
            base_url=base_url,
            latency_ms=latency_ms,
            reply=reply or "OK",
        )
    except Exception as exc:  # noqa: BLE001 - laporkan semua error provider/timeout ke UI tes koneksi
        latency_ms = int((time.perf_counter() - started) * 1000)
        status_code = getattr(exc, "status_code", None)
        err_label = exc.__class__.__name__
        detail = f"{err_label} (HTTP {status_code})" if status_code else err_label
        return LLMTestResponse(
            ok=False,
            model=model,
            base_url=base_url,
            latency_ms=latency_ms,
            error=detail,
        )
