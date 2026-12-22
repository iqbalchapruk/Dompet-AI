"""Tes CRUD dompet (wallets) + saldo dinamis via v_wallet_balances."""

from conftest import client


def _post(c, payload):
    return c.post("/api/wallets", json=payload)


def _balances(c) -> dict[str, int]:
    return {w["name"]: w["current_balance"] for w in c.get("/api/wallets").json()}


def test_create_and_list_wallets():
    with client() as c:
        r = _post(c, {"name": "OVO", "type": "ewallet", "initial_balance": 100000})
        assert r.status_code == 201, r.text
        w = r.json()
        assert w["name"] == "OVO"
        assert w["current_balance"] == 100000

        r2 = c.get("/api/wallets")
        assert r2.status_code == 200
        names = [x["name"] for x in r2.json()]
        assert "Cash" in names
        assert "QRIS" in names  # dari seed.sql


def test_wallet_blank_name_rejected():
    with client() as c:
        r = _post(c, {"name": "   ", "type": "ewallet"})
        assert r.status_code == 422


def test_wallet_unique_name_conflict():
    with client() as c:
        r = _post(c, {"name": "qris", "type": "cash"})
        assert r.status_code == 409, r.text


def test_wallet_update_and_soft_delete():
    with client() as c:
        r = _post(c, {"name": "OVO", "type": "ewallet"})
        wid = r.json()["id"]

        ru = c.patch(f"/api/wallets/{wid}", json={"initial_balance": 50000})
        assert ru.status_code == 200
        assert ru.json()["initial_balance"] == 50000

        rd = c.delete(f"/api/wallets/{wid}")
        assert rd.status_code == 204

        rl = c.get("/api/wallets")
        assert all(w["id"] != wid for w in rl.json())

        rli = c.get("/api/wallets?include_inactive=true")
        assert any(w["id"] == wid and w["is_active"] == 0 for w in rli.json())

        rn = c.delete(f"/api/wallets/{wid}")
        assert rn.status_code == 404


def test_wallet_balance_tracks_transactions_transfer_delete_restore():
    with client() as c:
        wallets = {w["name"]: w["id"] for w in c.get("/api/wallets").json()}
        inc_cat = c.get("/api/categories?kind=income").json()[0]["id"]
        exp_cat = c.get("/api/categories?kind=expense").json()[0]["id"]

        c.patch(f"/api/wallets/{wallets['Cash']}", json={"initial_balance": 100000})

        c.post(
            "/api/transactions",
            json={
                "kind": "income",
                "amount": 5000000,
                "tx_date": "2026-12-01",
                "wallet_id": wallets["Mandiri"],
                "category_id": inc_cat,
            },
        )
        r_exp = c.post(
            "/api/transactions",
            json={
                "kind": "expense",
                "amount": 25000,
                "tx_date": "2026-12-02",
                "wallet_id": wallets["QRIS"],
                "category_id": exp_cat,
            },
        )
        exp_id = r_exp.json()["id"]
        c.post(
            "/api/transactions",
            json={
                "kind": "transfer",
                "amount": 500000,
                "tx_date": "2026-12-03",
                "wallet_id": wallets["Mandiri"],
                "target_wallet_id": wallets["GoPay"],
            },
        )

        bal = _balances(c)
        assert bal["Mandiri"] == 4500000
        assert bal["GoPay"] == 500000
        assert bal["QRIS"] == -25000
        assert bal["Cash"] == 100000
        assert bal["BRImo"] == 0

        # Soft delete mengembalikan saldo QRIS ke 0; restore mengurangi kembali
        assert c.delete(f"/api/transactions/{exp_id}").status_code == 204
        assert _balances(c)["QRIS"] == 0
        assert c.post(f"/api/transactions/{exp_id}/restore").status_code == 200
        assert _balances(c)["QRIS"] == -25000
