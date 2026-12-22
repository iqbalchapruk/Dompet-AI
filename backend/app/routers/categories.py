"""CRUD kategori — UNIQUE(name, kind), soft-delete via is_active."""

import sqlite3

from fastapi import APIRouter, HTTPException, status

from ..database import get_connection
from ..schemas import CategoryCreate, CategoryKind, CategoryOut, CategoryUpdate

router = APIRouter()


@router.get("", response_model=list[CategoryOut], summary="List kategori")
def list_categories(kind: CategoryKind | None = None, include_inactive: bool = False):
    with get_connection(readonly=True) as conn:
        if kind and include_inactive:
            rows = conn.execute(
                "SELECT * FROM categories WHERE kind = ? ORDER BY sort_order, name",
                (kind,),
            ).fetchall()
        elif kind:
            rows = conn.execute(
                "SELECT * FROM categories WHERE kind = ? AND is_active = 1 ORDER BY sort_order, name",
                (kind,),
            ).fetchall()
        elif include_inactive:
            rows = conn.execute(
                "SELECT * FROM categories ORDER BY kind, sort_order, name"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM categories WHERE is_active = 1 ORDER BY kind, sort_order, name"
            ).fetchall()
        return [dict(r) for r in rows]


@router.post(
    "",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah kategori baru",
)
def create_category(payload: CategoryCreate):
    with get_connection() as conn:
        try:
            cur = conn.execute(
                """INSERT INTO categories (name, kind, monthly_budget, icon, color, is_active, sort_order)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    payload.name,
                    payload.kind,
                    payload.monthly_budget,
                    payload.icon,
                    payload.color,
                    int(payload.is_active),
                    payload.sort_order,
                ),
            )
            cid = cur.lastrowid
        except sqlite3.IntegrityError:  # UNIQUE(name, kind)
            raise HTTPException(
                status_code=409,
                detail=f"Kategori '{payload.name}' ({payload.kind}) sudah ada",
            )
        row = conn.execute("SELECT * FROM categories WHERE id = ?", (cid,)).fetchone()
        return dict(row)


@router.patch("/{category_id}", response_model=CategoryOut, summary="Edit kategori")
def update_category(category_id: int, payload: CategoryUpdate):
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT * FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Kategori tidak ditemukan")

        if payload.kind is not None and payload.kind != existing["kind"]:
            in_use = conn.execute(
                "SELECT 1 FROM transactions WHERE category_id = ? AND is_deleted = 0 LIMIT 1",
                (category_id,),
            ).fetchone()
            if in_use is not None:
                raise HTTPException(
                    status_code=409,
                    detail="Kategori tidak bisa diubah jenisnya karena masih dipakai transaksi",
                )

        fields = {}
        if payload.name is not None:
            fields["name"] = payload.name
        if payload.kind is not None:
            fields["kind"] = payload.kind
        if payload.monthly_budget is not None:
            fields["monthly_budget"] = payload.monthly_budget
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

        effective_name = payload.name or existing["name"]
        effective_kind = payload.kind or existing["kind"]
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        try:
            conn.execute(
                f"UPDATE categories SET {set_clause} WHERE id = ?",
                (*fields.values(), category_id),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail=f"Kategori '{effective_name}' ({effective_kind}) sudah digunakan",
            )
        row = conn.execute(
            "SELECT * FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        return dict(row)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Nonaktifkan kategori (soft delete)",
)
def delete_category(category_id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT is_active FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        if row is None or row["is_active"] == 0:
            raise HTTPException(status_code=404, detail="Kategori tidak ditemukan")
        conn.execute(
            "UPDATE categories SET is_active = 0 WHERE id = ?", (category_id,)
        )
