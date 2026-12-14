"""Límites que se prueban con parámetros locales para no enviar archivos grandes al despliegue."""

import asyncio
import hashlib
import io

import pytest
from fastapi import HTTPException, UploadFile

from app.core.config import Settings
from app.services.ingestion import receive
from app.services.ingestion_worker import inspect_in_child


def test_limite_de_tamano(tmp_path):
    settings = Settings(_env_file=None, max_file_bytes=1_024)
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


def test_tope_filas(tmp_path):
    def ingerir(carpeta, datos):
        carpeta.mkdir()
        entrada = carpeta / "entrada.csv"
        entrada.write_bytes(datos)
        try:
            return inspect_in_child(entrada.name, entrada, Settings(_env_file=None, max_rows=2), carpeta)
        finally:
            assert entrada.read_bytes() == datos

    assert ingerir(tmp_path / "valido", b"id,valor\n1,2\n2,4\n")["profile"]["row_count"] == 2
    with pytest.raises(HTTPException) as error:
        ingerir(tmp_path / "exceso", b"id,valor\n1,2\n2,4\n3,6\n")
    assert error.value.status_code == 422 and "2 filas" in error.value.detail
