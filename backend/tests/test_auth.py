"""Tes autentikasi Bearer token (APP_ACCESS_TOKEN)."""

from conftest import client


def test_auth_disabled_when_token_empty(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_TOKEN", "")
    with client() as c:
        assert c.get("/api/wallets").status_code == 200
        assert c.get("/api/health").status_code == 200


def test_auth_enforced_when_token_set(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_TOKEN", "rahasia-uji-123")
    with client() as c:
        # /api/health tetap publik
        assert c.get("/api/health").status_code == 200

        # Endpoint terproteksi menolak tanpa token / token salah
        for url in (
            "/api/wallets",
            "/api/categories",
            "/api/transactions",
            "/api/summary",
        ):
            r_missing = c.get(url)
            assert r_missing.status_code == 401, url
            assert r_missing.headers.get("www-authenticate") == "Bearer"

            r_wrong = c.get(url, headers={"Authorization": "Bearer salah"})
            assert r_wrong.status_code == 401, url

            r_ok = c.get(url, headers={"Authorization": "Bearer rahasia-uji-123"})
            assert r_ok.status_code == 200, url
