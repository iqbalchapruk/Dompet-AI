"""Integrasi AI — Vision OCR struk (Tahap 2). Tanpa penyimpanan gambar ke disk."""

import base64
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..config import get_app_timezone, get_max_receipt_size_mb
from ..database import get_connection
from ..schemas import ReceiptParseResponse
from ..services.llm_parser import (
    LLMNotConfiguredError,
    LLMParserService,
    LLMProviderError,
    now_parts,
    save_parsed_exchange,
)

router = APIRouter()

# Instansi service; tes mengganti atribut ini dengan mock (tanpa API key nyata).
parser_service: LLMParserService = LLMParserService()

_ALLOWED_MIME = frozenset({"image/jpeg", "image/png", "image/webp"})

_RECEIPT_USER_PROMPT = (
    "Ambil semua detail transaksi dari gambar struk/bukti pembayaran ini. "
    'Jawab HANYA JSON sesuai skema: {"transactions":[...], "reply":"..."}.'
)


@router.post("/parse", response_model=ReceiptParseResponse, summary="OCR struk → transaksi")
async def receipt_parse(file: Annotated[UploadFile, File()]):
    content_type = (file.content_type or "").lower().strip()
    if content_type not in _ALLOWED_MIME:
        raise HTTPException(
            status_code=415,
            detail="Tipe file tidak didukung (izinkan: image/jpeg, image/png, image/webp)",
        )

    max_mb = get_max_receipt_size_mb()
    max_bytes = max_mb * 1024 * 1024
    # Baca terbatas ke memori (max_bytes + 1) — JANGAN simpan ke disk.
    data = await file.read(max_bytes + 1)
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="File gambar kosong")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Ukuran file melebihi batas {max_mb} MB",
        )

    image_b64 = base64.b64encode(data).decode("ascii")
    filename = (file.filename or "struk").strip() or "struk"
    tz = get_app_timezone()
    now_date, now_time = now_parts(tz)

    # 1) Baca data referensi & susun prompt dalam koneksi readonly singkat.
    with get_connection(readonly=True) as conn:
        ref = LLMParserService.reference_data(conn)
        system_prompt = LLMParserService.build_system_prompt(ref, tz, now_date, now_time)

    # 2) Panggil Vision LLM DI LUAR transaksi DB dengan MIME type asli.
    try:
        llm_raw = parser_service.call_llm(
            system_prompt, _RECEIPT_USER_PROMPT, image_b64, content_type
        )
    except LLMNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    parsed = parser_service.parse_output(llm_raw, now_date, ref)

    # Hasil OCR struk selalu perlu review manual.
    for tx in parsed["transactions"]:
        tx["needs_review"] = 1

    # 3) Simpan chat_messages (dengan attachment_name) + transactions secara atomik.
    with get_connection() as conn:
        return save_parsed_exchange(
            conn,
            source="receipt",
            user_content=filename,
            raw_input=filename,
            parsed=parsed,
            attachment_name=filename,
        )
