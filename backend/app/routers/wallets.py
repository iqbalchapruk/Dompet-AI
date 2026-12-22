"""CRUD dompet (wallets) — saldo dihitung dinamis via view v_wallet_balances."""

import sqlite3

from fastapi import APIRouter, HTTPException, status

from ..database import get_connection
from ..schemas import WalletCreate, WalletOut, WalletUpdate

router = APIRouter()


def _wallet_rows(conn, where: str = "", params: tuple = ()):
    """Baca baris dompet lengkap (view + created_at/updated_at dari tabel wallets)."""
    sql = (
        "SELECT v.id, v.name, v.type, v.initial_balance, v.icon, v.color, "
        "v.is_active, v.sort_order, v.current_balance, w.created_at, w.updated_at "
        "FROM v_wallet_balances v JOIN wallets w ON w.id = v.id"
    )
    if where:
        sql += f" {where}"
    return conn.execute(sql, params)


def _wallet_exists(conn, wallet_id: int) -> bool:
    row = conn.execute("SELECT 1 FROM wallets WHERE id = ?", (wallet_id,)).fetchone()
    return row is not None


@router.get("", response_model=list[WalletOut], summary="List dompet dari v_wallet_balances")
def list_wallets(include_inactive: bool = False):
    with get_connection(readonly=True) as conn:
        if include_inactive:
            rows = _wallet_rows(conn, "ORDER BY v.sort_order, v.name").fetchall()
        else:
            rows = _wallet_rows(conn, "WHERE v.is_active = 1 ORDER BY v.sort_order, v.name").fetchall()
        return [dict(r) for r in rows]


@router.post("", response_model=WalletOut, status_code=status.HTTP_201_CREATED, summary="Tambah dompet baru")
def create_wallet(payload: WalletCreate):
    with get_connection() as conn:
        try:
            cur = conn.execute(
                """INSERT INTO wallets (name, type, initial_balance, icon, color, is_active, sort_order)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    payload.name,
                    payload.type,
                    payload.initial_balance,
                    payload.icon,
                    payload.color,
                    int(payload.is_active),
                    payload.sort_order,
                ),
            )
            wid = cur.lastrowid
        except sqlite3.IntegrityError:  # UNIQUE(name)
            raise HTTPException(status_code=409, detail=f"Dompet '{payload.name}' sudah ada")
        row = _wallet_rows(conn, "WHERE v.id = ?", (wid,)).fetchone()
        return dict(row)


@router.patch("/{wallet_id}", response_model=WalletOut, summary="Edit dompet")
def update_wallet(wallet_id: int, payload: WalletUpdate):
    with get_connection() as conn:
        if not _wallet_exists(conn, wallet_id):
            raise HTTPException(status_code=404, detail="Dompet tidak ditemukan")
        fields = {}
        if payload.name is not None:
            fields["name"] = payload.name
        if payload.type is not None:
            fields["type"] = payload.type
        if payload.initial_balance is not None:
            fields["initial_balance"] = payload.initial_balance
        if payload.icon is not None:
            fields["icon"] = payload.icon
        if payload.color is not None:
            fields["color"] = payload.color
        if payload.is_active is not None:
            fields["is_active"] = int(payload.is_active)
        if payload.sort_order is not None:
            fields["sort_order"] = payload.sort_order
        if not fields:
            raise HTTPException(status_code=400, detail="Tidak ada field yang diupdate")
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        try:
            conn.execute(
                f"UPDATE wallets SET {set_clause} WHERE id = ?", (*fields.values(), wallet_id)
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail=f"Nama dompet '{payload.name}' sudah digunakan")
        row = _wallet_rows(conn, "WHERE v.id = ?", (wallet_id,)).fetchone()
        return dict(row)


@router.delete("/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Nonaktifkan dompet (soft delete)")
def delete_wallet(wallet_id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT is_active FROM wallets WHERE id = ?", (wallet_id,)
        ).fetchone()
        if row is None or row["is_active"] == 0:
            raise HTTPException(status_code=404, detail="Dompet tidak ditemukan")
        conn.execute("UPDATE wallets SET is_active = 0 WHERE id = ?", (wallet_id,))
