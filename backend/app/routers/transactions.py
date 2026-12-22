"""CRUD transaksi — aturan lintas kolom sesuai CHECK constraint skema."""

import re
import sqlite3

from fastapi import APIRouter, HTTPException, Query, status

from ..database import get_connection
from ..schemas import TransactionCreate, TransactionOut, TransactionUpdate, TxKind

router = APIRouter()

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_NON_NULLABLE_UPDATE_FIELDS = ("kind", "amount", "tx_date", "needs_review")
_UPDATABLE_FIELDS = (
    "kind",
    "amount",
    "tx_date",
    "tx_time",
    "category_id",
    "wallet_id",
    "target_wallet_id",
    "merchant",
    "note",
    "needs_review",
)


def _validate_month(month: str) -> str:
    if not _MONTH_RE.fullmatch(month):
        raise HTTPException(status_code=400, detail="month harus berformat YYYY-MM")
    return month


def _validate_tx(kind: str, wallet_id, target_wallet_id, category_id) -> None:
    if kind == "transfer":
        if not wallet_id or not target_wallet_id or wallet_id == target_wallet_id:
            raise HTTPException(
                status_code=400,
                detail="Transfer memerlukan wallet_id dan target_wallet_id yang berbeda",
            )
        if category_id is not None:
            raise HTTPException(
                status_code=400, detail="Transfer tidak boleh punya category_id"
            )
    else:
        if target_wallet_id is not None:
            raise HTTPException(
                status_code=400,
                detail=f"{kind} tidak boleh punya target_wallet_id",
            )


def _wallet_exists(conn, wallet_id: int) -> bool:
    return (
        conn.execute("SELECT 1 FROM wallets WHERE id = ?", (wallet_id,)).fetchone()
        is not None
    )


def _validate_category_for_tx(conn, kind: str, category_id: int | None) -> None:
    if category_id is None:
        return
    cat = conn.execute(
        "SELECT kind FROM categories WHERE id = ?", (category_id,)
    ).fetchone()
    if cat is None:
        raise HTTPException(status_code=400, detail="category_id tidak valid")
    if cat["kind"] != kind:
        raise HTTPException(
            status_code=400,
            detail=f"Kategori berjenis '{cat['kind']}' tidak cocok dengan transaksi '{kind}'",
        )


def _tx_exists_active(conn, tx_id: int):
    return conn.execute(
        "SELECT * FROM transactions WHERE id = ? AND is_deleted = 0", (tx_id,)
    ).fetchone()


@router.get("", response_model=list[TransactionOut], summary="List transaksi aktif")
def list_transactions(
    month: str | None = None,
    category_id: int | None = None,
    wallet_id: int | None = None,
    target_wallet_id: int | None = None,
    kind: TxKind | None = None,
    needs_review: int | None = Query(default=None, ge=0, le=1),
    limit: int = 50,
    offset: int = 0,
):
    clauses = ["is_deleted = 0"]
    params: list = []
    if month is not None:
        _validate_month(month)
        clauses.append("tx_date LIKE ?")
        params.append(f"{month}-%")
    if category_id is not None:
        clauses.append("category_id = ?")
        params.append(category_id)
    if wallet_id is not None and target_wallet_id is None:
        clauses.append("(wallet_id = ? OR target_wallet_id = ?)")
        params.extend([wallet_id, wallet_id])
    else:
        if wallet_id is not None:
            clauses.append("wallet_id = ?")
            params.append(wallet_id)
        if target_wallet_id is not None:
            clauses.append("target_wallet_id = ?")
            params.append(target_wallet_id)
    if kind is not None:
        clauses.append("kind = ?")
        params.append(kind)
    if needs_review is not None:
        clauses.append("needs_review = ?")
        params.append(needs_review)
    limit = max(1, min(limit, 200))
    offset = max(0, offset)
    sql = (
        "SELECT * FROM transactions WHERE "
        + " AND ".join(clauses)
        + " ORDER BY tx_date DESC, COALESCE(tx_time, '00:00') DESC, id DESC LIMIT ? OFFSET ?"
    )
    params.extend([limit, offset])
    with get_connection(readonly=True) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


@router.post(
    "",
    response_model=TransactionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Input transaksi manual",
)
def create_transaction(payload: TransactionCreate):
    _validate_tx(
        payload.kind, payload.wallet_id, payload.target_wallet_id, payload.category_id
    )
    with get_connection() as conn:
        if payload.wallet_id is not None and not _wallet_exists(conn, payload.wallet_id):
            raise HTTPException(status_code=400, detail="wallet_id tidak valid")
        if payload.target_wallet_id is not None and not _wallet_exists(
            conn, payload.target_wallet_id
        ):
            raise HTTPException(status_code=400, detail="target_wallet_id tidak valid")
        _validate_category_for_tx(conn, payload.kind, payload.category_id)
        try:
            cur = conn.execute(
                """INSERT INTO transactions (tx_date, tx_time, kind, amount, category_id, wallet_id,
                                               target_wallet_id, merchant, note, source, raw_input)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    payload.tx_date,
                    payload.tx_time,
                    payload.kind,
                    payload.amount,
                    payload.category_id,
                    payload.wallet_id,
                    payload.target_wallet_id,
                    payload.merchant,
                    payload.note,
                    payload.source,
                    payload.raw_input,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=400, detail=f"Data transaksi tidak valid: {exc}"
            )
        tid = cur.lastrowid
        row = conn.execute("SELECT * FROM transactions WHERE id = ?", (tid,)).fetchone()
        return dict(row)


@router.patch("/{tx_id}", response_model=TransactionOut, summary="Edit transaksi")
def update_transaction(tx_id: int, payload: TransactionUpdate):
    provided = payload.model_fields_set
    for req_field in _NON_NULLABLE_UPDATE_FIELDS:
        if req_field in provided and getattr(payload, req_field) is None:
            raise HTTPException(
                status_code=400, detail=f"{req_field} tidak boleh null"
            )

    with get_connection() as conn:
        row = _tx_exists_active(conn, tx_id)
        if not row:
            raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan")

        kind = payload.kind if "kind" in provided else row["kind"]
        wallet_id = payload.wallet_id if "wallet_id" in provided else row["wallet_id"]
        target_wallet_id = (
            payload.target_wallet_id
            if "target_wallet_id" in provided
            else row["target_wallet_id"]
        )
        category_id = (
            payload.category_id if "category_id" in provided else row["category_id"]
        )

        _validate_tx(kind, wallet_id, target_wallet_id, category_id)

        if wallet_id is not None and not _wallet_exists(conn, wallet_id):
            raise HTTPException(status_code=400, detail="wallet_id tidak valid")
        if target_wallet_id is not None and not _wallet_exists(conn, target_wallet_id):
            raise HTTPException(status_code=400, detail="target_wallet_id tidak valid")
        _validate_category_for_tx(conn, kind, category_id)

        fields = {fld: getattr(payload, fld) for fld in _UPDATABLE_FIELDS if fld in provided}
        if not fields:
            return dict(row)

        set_clause = ", ".join(f"{k} = ?" for k in fields)
        try:
            conn.execute(
                f"UPDATE transactions SET {set_clause} WHERE id = ?",
                (*fields.values(), tx_id),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=400, detail=f"Data transaksi tidak valid: {exc}"
            )
        updated = conn.execute(
            "SELECT * FROM transactions WHERE id = ?", (tx_id,)
        ).fetchone()
        return dict(updated)


@router.delete(
    "/{tx_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft delete transaksi",
)
def delete_transaction(tx_id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM transactions WHERE id = ? AND is_deleted = 0", (tx_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan")
        conn.execute(
            "UPDATE transactions SET is_deleted = 1, deleted_at = datetime('now') WHERE id = ?",
            (tx_id,),
        )


@router.post(
    "/{tx_id}/restore",
    response_model=TransactionOut,
    summary="Pulihkan transaksi (Undo soft delete)",
)
def restore_transaction(tx_id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM transactions WHERE id = ? AND is_deleted = 1", (tx_id,)
        ).fetchone()
        if not row:
            raise HTTPException(
                status_code=404, detail="Transaksi terhapus tidak ditemukan"
            )
        conn.execute(
            "UPDATE transactions SET is_deleted = 0, deleted_at = NULL WHERE id = ?",
            (tx_id,),
        )
        restored = conn.execute(
            "SELECT * FROM transactions WHERE id = ?", (tx_id,)
        ).fetchone()
        return dict(restored)
