import asyncio
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.auth import CurrentUser
from app.core.config import Settings
from app.main import create_app
from app.services.supabase import SupabaseStore

ORIGIN = "https://app.statia.me"


def test_heroku_health_auth_and_cors():
    app = create_app(Settings(_env_file=None, allowed_origins=ORIGIN, api_docs_enabled=False))
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        project = f"/projects/{uuid4()}"
        for path in ("/files", "/chat-analyses", "/conversations", "/research-context"):
            assert client.get(project + path).status_code == 401
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404
        headers = {"Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"}
        allowed = client.options(project + "/files", headers={**headers, "Origin": ORIGIN})
        assert allowed.status_code == 200
        assert allowed.headers["Access-Control-Allow-Origin"] == ORIGIN
        denied = client.options(project + "/files", headers={**headers, "Origin": "https://otro.example.org"})
        assert denied.status_code == 400
        assert "Access-Control-Allow-Origin" not in denied.headers


def test_heroku_timeout_cancels_work_and_returns_a_cors_error():
    app = create_app(Settings(_env_file=None, allowed_origins=ORIGIN, http_response_timeout_seconds=1))
    finished = []

    @app.get("/lento")
    async def slow():
        try:
            await asyncio.sleep(10)
        finally:
            finished.append(True)

    with TestClient(app) as client:
        result = client.get("/lento", headers={"Origin": ORIGIN})
        assert result.status_code == 504
        assert "tardó demasiado" in result.json()["detail"]
        assert result.headers["Access-Control-Allow-Origin"] == ORIGIN
        assert finished == [True]
        assert client.get("/health").status_code == 200


@pytest.mark.parametrize("auth_status", [401, 403, None])
def test_only_identity_errors_are_mapped_to_session_expired(monkeypatch, auth_status):
    async def user(_store):
        if auth_status is not None:
            raise HTTPException(auth_status, "Credencial rechazada")
        return {"id": str(uuid4())}

    monkeypatch.setattr(SupabaseStore, "user", user)
    app = create_app(Settings(_env_file=None, supabase_url="https://example.test", supabase_publishable_key="publica"))

    @app.get("/permiso")
    async def permission(_identity: CurrentUser):
        raise HTTPException(403, "No tienes permiso.")

    with TestClient(app) as client:
        result = client.get("/permiso", headers={"Authorization": "Bearer token-de-prueba"})

    if auth_status is None:
        assert result.status_code == 403
        assert result.json()["detail"] == "No tienes permiso."
    else:
        assert result.status_code == 401
        assert result.json()["detail"] == "Tu sesión venció. Vuelve a iniciar sesión."
