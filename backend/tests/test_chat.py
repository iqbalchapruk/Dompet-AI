"""Tes endpoint chat (mock LLM, tanpa API key) — skenario normal, multi, transfer,
transfer invalid, wallet null, JSON rusak, non-transaksi, error LLM, & cursor pagination."""

import json

from app.routers import chat as chat_router
from app.services.llm_parser import (
    LLMNotConfiguredError,
    LLMParserService,
    LLMProviderError,
)
from conftest import client


def _set_canned(monkeypatch, canned: str) -> None:
    monkeypatch.setattr(
        chat_router,
        "parser_service",
        LLMParserService(llm_call=lambda s, u, img=None: canned),
    )


def _id_maps(c):
    cats = {x["name"].lower(): x["id"] for x in c.get("/api/categories").json()}
    wal = {x["name"].lower(): x["id"] for x in c.get("/api/wallets").json()}
    return cats, wal


NORMAL = json.dumps(
    {
        "transactions": [
            {
                "kind": "expense",
                "amount": 50000,
                "tx_date": "2026-12-20",
                "category": "Makan & Minum",
                "wallet": "Mandiri",
                "merchant": "Warung",
                "confidence": 0.9,
            }
        ],
        "reply": "Disimpan: 1 transaksi Rp 50.000 dari Mandiri.",
    }
)

MULTI = json.dumps(
    {
        "transactions": [
            {"kind": "expense", "amount": 50000, "category": "Ngopi", "wallet": "GoPay", "confidence": 0.9},
            {"kind": "income", "amount": 5000000, "category": "Gaji", "wallet": "Mandiri", "confidence": 0.9},
        ],
        "reply": "Disimpan: 2 transaksi.",
    }
)

TRANSFER = json.dumps(
    {
        "transactions": [
            {
                "kind": "transfer",
                "amount": 100000,
                "wallet": "Mandiri",
                "target_wallet": "GoPay",
                "confidence": 0.8,
            }
        ],
        "reply": "Transfer Mandiri -> GoPay.",
    }
)

WALLET_NULL = json.dumps(
    {
        "transactions": [
            {"kind": "expense", "amount": 20000, "category": "Ngopi", "wallet": None, "confidence": 0.9}
        ],
        "reply": "Disimpan tanpa dompet.",
    }
)


def test_chat_parse_normal(monkeypatch):
    _set_canned(monkeypatch, NORMAL)
    with client() as c:
        cats, wal = _id_maps(c)
        r = c.post("/api/chat/parse", json={"message": "beli makan 50 ribu pakai mandiri"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["user_message"]["content"] == "beli makan 50 ribu pakai mandiri"
        assert body["user_message"]["role"] == "user"
        assert body["assistant_message"]["role"] == "assistant"
        assert (
            body["assistant_message"]["content"]
            == body["reply"]
            == "Disimpan: 1 transaksi Rp 50.000 dari Mandiri."
        )
        assert len(body["transactions"]) == 1
        tx = body["transactions"][0]
        assert tx["kind"] == "expense"
        assert tx["amount"] == 50000
        assert tx["category_id"] == cats["makan & minum"]
        assert tx["wallet_id"] == wal["mandiri"]
        assert tx["needs_review"] == 0
        assert tx["chat_message_id"] == body["assistant_message"]["id"]
        saved = [t for t in c.get("/api/transactions").json() if t["id"] == tx["id"]]
        assert saved and saved[0]["source"] == "chat"


def test_chat_parse_multi(monkeypatch):
    _set_canned(monkeypatch, MULTI)
    with client() as c:
        r = c.post(
            "/api/chat/parse", json={"message": "beli kopi dan gaji masuk", "source": "voice"}
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body["transactions"]) == 2
        assert body["user_message"]["source"] == "voice"
        assert body["assistant_message"]["source"] == "voice"


def test_chat_parse_transfer(monkeypatch):
    _set_canned(monkeypatch, TRANSFER)
    with client() as c:
        _, wal = _id_maps(c)
        r = c.post("/api/chat/parse", json={"message": "transfer mandiri ke gopay 100rb"})
        assert r.status_code == 200, r.text
        tx = r.json()["transactions"][0]
        assert tx["kind"] == "transfer"
        assert tx["wallet_id"] == wal["mandiri"]
        assert tx["target_wallet_id"] == wal["gopay"]
        assert tx["category_id"] is None
        assert tx["needs_review"] == 0


def test_chat_parse_invalid_transfer_does_not_crash_500(monkeypatch):
    bad_transfer = json.dumps(
        {
            "transactions": [
                {"kind": "transfer", "amount": 50000, "wallet": "Mandiri", "target_wallet": None},
                {"kind": "transfer", "amount": 50000, "wallet": "Mandiri", "target_wallet": "Mandiri"},
            ],
            "reply": "",
        }
    )
    _set_canned(monkeypatch, bad_transfer)
    with client() as c:
        r = c.post("/api/chat/parse", json={"message": "transfer 50rb dari mandiri"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["transactions"] == []
        assert "transfer" in body["reply"].lower()
        assert c.get("/api/transactions").json() == []


def test_chat_parse_wallet_null_sets_review(monkeypatch):
    _set_canned(monkeypatch, WALLET_NULL)
    with client() as c:
        r = c.post("/api/chat/parse", json={"message": "beli kopi 20rb"})
        assert r.status_code == 200, r.text
        tx = r.json()["transactions"][0]
        assert tx["wallet_id"] is None
        assert tx["needs_review"] == 1


def test_chat_parse_malformed_json_returns_honest_reply(monkeypatch):
    _set_canned(monkeypatch, "```json\n{ini bukan json yang valid")
    with client() as c:
        r = c.post("/api/chat/parse", json={"message": "makan 10rb"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["transactions"] == []
        assert "belum bisa saya pahami" in body["reply"].lower()
        assert "sudah saya simpan" not in body["reply"].lower()
        msgs = c.get("/api/chat/messages").json()
        assert len(msgs) == 2


def test_chat_parse_non_transaction(monkeypatch):
    _set_canned(monkeypatch, json.dumps({"transactions": [], "reply": "Siap, tak ada transaksi."}))
    with client() as c:
        r = c.post("/api/chat/parse", json={"message": "terima kasih"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["transactions"] == []
        assert body["reply"] == "Siap, tak ada transaksi."


def test_chat_parse_llm_errors_return_503_and_502(monkeypatch):
    def _unconfigured(*_a, **_kw):
        raise LLMNotConfiguredError("LLM belum dikonfigurasi")

    monkeypatch.setattr(chat_router, "parser_service", LLMParserService(llm_call=_unconfigured))
    with client() as c:
        assert c.post("/api/chat/parse", json={"message": "kopi 10rb"}).status_code == 503

    def _provider_err(*_a, **_kw):
        raise LLMProviderError("Gagal menghubungi layanan LLM: TimeoutError")

    monkeypatch.setattr(chat_router, "parser_service", LLMParserService(llm_call=_provider_err))
    with client() as c:
        assert c.post("/api/chat/parse", json={"message": "kopi 10rb"}).status_code == 502


def test_chat_messages_history_filters_cursor_and_linked_transactions(monkeypatch):
    _set_canned(monkeypatch, NORMAL)
    with client() as c:
        r1 = c.post("/api/chat/parse", json={"message": "beli makan"}).json()
        r2 = c.post("/api/chat/parse", json={"message": "beli makan lagi", "source": "voice"}).json()

        all_msgs = c.get("/api/chat/messages").json()
        assert len(all_msgs) == 4
        # Pesan assistant memiliki transaksi terkait
        asst1 = next(m for m in all_msgs if m["id"] == r1["assistant_message"]["id"])
        assert len(asst1["transactions"]) == 1
        assert asst1["transactions"][0]["amount"] == 50000

        # Filter source valid & invalid
        voice = c.get("/api/chat/messages?source=voice").json()
        assert len(voice) == 2 and all(m["source"] == "voice" for m in voice)
        assert c.get("/api/chat/messages?source=invalid").status_code == 422

        # Cursor before_id
        older = c.get(f"/api/chat/messages?before_id={r2['user_message']['id']}").json()
        assert all(m["id"] < r2["user_message"]["id"] for m in older)
        assert len(older) == 2


def test_chat_parse_missing_or_blank_message_422():
    with client() as c:
        assert c.post("/api/chat/parse", json={"message": ""}).status_code == 422
        assert c.post("/api/chat/parse", json={"message": "   "}).status_code == 422
        assert c.post("/api/chat/parse", json={}).status_code == 422


def test_chat_parse_bad_source_422():
    with client() as c:
        assert c.post("/api/chat/parse", json={"message": "x", "source": "receipt"}).status_code == 422


def test_chat_messages_limit_validation():
    with client() as c:
        assert c.get("/api/chat/messages?limit=0").status_code == 422
        assert c.get("/api/chat/messages?limit=1000").status_code == 422
        assert c.get("/api/chat/messages?limit=50").status_code == 200


def test_chat_clear_and_history_grouped_by_month_and_day(monkeypatch):
    _set_canned(monkeypatch, NORMAL)
    with client() as c:
        # 2 pesan awal (user + assistant) + 1 transaksi
        first = c.post("/api/chat/parse", json={"message": "makan pagi"}).json()
        first_tx_id = first["transactions"][0]["id"]

        # Bersihkan tampilan chat utama (tidak menghapus riwayat atau transaksi)
        clr = c.post("/api/chat/clear")
        assert clr.status_code == 200
        assert clr.json()["cleared_before_id"] == first["assistant_message"]["id"]

        # active_only sekarang kosong
        assert c.get("/api/chat/messages?active_only=true").json() == []
        # tanpa active_only riwayat tetap utuh
        assert len(c.get("/api/chat/messages").json()) == 2
        # transaksi tetap ada
        assert c.get("/api/transactions").json()[0]["id"] == first_tx_id

        # Kirim pesan baru setelah clear -> hanya pesan baru yang tampil di active_only
        c.post("/api/chat/parse", json={"message": "kopi sore"})
        active = c.get("/api/chat/messages?active_only=true").json()
        assert len(active) == 2
        assert active[0]["content"] == "kopi sore"

        # History endpoint mengelompokkan per bulan & per hari
        hist = c.get("/api/chat/history")
        assert hist.status_code == 200
        body = hist.json()
        assert body["total_messages"] == 4
        assert body["cleared_before_id"] == first["assistant_message"]["id"]
        assert len(body["months"]) == 1
        month_item = body["months"][0]
        assert month_item["count"] == 4
        assert len(month_item["days"]) == 1
        day_str = month_item["days"][0]["day"]

        # Filter month & day
        assert len(c.get(f"/api/chat/messages?month={month_item['month']}").json()) == 4
        assert len(c.get(f"/api/chat/messages?day={day_str}").json()) == 4
        assert c.get("/api/chat/messages?month=2026-99").status_code == 400
        assert c.get("/api/chat/messages?day=bad").status_code == 400
