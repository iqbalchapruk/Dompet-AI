"""Tes endpoint Vision OCR struk (mock LLM) — validasi MIME, ukuran, empty file, needs_review, error LLM."""

import json

from app.routers import receipt as receipt_mod
from app.services.llm_parser import LLMParserService, LLMProviderError
from conftest import client


def _set_canned(monkeypatch, canned: str, capture: dict | None = None) -> None:
    def _mock(system_prompt, user_prompt, image_b64=None, mime_type="image/png"):
        if capture is not None:
            capture["mime_type"] = mime_type
            capture["has_image"] = bool(image_b64)
        return canned

    monkeypatch.setattr(receipt_mod, "parser_service", LLMParserService(llm_call=_mock))


RECEIPT_TX = json.dumps(
    {
        "transactions": [
            {
                "kind": "expense",
                "amount": 125000,
                "category": "Belanja",
                "wallet": "GoPay",
                "merchant": "Indomaret",
                "confidence": 0.95,
            }
        ],
        "reply": "Terdeteksi 1 transaksi struk.",
    }
)

_FAKE_IMG = b"\xff\xd8\xff\xe0" + b"\x00" * 100


def test_receipt_parse_normal_forwards_mime_and_saves_attachment_name(monkeypatch):
    captured: dict = {}
    _set_canned(monkeypatch, RECEIPT_TX, capture=captured)
    with client() as c:
        r = c.post(
            "/api/receipt/parse",
            files={"file": ("struk.jpg", _FAKE_IMG, "image/jpeg")},
        )
        assert r.status_code == 200, r.text
        assert captured["has_image"] is True
        assert captured["mime_type"] == "image/jpeg"

        body = r.json()
        assert body["user_message"]["source"] == "receipt"
        assert body["user_message"]["content"] == "struk.jpg"
        assert body["user_message"]["attachment_name"] == "struk.jpg"
        assert len(body["transactions"]) == 1
        tx = body["transactions"][0]
        assert tx["needs_review"] == 1  # hasil OCR selalu perlu review
        assert tx["source"] == "receipt"
        assert tx["chat_message_id"] == body["assistant_message"]["id"]
        assert body["reply"] == "Terdeteksi 1 transaksi struk."

        saved = c.get("/api/transactions").json()
        assert any(t["id"] == tx["id"] and t["needs_review"] == 1 for t in saved)


def test_receipt_mime_rejected(monkeypatch):
    _set_canned(monkeypatch, RECEIPT_TX)
    with client() as c:
        r = c.post(
            "/api/receipt/parse",
            files={"file": ("bukan_gambar.txt", b"hello", "text/plain")},
        )
        assert r.status_code == 415, r.text


def test_receipt_empty_file_400(monkeypatch):
    _set_canned(monkeypatch, RECEIPT_TX)
    with client() as c:
        r = c.post(
            "/api/receipt/parse",
            files={"file": ("kosong.png", b"", "image/png")},
        )
        assert r.status_code == 400, r.text


def test_receipt_size_exceeded_413(monkeypatch):
    _set_canned(monkeypatch, RECEIPT_TX)
    monkeypatch.setattr(receipt_mod, "get_max_receipt_size_mb", lambda: 0)
    with client() as c:
        r = c.post(
            "/api/receipt/parse",
            files={"file": ("besar.png", _FAKE_IMG, "image/png")},
        )
        assert r.status_code == 413, r.text


def test_receipt_provider_error_502(monkeypatch):
    def _fail(*_a, **_kw):
        raise LLMProviderError("Gagal menghubungi layanan LLM: TimeoutError")

    monkeypatch.setattr(receipt_mod, "parser_service", LLMParserService(llm_call=_fail))
    with client() as c:
        r = c.post(
            "/api/receipt/parse",
            files={"file": ("struk.webp", _FAKE_IMG, "image/webp")},
        )
        assert r.status_code == 502, r.text


def test_receipt_missing_file_422(monkeypatch):
    _set_canned(monkeypatch, RECEIPT_TX)
    with client() as c:
        r = c.post("/api/receipt/parse", files={})
        assert r.status_code == 422, r.text
