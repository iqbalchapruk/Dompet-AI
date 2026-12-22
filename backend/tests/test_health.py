"""Tes GET /api/health."""

from conftest import client


def test_health(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with client() as c:
        r = c.get("/api/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["db_schema_version"] == "2"
        assert "llm" in body
        assert body["llm"]["configured"] is False
        assert "model" in body["llm"]
        assert "vision_model" in body["llm"]


def test_health_llm_placeholder_not_configured(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "your_api_key_here")
    with client() as c:
        body = c.get("/api/health").json()
        assert body["llm"]["configured"] is False


def test_health_llm_configured_when_key_set(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-valid-key")
    with client() as c:
        body = c.get("/api/health").json()
        assert body["llm"]["configured"] is True
