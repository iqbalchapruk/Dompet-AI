"""Layanan AI parsing (teks chat & Vision OCR struk) — OpenAI-compatible SDK.

Prinsip desain (SPEC §5 & REVIEW_TAHAP1/2):
- Klien LLM dapat diinjeksi lewat konstruktor agar unit/integration test berjalan
  tanpa API key nyata.
- Panggilan HTTP LLM wajib dilakukan di luar transaksi tulis SQLite agar tidak
  menahan lock database.
- Parsing selalu defensif: strip markdown fence, ekstraksi objek JSON (wajib dict),
  validasi Pydantic, validasi kalender tx_date, coercion nominal yang aman terhadap
  desimal/negatif, fallback kategori "Lainnya", dan penandaan `needs_review`.
- Transaksi `transfer` dengan dompet sumber/tujuan kosong atau sama TIDAK pernah
  disimpan ke DB (sesuai CHECK constraint schema.sql & SPEC §5) — hanya diberi
  pesan klarifikasi di `reply`.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ValidationError

from ..config import get_llm_timeout_seconds
from .llm_config import get_effective_llm_config

_PROMPT_TEMPLATE = Path(__file__).resolve().parents[2] / "prompts" / "parser_prompt.txt"

# Tanda fence markdown (bisa berdiri sendiri maupun dikelilingi prosa).
_FENCE_RE = re.compile(r"```[a-zA-Z0-9_+-]*\s*\n(.*?)\n```", re.DOTALL)
_TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
_VALID_TX_KINDS = ("expense", "income", "transfer")

_PARSE_FAILED_REPLY = (
    "Maaf, pesan belum bisa saya pahami. Coba ulangi dengan format contoh: 'kopi 25rb qris'."
)
_NO_VALID_TX_REPLY = "Tidak ada transaksi valid yang disimpan."


class LLMNotConfiguredError(RuntimeError):
    """Dilempar saat OPENAI_API_KEY belum diatur atau masih placeholder."""


class LLMProviderError(RuntimeError):
    """Dilempar saat pemanggilan ke provider LLM gagal/timeout."""


def now_parts(tz_name: str) -> tuple[str, str]:
    """Kembali (tanggal, jam) saat ini di zona waktu app; fallback UTC bila tak tersedia."""
    try:
        now = datetime.now(ZoneInfo(tz_name))
    except ZoneInfoNotFoundError:  # pragma: no cover - lingkungan tanpa tzdata
        now = datetime.now(UTC)
    return now.strftime("%Y-%m-%d"), now.strftime("%H:%M")


def save_parsed_exchange(
    conn,
    *,
    source: str,
    user_content: str,
    raw_input: str,
    parsed: dict,
    attachment_name: str | None = None,
) -> dict:
    """Simpan user_message, assistant_message, dan transactions dalam 1 transaksi DB."""
    cur_user = conn.execute(
        "INSERT INTO chat_messages (role, source, content, attachment_name) VALUES ('user', ?, ?, ?)",
        (source, user_content, attachment_name),
    )
    user_id = cur_user.lastrowid

    cur_assistant = conn.execute(
        "INSERT INTO chat_messages (role, source, content) VALUES ('assistant', ?, ?)",
        (source, parsed["reply"]),
    )
    assistant_id = cur_assistant.lastrowid

    saved_ids: list[int] = []
    for tx in parsed["transactions"]:
        cur_tx = conn.execute(
            """INSERT INTO transactions
               (tx_date, tx_time, kind, amount, category_id, wallet_id,
                target_wallet_id, merchant, note, source, raw_input,
                chat_message_id, needs_review)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                tx["tx_date"],
                tx["tx_time"],
                tx["kind"],
                tx["amount"],
                tx["category_id"],
                tx["wallet_id"],
                tx["target_wallet_id"],
                tx["merchant"],
                tx["note"],
                source,
                raw_input,
                assistant_id,
                tx["needs_review"],
            ),
        )
        saved_ids.append(cur_tx.lastrowid)

    user_msg = dict(
        conn.execute("SELECT * FROM chat_messages WHERE id = ?", (user_id,)).fetchone()
    )
    user_msg["transactions"] = []

    assistant_msg = dict(
        conn.execute(
            "SELECT * FROM chat_messages WHERE id = ?", (assistant_id,)
        ).fetchone()
    )
    saved_txs = [
        dict(
            conn.execute(
                "SELECT * FROM transactions WHERE id = ? AND is_deleted = 0", (tid,)
            ).fetchone()
        )
        for tid in saved_ids
    ]
    assistant_msg["transactions"] = saved_txs

    return {
        "user_message": user_msg,
        "assistant_message": assistant_msg,
        "transactions": saved_txs,
        "reply": parsed["reply"],
    }


# --------------------------------------------------------------------------- #
# Model internal untuk validasi defensif output LLM
# --------------------------------------------------------------------------- #
class _LlmTransaction(BaseModel):
    """Formasi longgar output LLM sebelum dinormalisasi menjadi transaksi nyata."""

    kind: str = "expense"
    amount: Any = None
    tx_date: str | None = None
    tx_time: str | None = None
    category: str | None = None
    wallet: str | None = None
    target_wallet: str | None = None
    merchant: str | None = None
    note: str | None = None
    confidence: float | None = None


def _extract_json_object(raw: str) -> dict | None:
    """Ambil objek JSON dict pertama dari string mentah LLM.

    Mengembalikan None bila string tidak mengandung objek JSON dict yang valid.
    """
    text = (raw or "").strip()
    if not text:
        return None

    # 1) Langsung bisa diparse sebagai dict.
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except (json.JSONDecodeError, ValueError):
        pass

    # 2) Cari fence markdown (mendukung prosa sebelum/sesudah fence).
    for fence in _FENCE_RE.finditer(text):
        try:
            parsed = json.loads(fence.group(1).strip())
            if isinstance(parsed, dict):
                return parsed
        except (json.JSONDecodeError, ValueError):
            continue

    # 3) Ambil segmen antar kurung kurawal pertama & terakhir.
    start, end = text.find("{"), text.rfind("}")
    if 0 <= start < end:
        try:
            parsed = json.loads(text[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except (json.JSONDecodeError, ValueError):
            return None

    return None


def _valid_iso_date(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _coerce_amount(value: Any) -> int | None:
    """Ubah nominal menjadi int Rupiah positif.

    Menangani format umum LLM/OCR tanpa merusak desimal atau menghapus tanda minus:
    - 50000 -> 50000
    - 50000.0 / 50000.4 -> 50000 (round)
    - "50000.00" -> 50000 (bukan 5000000)
    - "Rp 50.000" / "50.000,00" -> 50000
    - "50,000.00" -> 50000
    - "-50000" / -50000 / 0 / True / "abc" -> None
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, float):
        if not math.isfinite(value) or value <= 0:
            return None
        num = round(value)
        return num if num > 0 else None
    if not isinstance(value, str):
        return None

    cleaned = value.strip()
    if not cleaned:
        return None
    # Hapus simbol mata uang & spasi; tolak tanda minus eksplisit.
    cleaned = re.sub(r"(?i)rp\.?", "", cleaned).replace(" ", "")
    if cleaned.startswith("-") or re.search(r"-\d", cleaned):
        return None
    # Pastikan hanya digit, titik, dan koma yang tersisa setelah pembersihan mata uang.
    cleaned = re.sub(r"[^\d.,]", "", cleaned)
    if not cleaned:
        return None

    if "." in cleaned and "," in cleaned:
        # Pemisah terakhir dianggap desimal: "50.000,00" vs "50,000.00"
        if cleaned.rfind(",") > cleaned.rfind("."):
            num_str = cleaned.replace(".", "").replace(",", ".")
        else:
            num_str = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            num_str = cleaned.replace(",", ".")
        else:
            num_str = cleaned.replace(",", "")
    elif "." in cleaned:
        parts = cleaned.split(".")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            num_str = cleaned
        else:
            num_str = cleaned.replace(".", "")
    else:
        num_str = cleaned

    try:
        parsed = float(num_str)
    except ValueError:
        return None
    if not math.isfinite(parsed) or parsed <= 0:
        return None
    num = round(parsed)
    return num if num > 0 else None


class LLMParserService:
    """Koordinator LLM parsing: prompt, pemanggilan, dan parsing defensif."""

    def __init__(self, llm_call: Callable[..., str] | None = None) -> None:
        self._llm_call = llm_call or self._default_llm_call

    # -- I/O LLM ------------------------------------------------------------- #
    def call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        image_b64: str | None = None,
        mime_type: str = "image/png",
    ) -> str:
        """Panggil model dan kembalikan string mentah (belum diparse)."""
        if self._llm_call is self._default_llm_call:
            return self._default_llm_call(system_prompt, user_prompt, image_b64, mime_type)
        # Kompatibel dengan mock 3-argumen (system, user, image_b64) maupun 4-argumen.
        try:
            return self._llm_call(system_prompt, user_prompt, image_b64, mime_type)
        except TypeError:
            return self._llm_call(system_prompt, user_prompt, image_b64)

    @staticmethod
    def _default_llm_call(
        system_prompt: str,
        user_prompt: str,
        image_b64: str | None = None,
        mime_type: str = "image/png",
    ) -> str:
        """Klien OpenAI-compatible (teks atau Vision bila `image_b64` diberikan)."""
        cfg = get_effective_llm_config()
        if not cfg.configured:
            raise LLMNotConfiguredError(
                "LLM belum dikonfigurasi. Atur API key di Pengaturan aplikasi atau backend/.env."
            )

        from openai import OpenAI  # import lokal agar modul tetap aman tanpa SDK

        timeout = get_llm_timeout_seconds()
        client = OpenAI(
            api_key=cfg.api_key,
            base_url=cfg.base_url or None,
            timeout=timeout,
        )

        if image_b64:
            model = cfg.vision_model
            safe_mime = mime_type if mime_type in ("image/jpeg", "image/png", "image/webp") else "image/png"
            user_content: Any = [
                {"type": "text", "text": user_prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{safe_mime};base64,{image_b64}"},
                },
            ]
        else:
            model = cfg.llm_model
            user_content = user_prompt

        try:
            resp = client.chat.completions.create(
                model=model,
                temperature=0.2,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
            )
            return resp.choices[0].message.content or ""
        except Exception as exc:
            raise LLMProviderError(f"Gagal menghubungi layanan LLM: {exc.__class__.__name__}") from exc

    # -- Data referensi DB --------------------------------------------------- #
    @staticmethod
    def reference_data(conn) -> dict:
        """Kumpulan nama→id aktif untuk normalisasi: kategori (per kind) & wallet.

        Menyimpan juga daftar label display asli (huruf besar/kecil sesuai DB)
        agar prompt LLM tetap akurat.
        """
        expense: dict[str, int] = {}
        income: dict[str, int] = {}
        expense_labels: list[str] = []
        income_labels: list[str] = []
        fallback_expense: int | None = None
        fallback_income: int | None = None

        for row in conn.execute(
            "SELECT id, name, kind FROM categories WHERE is_active = 1 ORDER BY sort_order, name"
        ):
            display = row["name"].strip()
            key = display.lower()
            if row["kind"] == "expense":
                expense[key] = row["id"]
                expense_labels.append(display)
                if key == "lainnya":
                    fallback_expense = row["id"]
            else:
                income[key] = row["id"]
                income_labels.append(display)
                if key == "lainnya":
                    fallback_income = row["id"]

        wallets: dict[str, int] = {}
        wallet_labels: list[str] = []
        for row in conn.execute(
            "SELECT id, name FROM wallets WHERE is_active = 1 ORDER BY sort_order, name"
        ):
            display = row["name"].strip()
            wallets[display.lower()] = row["id"]
            wallet_labels.append(display)

        return {
            "expense_cats": expense,
            "income_cats": income,
            "wallets": wallets,
            "expense_labels": expense_labels,
            "income_labels": income_labels,
            "wallet_labels": wallet_labels,
            "fallback_expense": fallback_expense,
            "fallback_income": fallback_income,
        }

    # -- Prompt -------------------------------------------------------------- #
    @staticmethod
    def build_system_prompt(ref: dict, tz: str, now_date: str, now_time: str) -> str:
        template = _PROMPT_TEMPLATE.read_text(encoding="utf-8")
        wallet_names = ", ".join(ref.get("wallet_labels") or ref["wallets"].keys()) or "-"
        expense_labels = ", ".join(ref.get("expense_labels") or sorted(ref["expense_cats"].keys())) or "-"
        income_labels = ", ".join(ref.get("income_labels") or sorted(ref["income_cats"].keys())) or "-"

        return (
            template.replace("{{CURRENT_DATE}}", now_date)
            .replace("{{CURRENT_TIME}}", now_time)
            .replace("{{TIMEZONE}}", tz)
            .replace("{{EXPENSE_CATEGORIES}}", expense_labels)
            .replace("{{INCOME_CATEGORIES}}", income_labels)
            .replace("{{WALLETS}}", wallet_names)
        )

    # -- Parsing defensif ---------------------------------------------------- #
    def parse_output(self, raw: str, now_date: str, ref: dict) -> dict:
        """Parse string mentah LLM menjadi {transactions: [...], reply: str}."""
        data = _extract_json_object(raw)
        if data is None:
            return {"transactions": [], "reply": _PARSE_FAILED_REPLY}

        raw_txs = data.get("transactions")
        if not isinstance(raw_txs, list):
            raw_txs = []

        reply = str(data.get("reply") or "").strip()
        normalized: list[dict] = []
        skipped_notes: list[str] = []

        for item in raw_txs:
            if not isinstance(item, dict):
                continue
            row, reason = self._normalize_one_with_reason(item, now_date, ref)
            if row is not None:
                normalized.append(row)
            elif reason:
                skipped_notes.append(reason)

        if not reply:
            if normalized:
                reply = f"Sip, {len(normalized)} transaksi sudah dicatat!"
            elif skipped_notes:
                reply = skipped_notes[0]
            else:
                reply = _NO_VALID_TX_REPLY
        elif skipped_notes and not normalized:
            reply = f"{reply} ({skipped_notes[0]})"

        return {"transactions": normalized, "reply": reply}

    @classmethod
    def _normalize_one(cls, item: dict, now_date: str, ref: dict) -> dict | None:
        row, _ = cls._normalize_one_with_reason(item, now_date, ref)
        return row

    @staticmethod
    def _normalize_one_with_reason(
        item: dict, now_date: str, ref: dict
    ) -> tuple[dict | None, str | None]:
        try:
            parsed = _LlmTransaction(**item)
        except ValidationError:
            return None, "Ada item transaksi yang formatnya tidak valid."

        amount = _coerce_amount(parsed.amount)
        if amount is None:
            return None, "Nominal transaksi belum jelas atau harus lebih dari 0."

        kind = (parsed.kind or "expense").strip().lower()
        if kind not in _VALID_TX_KINDS:
            kind = "expense"

        # tx_time defensif (format HH:MM 00:00-23:59; abaikan bila rusak).
        tx_time = parsed.tx_time
        if tx_time is not None:
            tx_time = tx_time.strip()
            if not _TIME_RE.fullmatch(tx_time):
                tx_time = None

        # tx_date defensif (kalender valid YYYY-MM-DD); default hari ini bila kosong/rusak.
        tx_date = (parsed.tx_date or "").strip()
        if not _valid_iso_date(tx_date):
            tx_date = now_date

        needs_review = 0
        confidence = parsed.confidence
        if confidence is not None and confidence < 0.5:
            needs_review = 1

        category_id: int | None = None
        wallet_id: int | None = None
        target_wallet_id: int | None = None

        if kind == "transfer":
            # Sesuai SPEC §5 & CHECK constraint schema.sql:
            # Jangan simpan transfer jika dompet sumber/tujuan kosong atau sama.
            src = (parsed.wallet or "").strip().lower()
            tgt = (parsed.target_wallet or "").strip().lower()
            wallet_id = ref["wallets"].get(src) if src else None
            target_wallet_id = ref["wallets"].get(tgt) if tgt else None
            if wallet_id is None or target_wallet_id is None:
                return (
                    None,
                    "Untuk transfer, sebutkan dompet sumber dan tujuan yang valid ya.",
                )
            if wallet_id == target_wallet_id:
                return (
                    None,
                    "Dompet sumber dan tujuan transfer tidak boleh sama.",
                )
        else:
            cats = ref["income_cats"] if kind == "income" else ref["expense_cats"]
            fallback = (
                ref["fallback_income"] if kind == "income" else ref["fallback_expense"]
            )
            label = (parsed.category or "").strip().lower()
            category_id = cats.get(label)
            if category_id is None:
                category_id = fallback
                needs_review = 1

            src = (parsed.wallet or "").strip().lower()
            wallet_id = ref["wallets"].get(src) if src else None
            if wallet_id is None:
                needs_review = 1

        return (
            {
                "kind": kind,
                "amount": amount,
                "tx_date": tx_date,
                "tx_time": tx_time,
                "category_id": category_id,
                "wallet_id": wallet_id,
                "target_wallet_id": target_wallet_id,
                "merchant": (parsed.merchant or "").strip() or None,
                "note": (parsed.note or "").strip() or None,
                "needs_review": needs_review,
            },
            None,
        )
