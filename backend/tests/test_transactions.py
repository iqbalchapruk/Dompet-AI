"""Tes CRUD transaksi — aturan lintas kolom, null clearing, FK, soft delete, restore."""

from conftest import client


def _wallet_ids(c) -> list[int]:
    return [w["id"] for w in c.get("/api/wallets").json()]


def _category_id(c, kind: str = "expense") -> int:
    return c.get(f"/api/categories?kind={kind}").json()[0]["id"]


def _post_tx(c, payload):
    return c.post("/api/transactions", json=payload)


def test_create_expense_and_income():
    with client() as c:
        wid = _wallet_ids(c)[0]
        cid = _category_id(c, "expense")
        r = _post_tx(
            c,
            {
                "kind": "expense",
                "amount": 25000,
                "tx_date": "2026-12-20",
                "tx_time": "08:30",
                "category_id": cid,
                "wallet_id": wid,
                "merchant": "Warung",
                "note": "Makan siang",
                "source": "manual",
            },
        )
        assert r.status_code == 201, r.text
        tx = r.json()
        assert tx["amount"] == 25000
        assert tx["wallet_id"] == wid
        assert tx["target_wallet_id"] is None

        r2 = _post_tx(
            c,
            {
                "kind": "income",
                "amount": 5000000,
                "tx_date": "2026-12-20",
                "category_id": _category_id(c, "income"),
                "wallet_id": wid,
            },
        )
        assert r2.status_code == 201


def test_invalid_tx_time_and_category_kind_mismatch():
    with client() as c:
        wid = _wallet_ids(c)[0]
        exp_cid = _category_id(c, "expense")
        inc_cid = _category_id(c, "income")

        for bad_time in ("99:99", "24:00", "12:60", "8:00"):
            r_time = _post_tx(
                c,
                {
                    "kind": "expense",
                    "amount": 10000,
                    "tx_date": "2026-12-20",
                    "tx_time": bad_time,
                    "wallet_id": wid,
                    "category_id": exp_cid,
                },
            )
            assert r_time.status_code == 422, bad_time

        # Expense memakai kategori income -> 400
        r_mismatch1 = _post_tx(
            c,
            {
                "kind": "expense",
                "amount": 10000,
                "tx_date": "2026-12-20",
                "wallet_id": wid,
                "category_id": inc_cid,
            },
        )
        assert r_mismatch1.status_code == 400

        # Income memakai kategori expense -> 400
        r_mismatch2 = _post_tx(
            c,
            {
                "kind": "income",
                "amount": 10000,
                "tx_date": "2026-12-20",
                "wallet_id": wid,
                "category_id": exp_cid,
            },
        )
        assert r_mismatch2.status_code == 400


def test_transfer_rules_and_incoming_wallet_filter():
    with client() as c:
        wid1, wid2 = _wallet_ids(c)[:2]

        # Transfer ke dompet yang sama ditolak
        rr = _post_tx(
            c,
            {
                "kind": "transfer",
                "amount": 10000,
                "tx_date": "2026-12-20",
                "wallet_id": wid1,
                "target_wallet_id": wid1,
            },
        )
        assert rr.status_code == 400, rr.text

        # Transfer dengan category_id ditolak
        rr = _post_tx(
            c,
            {
                "kind": "transfer",
                "amount": 10000,
                "tx_date": "2026-12-20",
                "wallet_id": wid1,
                "target_wallet_id": wid2,
                "category_id": 1,
            },
        )
        assert rr.status_code == 400, rr.text

        # Transfer valid
        rr = _post_tx(
            c,
            {
                "kind": "transfer",
                "amount": 10000,
                "tx_date": "2026-12-20",
                "wallet_id": wid1,
                "target_wallet_id": wid2,
            },
        )
        assert rr.status_code == 201, rr.text
        tx = rr.json()
        assert tx["category_id"] is None

        # Filter wallet_id mencakup transfer keluar (wid1) maupun masuk (wid2)
        assert any(t["id"] == tx["id"] for t in c.get(f"/api/transactions?wallet_id={wid1}").json())
        assert any(t["id"] == tx["id"] for t in c.get(f"/api/transactions?wallet_id={wid2}").json())


def test_expense_with_target_wallet_rejected():
    with client() as c:
        wid = _wallet_ids(c)[0]
        cid = _category_id(c, "expense")
        rr = _post_tx(
            c,
            {
                "kind": "expense",
                "amount": 10000,
                "tx_date": "2026-12-20",
                "category_id": cid,
                "wallet_id": wid,
                "target_wallet_id": wid,
            },
        )
        assert rr.status_code == 400, rr.text


def test_list_transactions_filters_and_validation():
    with client() as c:
        wid = _wallet_ids(c)[0]
        cid = _category_id(c, "expense")
        _post_tx(
            c,
            {
                "kind": "expense",
                "amount": 10000,
                "tx_date": "2026-12-05",
                "tx_time": "09:00",
                "category_id": cid,
                "wallet_id": wid,
            },
        )
        r_late = _post_tx(
            c,
            {
                "kind": "expense",
                "amount": 20000,
                "tx_date": "2026-12-05",
                "tx_time": "15:30",
                "category_id": cid,
                "wallet_id": wid,
            },
        )

        r = c.get("/api/transactions?month=2026-12")
        assert r.status_code == 200
        assert len(r.json()) == 2
        # Deterministik: tx_time lebih baru muncul lebih dulu
        assert r.json()[0]["id"] == r_late.json()["id"]

        assert len(c.get("/api/transactions?month=2026-11").json()) == 0
        assert len(c.get(f"/api/transactions?category_id={cid}").json()) == 2
        assert len(c.get("/api/transactions?limit=1").json()) == 1

        # Validasi query month, kind, needs_review
        assert c.get("/api/transactions?month=2026-1").status_code == 400
        assert c.get("/api/transactions?month=%").status_code == 400
        assert c.get("/api/transactions?kind=unknown").status_code == 422
        assert c.get("/api/transactions?needs_review=5").status_code == 422


def test_update_transaction_null_clearing_and_fk_validation():
    with client() as c:
        wid1, wid2 = _wallet_ids(c)[:2]
        exp_cid = _category_id(c, "expense")
        inc_cid = _category_id(c, "income")
        r = _post_tx(
            c,
            {
                "kind": "expense",
                "amount": 10000,
                "tx_date": "2026-12-05",
                "tx_time": "10:00",
                "merchant": "Kafe",
                "note": "kopi",
                "category_id": exp_cid,
                "wallet_id": wid1,
            },
        )
        tid = r.json()["id"]

        # Update biasa
        ru = c.patch(f"/api/transactions/{tid}", json={"amount": 15000, "note": "diubah"})
        assert ru.status_code == 200
        assert ru.json()["amount"] == 15000
        assert ru.json()["note"] == "diubah"

        # Mengosongkan field nullable ke null
        rclear = c.patch(
            f"/api/transactions/{tid}",
            json={"note": None, "merchant": None, "tx_time": None},
        )
        assert rclear.status_code == 200
        assert rclear.json()["note"] is None
        assert rclear.json()["merchant"] is None
        assert rclear.json()["tx_time"] is None

        # Explicit null pada field non-nullable -> 400
        assert c.patch(f"/api/transactions/{tid}", json={"amount": None}).status_code == 400

        # FK invalid -> 400 (bukan 500)
        assert c.patch(f"/api/transactions/{tid}", json={"wallet_id": 999999}).status_code == 400
        assert c.patch(f"/api/transactions/{tid}", json={"category_id": 999999}).status_code == 400

        # Ganti kategori ke kind yang tidak cocok -> 400
        assert c.patch(f"/api/transactions/{tid}", json={"category_id": inc_cid}).status_code == 400

        # Ubah ke transfer tanpa mengosongkan category_id / target_wallet_id -> 400
        assert c.patch(f"/api/transactions/{tid}", json={"kind": "transfer"}).status_code == 400

        # Konversi expense -> transfer dengan category_id: null eksplisit -> 200
        r_to_trf = c.patch(
            f"/api/transactions/{tid}",
            json={
                "kind": "transfer",
                "target_wallet_id": wid2,
                "category_id": None,
            },
        )
        assert r_to_trf.status_code == 200, r_to_trf.text
        assert r_to_trf.json()["kind"] == "transfer"
        assert r_to_trf.json()["category_id"] is None
        assert r_to_trf.json()["target_wallet_id"] == wid2

        # Konversi transfer -> expense dengan target_wallet_id: null eksplisit -> 200
        r_to_exp = c.patch(
            f"/api/transactions/{tid}",
            json={
                "kind": "expense",
                "target_wallet_id": None,
                "category_id": exp_cid,
            },
        )
        assert r_to_exp.status_code == 200, r_to_exp.text
        assert r_to_exp.json()["kind"] == "expense"
        assert r_to_exp.json()["target_wallet_id"] is None
        assert r_to_exp.json()["category_id"] == exp_cid


def test_soft_delete_and_restore():
    with client() as c:
        wid = _wallet_ids(c)[0]
        cid = _category_id(c, "expense")
        r = _post_tx(
            c,
            {
                "kind": "expense",
                "amount": 70000,
                "tx_date": "2026-12-01",
                "category_id": cid,
                "wallet_id": wid,
            },
        )
        tid = r.json()["id"]

        rd = c.delete(f"/api/transactions/{tid}")
        assert rd.status_code == 204

        rl = c.get("/api/transactions")
        assert all(t["id"] != tid for t in rl.json())

        rr = c.post(f"/api/transactions/{tid}/restore")
        assert rr.status_code == 200
        assert rr.json()["is_deleted"] == 0

        rn = c.post(f"/api/transactions/{tid}/restore")
        assert rn.status_code == 404

        # Hapus ulang tetap hilang dari list aktif
        c.delete(f"/api/transactions/{tid}")
        assert all(t["id"] != tid for t in c.get("/api/transactions").json())


def test_delete_nonexistent():
    with client() as c:
        assert c.delete("/api/transactions/999999").status_code == 404
