"""Tes CRUD kategori — UNIQUE(name, kind), soft-delete, dan proteksi ubah kind."""

from conftest import client


def _post(c, payload):
    return c.post("/api/categories", json=payload)


def test_create_and_list_categories():
    with client() as c:
        r = _post(c, {"name": "Hiburan", "kind": "expense", "monthly_budget": 200000})
        assert r.status_code == 201, r.text
        assert r.json()["kind"] == "expense"

        r2 = c.get("/api/categories?kind=expense")
        assert r2.status_code == 200
        names = [x["name"] for x in r2.json()]
        assert "Makan & Minum" in names
        assert "Lainnya" in names

        r3 = c.get("/api/categories?kind=income")
        assert any(x["name"] == "Lainnya" for x in r3.json())

        # Query kind invalid ditolak 422
        assert c.get("/api/categories?kind=typo").status_code == 422


def test_category_blank_name_rejected():
    with client() as c:
        assert _post(c, {"name": "   ", "kind": "expense"}).status_code == 422


def test_category_unique_per_kind():
    with client() as c:
        # 'Pendapatan' belum ada di seed — expense & income (kind beda) sama-sama boleh
        r_exp = _post(c, {"name": "Pendapatan", "kind": "expense"})
        assert r_exp.status_code == 201, r_exp.text
        r_dup = _post(c, {"name": "Pendapatan", "kind": "expense"})
        assert r_dup.status_code == 409, r_dup.text
        r_inc = _post(c, {"name": "Pendapatan", "kind": "income"})
        assert r_inc.status_code == 201, r_inc.text


def test_category_patch_kind_blocked_when_in_use_and_conflict_message():
    with client() as c:
        wid = c.get("/api/wallets").json()[0]["id"]
        exp_cats = c.get("/api/categories?kind=expense").json()
        lainnya_exp = next(x for x in exp_cats if x["name"] == "Lainnya")

        # Ubah kind kategori yang belum dipakai tapi bentrok UNIQUE ('Lainnya' sudah ada di income)
        r_conflict = c.patch(
            f"/api/categories/{lainnya_exp['id']}", json={"kind": "income"}
        )
        assert r_conflict.status_code == 409
        assert "None" not in r_conflict.json()["detail"]
        assert "Lainnya" in r_conflict.json()["detail"]

        # Buat transaksi memakai kategori tersebut -> ubah kind ditolak karena sedang dipakai
        c.post(
            "/api/transactions",
            json={
                "kind": "expense",
                "amount": 10000,
                "tx_date": "2026-12-10",
                "wallet_id": wid,
                "category_id": lainnya_exp["id"],
            },
        )
        r_in_use = c.patch(
            f"/api/categories/{lainnya_exp['id']}", json={"kind": "income"}
        )
        assert r_in_use.status_code == 409
        assert "dipakai transaksi" in r_in_use.json()["detail"]


def test_category_soft_delete():
    with client() as c:
        r = _post(c, {"name": "Hiburan", "kind": "expense"})
        cid = r.json()["id"]

        rd = c.delete(f"/api/categories/{cid}")
        assert rd.status_code == 204

        ra = c.get("/api/categories")
        assert all(x["id"] != cid for x in ra.json())

        ri = c.get("/api/categories?include_inactive=true")
        assert any(x["id"] == cid and x["is_active"] == 0 for x in ri.json())

        rn = c.delete(f"/api/categories/{cid}")
        assert rn.status_code == 404
