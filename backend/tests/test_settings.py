"""Tes endpoint pengaturan LLM runtime (/api/settings/llm) — fallback .env, masking, override DB, reset, test, dan auth."""

from app.routers import settings as settings_router
from conftest import client


def test_llm_settings_env_fallback_and_masking(monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-secret-9999")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("VISION_MODEL", "gemini-2.5-flash")

    with client() as c:
        r = c.get("/api/settings/llm")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["source"] == "env"
        assert data["has_api_key"] is True
        assert data["has_db_overrides"] is False
        assert data["api_key_masked"] == "sk-e...9999"
        assert "sk-env-secret-9999" not in r.text  # raw key tidak pernah bocor


def test_llm_settings_put_keeps_existing_key_updates_health_and_reset(monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("VISION_MODEL", "gemini-2.5-flash")

    with client() as c:
        # Awalnya belum terkonfigurasi
        assert c.get("/api/health").json()["llm"]["configured"] is False

        # Simpan override penuh ke DB
        r_put = c.put(
            "/api/settings/llm",
            json={
                "base_url": "https://custom.example.com/v1/",
                "api_key": "sk-custom-key-abcd",
                "llm_model": "gpt-4o-mini",
                "vision_model": "gpt-4o",
            },
        )
        assert r_put.status_code == 200, r_put.text
        data = r_put.json()
        assert data["base_url"] == "https://custom.example.com/v1"
        assert data["source"] == "db"
        assert data["has_api_key"] is True
        assert data["api_key_masked"] == "sk-c...abcd"
        assert data["has_db_overrides"] is True
        assert "sk-custom-key-abcd" not in r_put.text

        # /api/health langsung mencerminkan override DB
        h = c.get("/api/health").json()
        assert h["llm"]["configured"] is True
        assert h["llm"]["model"] == "gpt-4o-mini"
        assert h["llm"]["vision_model"] == "gpt-4o"
        assert h["llm"]["source"] == "db"

        # Update model saja (tanpa kirim api_key) tidak menghapus key tersimpan
        r_put2 = c.put("/api/settings/llm", json={"vision_model": "gemini-2.5-pro"})
        assert r_put2.status_code == 200
        assert r_put2.json()["api_key_masked"] == "sk-c...abcd"
        assert r_put2.json()["vision_model"] == "gemini-2.5-pro"

        # Clear key saja
        r_clear = c.put("/api/settings/llm", json={"clear_api_key": True})
        assert r_clear.status_code == 200
        assert r_clear.json()["has_api_key"] is False
        assert r_clear.json()["api_key_masked"] is None

        # Reset seluruh override kembali ke .env
        r_reset = c.delete("/api/settings/llm")
        assert r_reset.status_code == 200
        reset_data = r_reset.json()
        assert reset_data["base_url"].rstrip("/") == "https://generativelanguage.googleapis.com/v1beta/openai"
        assert reset_data["llm_model"] == "gemini-2.5-flash"
        assert reset_data["has_db_overrides"] is False


def test_llm_settings_rejects_invalid_base_url():
    with client() as c:
        assert c.put("/api/settings/llm", json={"base_url": "ftp://bad"}).status_code == 422
        assert c.put("/api/settings/llm", json={"base_url": "generativelanguage.googleapis.com"}).status_code == 422


def test_llm_settings_test_endpoint(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-probe-1234")
    monkeypatch.setattr(
        settings_router,
        "probe_fn",
        lambda url, key, model, timeout: f"OK from {model}",
    )

    with client() as c:
        r = c.post("/api/settings/llm/test", json={})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["ok"] is True
        assert data["reply"] == "OK from gemini-3.5-flash-lite"

        # Simulasi error provider
        def _boom(*_a):
            raise RuntimeError("boom")

        monkeypatch.setattr(settings_router, "probe_fn", _boom)
        r_err = c.post("/api/settings/llm/test", json={})
        assert r_err.status_code == 200
        assert r_err.json()["ok"] is False
        assert "RuntimeError" in r_err.json()["error"]


def test_llm_settings_requires_access_token(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_TOKEN", "secret-token")
    with client() as c:
        assert c.get("/api/settings/llm").status_code == 401
        assert c.put("/api/settings/llm", json={"llm_model": "x"}).status_code == 401
        assert c.delete("/api/settings/llm").status_code == 401
        assert c.post("/api/settings/llm/test", json={}).status_code == 401
        assert (
            c.get("/api/settings/llm", headers={"Authorization": "Bearer secret-token"}).status_code
            == 200
        )
