"""Regresiones en las rutas de ingesta y registros con Storage controlado."""

import asyncio
import logging
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from test_chat_api import MemoryStore

from app.core.auth import Identity, authenticated
from app.core.config import Settings
from app.main import create_app
from app.services import row_pages
from app.services.columnar import SCHEMA_VERSION


@pytest.mark.parametrize(
    ("data", "diagnostic"),
    [
        (b"codigo,medida\n", "no contiene registros"),
        ("\n\ncodigo|medida\n|\n".encode("utf-16-be"), "no contiene registros"),
        (b"%PDF-1.7\nsegundo renglon\n", "datos binarios"),
        (b"codigo,medida\n1,x\n2,\x00\xff\n", "datos binarios"),
    ],
)
def test_subida_invalida_rechazada_antes_de_registrar_o_subir(data, diagnostic):
    store = MemoryStore()
    app = create_app(
        Settings(
            _env_file=None,
            ingest_wait_seconds=0,
            legacy_chat=False,
            openai_terra_enabled=True,
            openai_api_key="sintetica",
        )
    )
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    with TestClient(app) as client:
        base = f"/projects/{store.project_id}"
        conversation = client.post(base + "/conversations", json={}).json()["id"]
        response = client.post(f"{base}/conversations/{conversation}/files", files={"file": ("datos.csv", data)})
    assert response.status_code == 422 and diagnostic in response.json()["detail"]
    assert not store.objects and not store.data["project_files"] and not store.data["conversation_files"]
    assert not app.state.ingestions


def test_pagina_en_cache_evade_el_cerrojo_y_respeta_la_version_y_el_acceso(monkeypatch):
    store = MemoryStore()
    app = create_app(Settings(_env_file=None))
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    fid = str(uuid4())
    entry = {"sheet": None, "sha256": "a" * 64, "header_row": None}
    file = {
        "id": fid,
        "project_id": store.project_id,
        "file_type": "csv",
        "file_role": "dataset",
        "metadata": {
            "ingestion": {"status": "listo"},
            "content_sha256": "origen",
            "derived": {"schema_version": SCHEMA_VERSION, "source_sha256": "origen", "tables": [entry]},
        },
    }
    store.data["project_files"].append(file)
    offsets = []

    @asynccontextmanager
    async def opened(*args):
        async def table(*args):
            return {"path": "derivado"}

        yield table

    async def calculate(job, **options):
        offset = job["offset"]
        offsets.append(offset)
        await asyncio.sleep(0)
        return {
            "columns": ["id"],
            "rows": [[str(offset + 1)]],
            "offset": offset,
            "limit": job["limit"],
            "total_rows": 2,
            "has_more": offset == 0,
            "sheet": None,
        }

    async def check():
        path = f"/projects/{store.project_id}/files/{fid}/rows?limit=1"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://testserver") as client:
            first, concurrent = await asyncio.gather(client.get(path), client.get(path))
            assert first.json() == concurrent.json() and offsets == [0]
            async with app.state.profile_lock:
                hit = await asyncio.wait_for(client.get(path), 1)
                assert first.content == hit.content and "no-store" in hit.headers["Cache-Control"]
            second = await client.get(path + "&offset=1")
            assert second.json()["rows"] == [["2"]] and offsets == [0, 1]
            entry["sha256"] = "b" * 64
            assert (await client.get(path)).status_code == 200 and offsets == [0, 1, 0]
            store.data["project_files"].clear()
            assert (await client.get(path)).status_code == 404 and offsets == [0, 1, 0]

    monkeypatch.setattr(row_pages, "opened_tables", opened)
    monkeypatch.setattr(row_pages, "run_calculation", calculate)
    asyncio.run(check())


def test_cache_de_paginas_acotada_y_con_eviction_lru(monkeypatch):
    monkeypatch.setattr(row_pages, "MAX_BYTES", 8)
    cache = row_pages.RowPages()
    cache.put("uno", b"1234")
    cache.put("dos", b"5678")
    assert cache.get("uno") == b"1234"
    cache.put("tres", b"01")
    cache.put("excede", b"123456789")
    assert cache.get("dos") is None and cache.get("excede") is None
    assert cache.size == 6 and cache.get("uno") == b"1234"


def test_sonda_rss_solo_registra_solicitudes_marcadas_sin_datos_privados(caplog):
    marker = uuid4().hex
    app = create_app(Settings(_env_file=None, qa_memory_logs=True))
    with TestClient(app) as client, caplog.at_level(logging.INFO, logger="uvicorn.error"):
        assert client.get("/health").status_code == 200
        assert client.get("/health", headers={"X-Statia-QA-Memory": "malformado"}).status_code == 200
        response = client.get("/health", headers={"X-Statia-QA-Memory": marker})
    samples = [r.message for r in caplog.records if r.message.startswith("statia_qa_memory")]
    assert len(samples) == 1
    assert samples[0].startswith(f"statia_qa_memory id={marker} rss_bytes=")
    assert int(samples[0].split("rss_bytes=")[1].split()[0]) > 0
    assert marker not in response.text
