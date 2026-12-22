"""Tes unit untuk LLMParserService (tanpa HTTP / tanpa API key)."""

import json

from app.services.llm_parser import (
    LLMParserService,
    _coerce_amount,
    _extract_json_object,
)

REF = {
    "expense_cats": {"makan & minum": 1, "ngopi": 2, "lainnya": 6},
    "income_cats": {"gaji": 7, "bonus": 8, "lainnya": 9},
    "wallets": {"mandiri": 11, "gopay": 12},
    "expense_labels": ["Makan & Minum", "Ngopi", "Lainnya"],
    "income_labels": ["Gaji", "Bonus", "Lainnya"],
    "wallet_labels": ["Mandiri", "GoPay"],
    "fallback_expense": 6,
    "fallback_income": 9,
}


def _service(canned: str) -> LLMParserService:
    return LLMParserService(llm_call=lambda s, u, img=None: canned)


# -- _extract_json_object --------------------------------------------------- #
def test_extract_plain():
    assert _extract_json_object('{"a": 1}') == {"a": 1}


def test_extract_fenced():
    raw = '```json\n{"transactions": []}\n```'
    assert _extract_json_object(raw) == {"transactions": []}


def test_extract_prose_around_fence():
    raw = 'Hasil parsing:\n```json\n{"transactions": [], "reply": "ok"}\n```\nSelesai.'
    assert _extract_json_object(raw) == {"transactions": [], "reply": "ok"}


def test_extract_with_prose():
    raw = 'Sudah, hasilnya:\n{"transactions": [], "reply": "ok"}\nselesai.'
    assert _extract_json_object(raw) == {"transactions": [], "reply": "ok"}


def test_extract_non_dict_returns_none():
    assert _extract_json_object('[{"amount": 1000}]') is None
    assert _extract_json_object('"hanya string"') is None
    assert _extract_json_object("123") is None


def test_extract_garbage_returns_none():
    assert _extract_json_object("bukan json sama sekali") is None
    assert _extract_json_object("```json\n{broken") is None
    assert _extract_json_object("") is None


# -- _coerce_amount --------------------------------------------------------- #
def test_coerce_amount_variants():
    assert _coerce_amount(50000) == 50000
    assert _coerce_amount("50000") == 50000
    assert _coerce_amount("50000.00") == 50000
    assert _coerce_amount("50.000,00") == 50000
    assert _coerce_amount("50,000.00") == 50000
    assert _coerce_amount("Rp 50.000") == 50000
    assert _coerce_amount(50000.0) == 50000
    assert _coerce_amount(50000.6) == 50001


def test_coerce_amount_invalid():
    assert _coerce_amount("abc") is None
    assert _coerce_amount("0") is None
    assert _coerce_amount(-5) is None
    assert _coerce_amount("-50000") is None
    assert _coerce_amount("Rp -50.000") is None
    assert _coerce_amount(float("nan")) is None
    assert _coerce_amount(float("inf")) is None
    assert _coerce_amount(None) is None
    assert _coerce_amount(True) is None


# -- build_system_prompt ---------------------------------------------------- #
def test_build_system_prompt_preserves_display_names():
    prompt = LLMParserService.build_system_prompt(REF, "Asia/Jakarta", "2026-12-22", "10:00")
    assert "Mandiri, GoPay" in prompt
    assert "Makan & Minum" in prompt
    assert "2026-12-22" in prompt


# -- normalisasi (parse_output/_normalize_one) ------------------------------ #
def _normalize(item: dict):
    svc = LLMParserService(llm_call=lambda *a: "{}")
    return svc._normalize_one(item, "2025-01-15", REF)


def test_normalize_expense_known_category_and_wallet():
    row = _normalize(
        {
            "kind": "expense",
            "amount": "50000.00",
            "category": "Makan & Minum",
            "wallet": "Mandiri",
            "confidence": 0.9,
        }
    )
    assert row["category_id"] == 1
    assert row["wallet_id"] == 11
    assert row["needs_review"] == 0
    assert row["amount"] == 50000


def test_normalize_invalid_calendar_date_falls_back_to_today():
    row = _normalize({"kind": "expense", "amount": 20000, "tx_date": "2026-02-31", "category": "Ngopi", "wallet": "Mandiri"})
    assert row["tx_date"] == "2025-01-15"


def test_normalize_expense_unknown_category_falls_back_lainnya():
    row = _normalize({"kind": "expense", "amount": 20000, "category": "Kuliner"})
    assert row["category_id"] == 6  # "Lainnya" expense
    assert row["needs_review"] == 1


def test_normalize_expense_wallet_null_needs_review():
    row = _normalize({"kind": "expense", "amount": 10000, "category": "Ngopi"})
    assert row["category_id"] == 2
    assert row["wallet_id"] is None
    assert row["needs_review"] == 1  # dompet tak disebut → perlu review


def test_normalize_expense_unknown_wallet_needs_review():
    row = _normalize(
        {"kind": "expense", "amount": 10000, "category": "Ngopi", "wallet": "Dompet X"}
    )
    assert row["wallet_id"] is None
    assert row["needs_review"] == 1


def test_normalize_transfer_valid():
    row = _normalize(
        {
            "kind": "transfer",
            "amount": 100000,
            "wallet": "Mandiri",
            "target_wallet": "GoPay",
            "confidence": 0.8,
        }
    )
    assert row["wallet_id"] == 11
    assert row["target_wallet_id"] == 12
    assert row["category_id"] is None
    assert row["needs_review"] == 0


def test_normalize_transfer_missing_target_rejected():
    svc = _service("{}")
    raw = json.dumps({"transactions": [{"kind": "transfer", "amount": 5000, "wallet": "Mandiri"}], "reply": ""})
    out = svc.parse_output(raw, "2025-01-15", REF)
    assert out["transactions"] == []
    assert "transfer" in out["reply"].lower()


def test_normalize_transfer_same_wallet_rejected():
    svc = _service("{}")
    raw = json.dumps({
        "transactions": [{"kind": "transfer", "amount": 5000, "wallet": "Mandiri", "target_wallet": "Mandiri"}],
        "reply": "",
    })
    out = svc.parse_output(raw, "2025-01-15", REF)
    assert out["transactions"] == []
    assert "sama" in out["reply"].lower()


def test_normalize_low_confidence_needs_review():
    row = _normalize(
        {
            "kind": "income",
            "amount": 1000000,
            "category": "Gaji",
            "wallet": "Mandiri",
            "confidence": 0.2,
        }
    )
    assert row["needs_review"] == 1


def test_normalize_invalid_amount_dropped():
    assert _normalize({"kind": "expense", "amount": "lima puluh ribu"}) is None
    assert _normalize({"kind": "expense", "amount": "-50000"}) is None


def test_parse_output_malformed_json_honest_reply():
    svc = _service("```json\n{broken json")
    out = svc.parse_output("```json\n{broken json", "2025-01-15", REF)
    assert out["transactions"] == []
    assert "belum bisa saya pahami" in out["reply"].lower()
    assert "sudah saya simpan" not in out["reply"].lower()


def test_parse_output_non_dict_json_honest_reply():
    svc = _service("[1, 2, 3]")
    out = svc.parse_output("[1, 2, 3]", "2025-01-15", REF)
    assert out["transactions"] == []
    assert "belum bisa saya pahami" in out["reply"].lower()


def test_parse_output_non_transaction_reply():
    canned = json.dumps({"transactions": [], "reply": "Siap, tak ada transaksi."})
    svc = _service(canned)
    out = svc.parse_output(canned, "2025-01-15", REF)
    assert out["transactions"] == []
    assert out["reply"] == "Siap, tak ada transaksi."
