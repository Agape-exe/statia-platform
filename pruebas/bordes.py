"""Pruebas de caja negra con datos sintéticos o archivos locales autorizados."""

import asyncio
import hashlib
import io
import os
from pathlib import Path

import pytest
import test_chat_api
from app.core.config import Settings
from app.services.data_preview import empty_unnamed_columns, preview_table
from app.services.ingestion import receive
from app.services.ingestion_worker import inspect_in_child
from fastapi import HTTPException, UploadFile

api = test_chat_api.api
RAIZ_DATOS = Path(os.environ.get("STATIA_DATASET_DIR", "~/OneDrive/Escritorio/DatasetPrueba")).expanduser()


def test_caso_2_2(api):
    cliente, store, _ = api
    store.data["projects"][0]["project_type"] = "thesis"
    ruta = f"/projects/{store.project_id}/research-context"
    guardados = []

    async def guardar_contexto(nombre, parametros):
        assert nombre == "save_research_context"
        registro = {
            "project_id": store.project_id, "document": parametros["p_document"],
            "revision": 1, "updated_at": "2026-12-09T12:00:00Z",
        }
        guardados.append(registro)
        return registro

    store.rpc = guardar_contexto
    base = {"expected_revision": 0, "confirmed": True}
    valido = {"research_title": "x" * 2000, "variables": ["v"] * 20}
    assert cliente.put(ruta, json={**base, "document": valido}).status_code == 200
    for documento in (
        {"research_title": "x" * 2001},
        {"variables": ["v"] * 21},
        {"additional_fields": {str(i): "x" * 2000 for i in range(8)}},
    ):
        assert cliente.put(ruta, json={**base, "document": documento}).status_code == 422
    assert cliente.put(ruta, json={"expected_revision": 0, "document": {}}).status_code == 422
    assert cliente.put(ruta, json={**base, "document": {}, "confirmed": False}).status_code == 422
    assert len(guardados) == 1 and guardados[0]["document"]["research_title"] == valido["research_title"]


@pytest.mark.parametrize(("codificacion", "separador"), [("utf-8", ","), ("utf-16", ";"), ("cp1252", "\t")])
def test_caso_3_2(tmp_path, codificacion, separador):
    def fila(*celdas):
        return separador.join(celdas)

    datos = "\n".join([fila("codigo", "distrito", "", ""), fila("007", "Jesús", "3", ""),
                       fila("012", "Breña", "4", ""), ""]).encode(codificacion)
    entrada = tmp_path / "datos.csv"
    entrada.write_bytes(datos)
    settings = Settings(_env_file=None)
    perfil = inspect_in_child(entrada.name, entrada, settings, tmp_path)
    assert perfil["profile"]["row_count"] == 2
    assert [col["name"] for col in perfil["profile"]["columns"]] == ["codigo", "distrito", "columna_3"]
    assert perfil["profile"]["columns"][0]["statistical_type"] == "identifier"
    hoja = perfil["selected_sheet"]
    tabla = next(tmp_path.glob("*.parquet"))
    filas = preview_table(tabla, settings, 0, 2, hoja, omit=empty_unnamed_columns(perfil, hoja))["rows"]
    assert filas[0][:2] == ["007", "Jesús"] and filas[1][:2] == ["012", "Breña"]
    assert perfil["warnings"]
    assert entrada.read_bytes() == datos


@pytest.mark.parametrize("nombre", ["encuesta_spss.sav", "encuesta_stata.dta", "encuesta.tsv", "libro_varias_hojas.xls",
                                   "no_admitido.ods"])
def test_caso_3_3(tmp_path, nombre):
    entrada = RAIZ_DATOS / "Formatos" / nombre
    if not entrada.is_file():
        pytest.skip("El archivo autorizado no está disponible en DatasetPrueba/Formatos.")
    antes = hashlib.sha256(entrada.read_bytes()).digest()
    if entrada.suffix == ".ods":
        with pytest.raises(HTTPException) as error:
            inspect_in_child(nombre, entrada, Settings(_env_file=None), tmp_path)
        assert error.value.status_code == 422
        assert "ODS" in error.value.detail and "XLSX" in error.value.detail
    else:
        meta = inspect_in_child(nombre, entrada, Settings(_env_file=None), tmp_path)
        assert meta["profile"]["row_count"] > 0
        assert meta["profile"]["column_count"] > 0
    assert hashlib.sha256(entrada.read_bytes()).digest() == antes


def test_caso_3_5(tmp_path):
    settings = Settings()
    limite = settings.max_file_bytes
    datos = b"a" * limite
    destino = tmp_path / "carga"
    subida = UploadFile(io.BytesIO(datos), filename="sintetico.csv")
    size, sha = asyncio.run(receive(subida, destino, limite, settings))
    assert size == limite and sha == hashlib.sha256(datos).hexdigest()
    assert destino.stat().st_size == limite
    subida = UploadFile(io.BytesIO(datos + b"x"), filename="sintetico.csv")
    with pytest.raises(HTTPException) as exceso:
        asyncio.run(receive(subida, destino, limite, settings))
    assert exceso.value.status_code == 413 and "máximo" in exceso.value.detail.lower()
    assert destino.stat().st_size <= limite
