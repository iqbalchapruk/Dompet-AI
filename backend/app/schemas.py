"""Skema Pydantic untuk payload API."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

TxKind = Literal["expense", "income", "transfer"]
CategoryKind = Literal["expense", "income"]
TxSource = Literal["chat", "voice", "receipt", "manual"]
WalletType = Literal["bank", "ewallet", "cash", "card"]

_TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


def _valid_date(value: str | None) -> bool:
    if not value:
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _strip_non_empty(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        raise ValueError("name tidak boleh kosong")
    return stripped


class TransactionBase(BaseModel):
    kind: TxKind
    amount: int = Field(gt=0)
    tx_date: str
    tx_time: str | None = None
    category_id: int | None = None
    wallet_id: int | None = None
    target_wallet_id: int | None = None
    merchant: str | None = None
    note: str | None = None
    source: TxSource = "manual"
    raw_input: str | None = None

    @field_validator("tx_date")
    @classmethod
    def _check_date(cls, v: str) -> str:
        if not _valid_date(v):
            raise ValueError("tx_date harus berformat YYYY-MM-DD")
        return v

    @field_validator("tx_time")
    @classmethod
    def _check_time(cls, v: str | None) -> str | None:
        if v is not None and not _TIME_RE.fullmatch(v):
            raise ValueError("tx_time harus berformat HH:MM (00:00–23:59)")
        return v

    @field_validator("amount")
    @classmethod
    def _check_amount(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("amount harus lebih besar dari 0")
        return v


class TransactionCreate(TransactionBase):
    pass


class TransactionUpdate(BaseModel):
    kind: TxKind | None = None
    amount: int | None = Field(default=None, gt=0)
    tx_date: str | None = None
    tx_time: str | None = None
    category_id: int | None = None
    wallet_id: int | None = None
    target_wallet_id: int | None = None
    merchant: str | None = None
    note: str | None = None
    needs_review: int | None = Field(default=None, ge=0, le=1)

    @field_validator("tx_date")
    @classmethod
    def _check_date(cls, v: str | None) -> str | None:
        if v is not None and not _valid_date(v):
            raise ValueError("tx_date harus berformat YYYY-MM-DD")
        return v

    @field_validator("tx_time")
    @classmethod
    def _check_time(cls, v: str | None) -> str | None:
        if v is not None and not _TIME_RE.fullmatch(v):
            raise ValueError("tx_time harus berformat HH:MM (00:00–23:59)")
        return v


class TransactionOut(TransactionBase):
    id: int
    needs_review: int
    is_deleted: int
    created_at: str
    updated_at: str


class WalletBase(BaseModel):
    name: str = Field(min_length=1)
    type: WalletType = "ewallet"
    initial_balance: int = 0
    icon: str = "wallet"
    color: str = "#6366f1"
    is_active: bool = True
    sort_order: int = 0

    @field_validator("name")
    @classmethod
    def _check_name(cls, v: str) -> str:
        res = _strip_non_empty(v)
        assert res is not None
        return res


class WalletCreate(WalletBase):
    pass


class WalletUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    type: WalletType | None = None
    initial_balance: int | None = None
    icon: str | None = None
    color: str | None = None
    is_active: bool | None = None
    sort_order: int | None = None

    @field_validator("name")
    @classmethod
    def _check_name(cls, v: str | None) -> str | None:
        return _strip_non_empty(v)


class WalletOut(WalletBase):
    id: int
    current_balance: int
    created_at: str
    updated_at: str


class CategoryBase(BaseModel):
    name: str = Field(min_length=1)
    kind: CategoryKind
    monthly_budget: int = Field(ge=0, default=0)
    icon: str = "circle"
    color: str = "#6366f1"
    is_active: bool = True
    sort_order: int = 0

    @field_validator("name")
    @classmethod
    def _check_name(cls, v: str) -> str:
        res = _strip_non_empty(v)
        assert res is not None
        return res


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    kind: CategoryKind | None = None
    monthly_budget: int | None = Field(default=None, ge=0)
    icon: str | None = None
    color: str | None = None
    is_active: bool | None = None
    sort_order: int | None = None

    @field_validator("name")
    @classmethod
    def _check_name(cls, v: str | None) -> str | None:
        return _strip_non_empty(v)


class CategoryOut(CategoryBase):
    id: int
    created_at: str
    updated_at: str


class CategorySummary(BaseModel):
    id: int
    name: str
    icon: str
    color: str
    spent: int
    budget: int
    percent: float | None = None


class SummaryOut(BaseModel):
    month: str
    total_income: int
    total_expense: int
    total_budget: int
    remaining_budget: int
    net: int
    by_category: list[CategorySummary] = []


# --------------------------------------------------------------------------- #
# Tahap 2 — Integrasi AI Parsing & Vision OCR
# --------------------------------------------------------------------------- #
ChatSource = Literal["chat", "voice"]
MessageSource = Literal["chat", "voice", "receipt"]


class ParsedTransactionOut(TransactionOut):
    """Transaksi hasil parsing LLM (menambah `chat_message_id` untuk tautan riwayat)."""

    chat_message_id: int | None = None


class ChatMessageOut(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    source: MessageSource
    content: str
    attachment_name: str | None = None
    created_at: str
    transactions: list[ParsedTransactionOut] = []


class ChatParseRequest(BaseModel):
    """Body `POST /api/chat/parse`."""

    message: str = Field(min_length=1, description="Pesan teks (hasil STT untuk voice).")
    source: ChatSource = "chat"

    @field_validator("message")
    @classmethod
    def _strip_message(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("message tidak boleh kosong")
        return stripped


class ChatParseResponse(BaseModel):
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    transactions: list[ParsedTransactionOut] = []
    reply: str


class ReceiptParseResponse(BaseModel):
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    transactions: list[ParsedTransactionOut] = []
    reply: str


class ChatHistoryDay(BaseModel):
    day: str  # YYYY-MM-DD (app timezone)
    count: int


class ChatHistoryMonth(BaseModel):
    month: str  # YYYY-MM (app timezone)
    count: int
    days: list[ChatHistoryDay] = []


class ChatHistoryResponse(BaseModel):
    months: list[ChatHistoryMonth] = []
    total_messages: int = 0
    cleared_before_id: int = 0


class ChatClearResponse(BaseModel):
    cleared_before_id: int


# --------------------------------------------------------------------------- #
# Pengaturan LLM Runtime (Disimpan di tabel `settings`, fallback `.env`)
# --------------------------------------------------------------------------- #
class LLMSettingsOut(BaseModel):
    base_url: str
    llm_model: str
    vision_model: str
    has_api_key: bool
    api_key_masked: str | None = None
    source: Literal["db", "env", "none"]
    has_db_overrides: bool


class LLMSettingsUpdate(BaseModel):
    base_url: str | None = None
    api_key: str | None = None
    llm_model: str | None = None
    vision_model: str | None = None
    clear_api_key: bool = False

    @field_validator("base_url")
    @classmethod
    def _validate_base_url(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip().rstrip("/")
        if not cleaned:
            return ""
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("base_url harus diawali http:// atau https://")
        return cleaned


class LLMTestRequest(BaseModel):
    base_url: str | None = None
    api_key: str | None = None
    llm_model: str | None = None

    @field_validator("base_url")
    @classmethod
    def _validate_base_url(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip().rstrip("/")
        if not cleaned:
            return None
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("base_url harus diawali http:// atau https://")
        return cleaned


class LLMTestResponse(BaseModel):
    ok: bool
    model: str
    base_url: str
    latency_ms: int
    reply: str | None = None
    error: str | None = None
