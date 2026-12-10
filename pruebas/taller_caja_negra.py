"""Entradas límite a la ingesta real y al contrato HTTP local de contexto."""

import json

import pytest
from app.core.config import Settings
from app.services.ingestion_worker import inspect_in_child
from fastapi import HTTPException
from test_chat_api import api  # noqa: F401


def ingest(tmp_path, data, name="entrada.csv", **limits):
    path = tmp_path / name
    path.write_bytes(data)
    try:
        return inspect_in_child(name, path, Settings(_env_file=None, **limits), tmp_path)
    finally:
        assert path.read_bytes() == data


def test_vacio(tmp_path):
    with pytest.raises(HTTPException) as error:
        ingest(tmp_path, b"")
    print(f"Entrada de 0 bytes → {error.value.status_code}: {error.value.detail}")
    assert error.value.status_code == 422 and "vacío" in error.value.detail


def test_encabezados(tmp_path):
    try:
        result = ingest(tmp_path, b"codigo,medida\n")
    except HTTPException as error:
        print(f"CSV con encabezados sin registros → {error.status_code}: {error.detail}")
        assert error.status_code == 422 and "registros" in error.detail
    else:
        print(f"CSV con encabezados sin registros → {result.get('original_only')}")
        assert "registros" in result["original_only"]["reason"] and "profile" not in result


def test_extension_engañosa(tmp_path):
    with pytest.raises(HTTPException) as error:
        ingest(tmp_path, b"%PDF-1.7\n\x00\x07\x1f\x00\x02\x00BX\n", "parece-tabla.csv")
    print(f"Contenido binario con extensión CSV → {error.value.status_code}: {error.value.detail}")
    assert error.value.status_code == 422 and "binarios" in error.value.detail


def test_columnas_duplicadas(tmp_path):
    profile = ingest(tmp_path, b"puntaje,puntaje,puntaje\n11,17,23\n13,19,29\n")
    names = [col["name"] for col in profile["profile"]["columns"]]
    print(f"Nombres derivados: {names}. Notas: {profile['warnings']}")
    assert names == ["puntaje", "puntaje (2)", "puntaje (3)"]
    assert profile["profile"]["row_count"] == 2 and any("repetido" in item for item in profile["warnings"])


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16-be"])
def test_separador_y_codificacion(tmp_path, encoding):
    result = ingest(tmp_path, ("codigo|distrito\n007|Jesús\n008|Breña\n").encode(encoding))
    name = [col["name"] for col in result["profile"]["columns"]]
    print(f"{encoding}: {name}, {result['profile']['row_count']} filas, notas {result['warnings']}")
    assert name == ["codigo", "distrito"] and result["profile"]["row_count"] == 2
    assert [sample["distrito"] for sample in result["profile"]["samples"]] == ["Jesús", "Breña"]
    assert any("barras verticales" in warning for warning in result["warnings"])


def test_formato_no_admitido(tmp_path):
    with pytest.raises(HTTPException) as error:
        ingest(tmp_path, b"@relation muestra\n@attribute valor numeric\n@data\n1\n", "tabla.arff")
    print(f"ARFF → {error.value.status_code}: {error.value.detail}")
    assert error.value.status_code == 422 and "CSV" in error.value.detail


def test_tope_filas(tmp_path):
    valid = tmp_path / "valido"
    valid.mkdir()
    result = ingest(valid, b"id,valor\n1,2\n2,4\n", max_rows=2)
    assert result["profile"]["row_count"] == 2
    print("Límite de 2 filas → se perfilaron 2")
    with pytest.raises(HTTPException) as error:
        ingest(tmp_path, b"id,valor\n1,2\n2,4\n3,6\n", max_rows=2)
    print(f"Tercera fila → {error.value.status_code}: {error.value.detail}")
    assert error.value.status_code == 422 and "2 filas" in error.value.detail


def test_longitud_total_contexto(api):  # noqa: F811
    from app.models.research_context import ResearchContext

    client, store, _ = api
    store.data["projects"][0]["project_type"] = "thesis"
    path = f"/projects/{store.project_id}/research-context"
    accepted = []

    async def save(name, params):
        assert name == "save_research_context"
        accepted.append(params["p_document"])
        return {"revision": 1, "updated_at": "2026-12-09T12:00:00Z", "document": params["p_document"]}

    store.rpc = save
    # El contrato cuenta el JSON canónico con sus campos predeterminados.
    base = ResearchContext().model_dump()
    base["additional_fields"] = {f"campo{i}": "x" * 2000 for i in range(7)}
    base["additional_fields"]["limite"] = ""
    remaining = 16_000 - len(json.dumps(base, ensure_ascii=False, separators=(",", ":")))
    for extra, expected in [(0, 200), (1, 422)]:
        base["additional_fields"]["limite"] = "x" * (remaining + extra)
        response = client.put(path, json={"expected_revision": 0, "confirmed": True, "document": base})
        print(f"JSON del contexto de {16_000 + extra} caracteres → HTTP {response.status_code}")
        assert response.status_code == expected
    assert len(accepted) == 1
