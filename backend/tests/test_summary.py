"""Tes GET /api/summary — agregasi bulanan, pengecualian transfer, dan kategori nonaktif."""

from conftest import client


def test_summary_monthly_aggregation_and_exclusions():
    with client() as c:
        wallets = {w["name"]: w["id"] for w in c.get("/api/wallets").json()}
        exp_cats = {x["name"]: x for x in c.get("/api/categories?kind=expense").json()}
        inc_cats = {x["name"]: x for x in c.get("/api/categories?kind=income").json()}

        # Pemasukan Desember
        c.post(
            "/api/transactions",
            json={
                "kind": "income",
                "amount": 5000000,
                "tx_date": "2026-12-01",
                "wallet_id": wallets["Mandiri"],
                "category_id": inc_cats["Gaji"]["id"],
            },
        )
        # Pengeluaran Desember (Ngopi: 70rb/350rb = 20%, Lainnya: 30rb/0 = None)
        c.post(
            "/api/transactions",
            json={
                "kind": "expense",
                "amount": 70000,
                "tx_date": "2026-12-05",
                "wallet_id": wallets["QRIS"],
                "category_id": exp_cats["Ngopi"]["id"],
            },
        )
        c.post(
            "/api/transactions",
            json={
                "kind": "expense",
                "amount": 30000,
                "tx_date": "2026-12-06",
                "wallet_id": wallets["Cash"],
                "category_id": exp_cats["Lainnya"]["id"],
            },
        )
        # Transfer (tidak boleh masuk total_income / total_expense)
        c.post(
            "/api/transactions",
            json={
                "kind": "transfer",
                "amount": 1000000,
                "tx_date": "2026-12-07",
                "wallet_id": wallets["Mandiri"],
                "target_wallet_id": wallets["GoPay"],
            },
        )
        # Transaksi dihapus (tidak boleh dihitung)
        r_del = c.post(
            "/api/transactions",
            json={
                "kind": "expense",
                "amount": 999999,
                "tx_date": "2026-12-08",
                "wallet_id": wallets["QRIS"],
                "category_id": exp_cats["Makan & Minum"]["id"],
            },
        )
        assert c.delete(f"/api/transactions/{r_del.json()['id']}").status_code == 204
        # Transaksi bulan lain (tidak boleh dihitung di 2026-12)
        c.post(
            "/api/transactions",
            json={
                "kind": "expense",
                "amount": 500000,
                "tx_date": "2026-11-25",
                "wallet_id": wallets["Cash"],
                "category_id": exp_cats["Belanja"]["id"],
            },
        )

        r = c.get("/api/summary?month=2026-12")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["month"] == "2026-12"
        assert data["total_income"] == 5000000
        assert data["total_expense"] == 100000
        assert data["total_budget"] == 3450000
        assert data["remaining_budget"] == 3350000
        assert data["net"] == 4900000

        by_cat = {item["name"]: item for item in data["by_category"]}
        assert by_cat["Ngopi"]["spent"] == 70000
        assert by_cat["Ngopi"]["budget"] == 350000
        assert by_cat["Ngopi"]["percent"] == 20.0
        assert by_cat["Lainnya"]["spent"] == 30000
        assert by_cat["Lainnya"]["budget"] == 0
        assert by_cat["Lainnya"]["percent"] is None
        assert by_cat["Belanja"]["spent"] == 0


def test_summary_keeps_deactivated_category_with_spending():
    with client() as c:
        wid = c.get("/api/wallets").json()[0]["id"]
        cid = c.post(
            "/api/categories",
            json={"name": "Sementara", "kind": "expense", "monthly_budget": 100000},
        ).json()["id"]
        c.post(
            "/api/transactions",
            json={
                "kind": "expense",
                "amount": 45000,
                "tx_date": "2026-12-12",
                "wallet_id": wid,
                "category_id": cid,
            },
        )
        # Nonaktifkan kategori setelah ada pengeluaran di 2026-12
        assert c.delete(f"/api/categories/{cid}").status_code == 204

        data = c.get("/api/summary?month=2026-12").json()
        assert data["total_expense"] == 45000
        assert data["total_budget"] == 3450000  # hanya kategori aktif
        by_cat = {item["name"]: item for item in data["by_category"]}
        assert "Sementara" in by_cat
        assert by_cat["Sementara"]["spent"] == 45000

        # Bulan kosong tidak memunculkan kategori nonaktif
        data_jan = c.get("/api/summary?month=2027-01").json()
        assert all(item["name"] != "Sementara" for item in data_jan["by_category"])


def test_summary_invalid_month_rejected():
    with client() as c:
        assert c.get("/api/summary?month=2026-1").status_code == 400
        assert c.get("/api/summary?month=2026-13").status_code == 400
        assert c.get("/api/summary?month=%").status_code == 400
