from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.cors import is_allowed_origin


def test_ngrok_origin_policy():
    settings = Settings(database_url="postgresql+psycopg://unused/unused", allow_ngrok_origins=True,
                        allowed_origins=["http://localhost:3000"], _env_file=None)
    for origin in ["https://app.ngrok-free.app", "https://app.ngrok-free.dev",
                   "https://app.ngrok.app", "https://app.ngrok.dev", "https://x.eu.ngrok.io",
                   "https://app.ngrok.pizza", "https://app.ngrok-free.pizza"]:
        assert is_allowed_origin(origin, settings)
    for origin in ["https://ngrok-free.app", "https://app.ngrok-free.app.evil.com",
                   "https://fake-ngrok.app", "http://app.ngrok.app", "https://evil.com"]:
        assert not is_allowed_origin(origin, settings)
    assert is_allowed_origin("http://localhost:3000", settings)
    settings.allow_ngrok_origins = False
    assert not is_allowed_origin("https://app.ngrok-free.app", settings)


def test_cors_preflight_ngrok_and_untrusted_origin(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused/unused")
    monkeypatch.setenv("ALLOW_NGROK_ORIGINS", "true")
    monkeypatch.setenv("ALLOWED_ORIGINS", "[]")
    get_settings.cache_clear()
    from app.main import create_app
    client = TestClient(create_app())
    headers = {"Origin": "https://my-ui.ngrok-free.app", "Access-Control-Request-Method": "POST",
               "Access-Control-Request-Headers": "content-type, x-csrf-token, ngrok-skip-browser-warning"}
    response = client.options("/api/v1/auth/login", headers=headers)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == headers["Origin"]
    assert response.headers["access-control-allow-credentials"] == "true"
    headers["Origin"] = "https://my-ui.ngrok-free.app.evil.com"
    denied = client.options("/api/v1/auth/login", headers=headers)
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers
    get_settings.cache_clear()
