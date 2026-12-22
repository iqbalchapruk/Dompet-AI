"""Integrasi AI — parsing pesan chat & riwayat (Tahap 2)."""

from datetime import UTC, datetime
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Query

from ..config import get_app_timezone
from ..database import get_connection
from ..schemas import (
    ChatClearResponse,
    ChatHistoryDay,
    ChatHistoryMonth,
    ChatHistoryResponse,
    ChatMessageOut,
    ChatParseRequest,
    ChatParseResponse,
    MessageSource,
)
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

_CLEARED_SETTING_KEY = "chat_cleared_before_id"
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DAY_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")


def _app_tz():
    try:
        return ZoneInfo(get_app_timezone())
    except ZoneInfoNotFoundError:  # pragma: no cover
        return UTC


def _local_day(created_at: str, tz) -> str:
    """Konversi SQLite UTC timestamp ('YYYY-MM-DD HH:MM:SS') ke tanggal lokal YYYY-MM-DD."""
    raw = (created_at or "").strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(tz).strftime("%Y-%m-%d")
    except ValueError:
        return raw[:10] if len(raw) >= 10 else raw


def _get_cleared_before_id(conn) -> int:
    row = conn.execute(
        "SELECT value FROM settings WHERE key = ?",
        (_CLEARED_SETTING_KEY,),
    ).fetchone()
    if not row:
        return 0
    try:
        return max(0, int(row["value"]))
    except (TypeError, ValueError):
        return 0


def _attach_transactions(conn, rows: list[dict]) -> list[dict]:
    msg_ids = [r["id"] for r in rows]
    tx_by_msg: dict[int, list[dict]] = {mid: [] for mid in msg_ids}
    if msg_ids:
        placeholders = ",".join("?" for _ in msg_ids)
        tx_rows = conn.execute(
            f"""SELECT * FROM transactions
                WHERE is_deleted = 0 AND chat_message_id IN ({placeholders})
                ORDER BY id ASC""",
            msg_ids,
        ).fetchall()
        for tx in tx_rows:
            tx_dict = dict(tx)
            tx_by_msg[tx_dict["chat_message_id"]].append(tx_dict)
    for row in rows:
        row["transactions"] = tx_by_msg.get(row["id"], [])
    return rows


@router.get("/messages", response_model=list[ChatMessageOut], summary="Riwayat chat")
def list_chat_messages(
    limit: int = Query(default=50, ge=1, le=200),
    before_id: int | None = Query(default=None, gt=0),
    source: MessageSource | None = None,
    active_only: bool = Query(
        default=False,
        description="Bila true, hanya kembalikan pesan setelah marker clear chat terakhir.",
    ),
    month: str | None = Query(default=None, description="Filter bulan YYYY-MM (zona waktu app)"),
    day: str | None = Query(default=None, description="Filter hari YYYY-MM-DD (zona waktu app)"),
):
    if month is not None and not _MONTH_RE.fullmatch(month):
        raise HTTPException(status_code=400, detail="month harus berformat YYYY-MM")
    if day is not None and not _DAY_RE.fullmatch(day):
        raise HTTPException(status_code=400, detail="day harus berformat YYYY-MM-DD")

    clauses: list[str] = []
    args: list = []
    if before_id is not None:
        clauses.append("id < ?")
        args.append(before_id)
    if source is not None:
        clauses.append("source = ?")
        args.append(source)

    tz = _app_tz()

    with get_connection(readonly=True) as conn:
        if active_only:
            cleared_id = _get_cleared_before_id(conn)
            if cleared_id > 0:
                clauses.append("id > ?")
                args.append(cleared_id)

        sql = "SELECT * FROM chat_messages"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)

        if month is not None or day is not None:
            sql += " ORDER BY id ASC"
            raw_rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
            rows = []
            for r in raw_rows:
                local_d = _local_day(r["created_at"], tz)
                if day is not None and local_d != day:
                    continue
                if month is not None and not local_d.startswith(f"{month}-"):
                    continue
                rows.append(r)
            if len(rows) > limit:
                rows = rows[-limit:]
        else:
            sql += " ORDER BY id DESC LIMIT ?"
            args.append(limit)
            rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
            rows.reverse()  # kronologis (tertua di depan)

        return _attach_transactions(conn, rows)


@router.get("/history", response_model=ChatHistoryResponse, summary="Indeks riwayat chat per bulan dan hari")
def get_chat_history():
    tz = _app_tz()
    with get_connection(readonly=True) as conn:
        cleared_id = _get_cleared_before_id(conn)
        rows = conn.execute(
            "SELECT created_at FROM chat_messages ORDER BY id DESC"
        ).fetchall()

    counts_by_day: dict[str, int] = {}
    for row in rows:
        d = _local_day(row["created_at"], tz)
        if len(d) >= 10:
            counts_by_day[d] = counts_by_day.get(d, 0) + 1

    months_map: dict[str, dict[str, int]] = {}
    for d, cnt in counts_by_day.items():
        m = d[:7]
        months_map.setdefault(m, {})[d] = cnt

    months: list[ChatHistoryMonth] = []
    for m in sorted(months_map.keys(), reverse=True):
        day_items = [
            ChatHistoryDay(day=d, count=months_map[m][d])
            for d in sorted(months_map[m].keys(), reverse=True)
        ]
        months.append(
            ChatHistoryMonth(
                month=m,
                count=sum(x.count for x in day_items),
                days=day_items,
            )
        )

    return ChatHistoryResponse(
        months=months,
        total_messages=len(rows),
        cleared_before_id=cleared_id,
    )


@router.post("/clear", response_model=ChatClearResponse, summary="Bersihkan tampilan chat utama tanpa menghapus riwayat/transaksi")
def clear_chat_view():
    with get_connection() as conn:
        max_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM chat_messages").fetchone()[0]
        conn.execute(
            """INSERT INTO settings (key, value) VALUES (?, ?)
               ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')""",
            (_CLEARED_SETTING_KEY, str(max_id)),
        )
    return ChatClearResponse(cleared_before_id=int(max_id))


@router.post("/parse", response_model=ChatParseResponse, summary="Parse pesan → transaksi")
def chat_parse(payload: ChatParseRequest):
    tz = get_app_timezone()
    now_date, now_time = now_parts(tz)

    # 1) Baca data referensi & susun prompt dalam koneksi readonly singkat.
    with get_connection(readonly=True) as conn:
        ref = LLMParserService.reference_data(conn)
        system_prompt = LLMParserService.build_system_prompt(ref, tz, now_date, now_time)

    # 2) Panggil LLM DI LUAR transaksi DB agar tidak menahan lock SQLite.
    try:
        llm_raw = parser_service.call_llm(system_prompt, payload.message)
    except LLMNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    parsed = parser_service.parse_output(llm_raw, now_date, ref)

    # 3) Simpan chat_messages + transactions secara atomik dalam 1 transaksi DB.
    with get_connection() as conn:
        return save_parsed_exchange(
            conn,
            source=payload.source,
            user_content=payload.message,
            raw_input=payload.message,
            parsed=parsed,
        )
