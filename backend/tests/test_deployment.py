import asyncio
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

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
    app = create_app(Settings(_env_file=None, allowed_origins=ORIGIN, http_response_timeout_seconds=0.05))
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
