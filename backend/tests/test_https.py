from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

ORIGIN = "https://app.statia.me"


def client() -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, allowed_origins=ORIGIN)), base_url="http://api.statia.me")


def test_http_detras_del_proxy_se_redirige_a_https_sin_ejecutar_la_ruta():
    with client() as api:
        for path in ("/health", f"/projects/{uuid4()}/conversations?x=1"):
            response = api.get(path, headers={"X-Forwarded-Proto": "http"}, follow_redirects=False)
            assert response.status_code == 308
            assert response.headers["location"] == "https://api.statia.me" + path
        escritura = api.post(
            f"/projects/{uuid4()}/conversations", headers={"X-Forwarded-Proto": "http"}, follow_redirects=False
        )
        assert escritura.status_code == 308
        assert "strict-transport-security" not in response.headers


def test_https_detras_del_proxy_atiende_y_envia_hsts():
    with client() as api:
        ok = api.get("/health", headers={"X-Forwarded-Proto": "https"})
        assert ok.status_code == 200
        assert ok.headers["strict-transport-security"] == "max-age=31536000"
        privada = api.get(f"/projects/{uuid4()}/conversations", headers={"X-Forwarded-Proto": "https"})
        assert privada.status_code == 401
        assert privada.headers["strict-transport-security"] == "max-age=31536000"
        cors = api.get("/health", headers={"X-Forwarded-Proto": "https", "Origin": ORIGIN})
        assert cors.headers["access-control-allow-origin"] == ORIGIN
        assert "strict-transport-security" in cors.headers


def test_proto_encadenado_usa_el_primer_valor():
    with client() as api:
        assert (
            api.get("/health", headers={"X-Forwarded-Proto": "http, https"}, follow_redirects=False).status_code == 308
        )
        assert api.get("/health", headers={"X-Forwarded-Proto": "HTTPS"}).status_code == 200


def test_sin_proxy_no_cambia_el_comportamiento_local():
    with client() as api:
        respuesta = api.get("/health", follow_redirects=False)
        assert respuesta.status_code == 200
        assert "strict-transport-security" not in respuesta.headers
