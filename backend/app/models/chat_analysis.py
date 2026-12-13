"""Manifiesto de un análisis del chat: lo escribe el módulo verificado y lo valida el servidor."""

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.services.chat_functions import (
    MAX_CHARTS,
    MAX_COLUMNS,
    MAX_ROWS,
    MAX_TABLES,
    TYPES,
)

Count = Annotated[int, Field(ge=0)]
Line = Annotated[str, Field(max_length=500)]
Cell = str | bool | int | float | None
MAX_TABLE_CHARS = 400_000


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Source(Closed):
    tabla: str
    archivo: str
    hoja: str | None
    filas: Count


class ResultTable(Closed):
    titulo: str = Field(max_length=200)
    columnas: list[str] = Field(min_length=1, max_length=MAX_COLUMNS)
    filas: list[list[Cell]] = Field(max_length=MAX_ROWS)

    @model_validator(mode="after")
    def rectangular(self):
        if any(len(row) != len(self.columnas) for row in self.filas):
            raise ValueError("Fila con un número de celdas distinto al de columnas.")
        return self


class Chart(Closed):
    titulo: str = Field(max_length=200)
    png: str


class Copy(Closed):
    """Archivo y lectura de los que salió una tabla, con sus huellas SHA-256."""

    tabla: str
    archivo: str
    hoja: str | None
    formato: str
    original: str | None
    bytes: Count | None
    solo_original: bool
    fila_encabezado: int | None
    copia: str | None


class Manifest(Closed):
    version: Literal[1]
    tipo: Literal[TYPES]
    titulo: str = Field(min_length=1, max_length=160)
    datos: list[Source] = Field(min_length=1, max_length=30)
    variables: list[str] = Field(max_length=60)
    filtros: list[Line] = Field(max_length=40)
    metodo: str = Field(max_length=400)
    n_usado: Count
    n_excluido: Count
    exclusiones: list[Line]
    confianza: float | None
    tablas: list[ResultTable] = Field(min_length=1, max_length=MAX_TABLES)
    graficos: list[Chart] = Field(max_length=MAX_CHARTS)
    limitaciones: list[Line]
    # Lo necesario para repetir el análisis fuera del chat. Los análisis antiguos no lo tienen.
    entorno: dict[str, Annotated[str, Field(max_length=80)]] = Field(default_factory=dict, max_length=40)
    copias: list[Copy] = []

    @model_validator(mode="after")
    def bounded(self):
        if len(json.dumps([t.filas for t in self.tablas], ensure_ascii=False)) > MAX_TABLE_CHARS:
            raise ValueError("Tablas demasiado grandes.")
        return self
