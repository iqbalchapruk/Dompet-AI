"""Endpoint publik: GET /api/health (tanpa autentikasi)."""

from fastapi import APIRouter

from ..database import get_schema_version
from ..services.llm_config import get_effective_llm_config

router = APIRouter()


@router.get("/health", summary="Status server, versi skema, dan konfigurasi LLM")
def health():
    cfg = get_effective_llm_config()
    return {
        "status": "ok",
        "db_schema_version": get_schema_version(),
        "llm": {
            "configured": cfg.configured,
            "model": cfg.llm_model,
            "vision_model": cfg.vision_model,
            "base_url_set": bool(cfg.base_url),
            "source": cfg.source,
        },
    }
