"""Ringkasan bulanan — transfer tidak dihitung sebagai income/expense."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException

from ..config import get_app_timezone
from ..database import get_connection
from ..schemas import CategorySummary, SummaryOut

router = APIRouter()

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _default_month() -> str:
    return datetime.now(ZoneInfo(get_app_timezone())).strftime("%Y-%m")


def _validate_month(month: str) -> str:
    if not _MONTH_RE.fullmatch(month):
        raise HTTPException(status_code=400, detail="month harus berformat YYYY-MM")
    return month


@router.get("", response_model=SummaryOut, summary="Ringkasan transaksi per bulan")
def get_summary(month: str | None = None):
    month = _validate_month(month) if month is not None else _default_month()
    like = f"{month}-%"

    with get_connection(readonly=True) as conn:
        total_income = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE is_deleted = 0 AND kind = 'income' AND tx_date LIKE ?",
            (like,),
        ).fetchone()[0]
        total_expense = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE is_deleted = 0 AND kind = 'expense' AND tx_date LIKE ?",
            (like,),
        ).fetchone()[0]
        total_budget = conn.execute(
            "SELECT COALESCE(SUM(monthly_budget), 0) FROM categories WHERE kind = 'expense' AND is_active = 1"
        ).fetchone()[0]

        rows = conn.execute(
            """SELECT c.id, c.name, c.icon, c.color,
                      COALESCE(SUM(t.amount), 0) AS spent,
                      c.monthly_budget AS budget
                 FROM categories c
                 LEFT JOIN transactions t
                   ON t.category_id = c.id
                  AND t.kind = 'expense'
                  AND t.is_deleted = 0
                  AND t.tx_date LIKE ?
                WHERE c.kind = 'expense' AND (c.is_active = 1 OR t.id IS NOT NULL)
                GROUP BY c.id
                ORDER BY c.sort_order, c.name""",
            (like,),
        ).fetchall()

    by_category = []
    for r in rows:
        spent = r["spent"]
        budget = r["budget"]
        percent = round(spent * 100.0 / budget, 1) if budget > 0 else None
        by_category.append(
            CategorySummary(
                id=r["id"],
                name=r["name"],
                icon=r["icon"],
                color=r["color"],
                spent=spent,
                budget=budget,
                percent=percent,
            )
        )

    return SummaryOut(
        month=month,
        total_income=total_income,
        total_expense=total_expense,
        total_budget=total_budget,
        remaining_budget=total_budget - total_expense,
        net=total_income - total_expense,
        by_category=by_category,
    )
