"""Manifiesto de un análisis del chat: lo escribe el módulo verificado y lo valida el servidor."""

import json
import unicodedata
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
VALID_COUNTS = {"n", "n valido", "n validos", "validos", "casos validos", "observaciones validas"}
MISSING_COUNTS = {"ausentes", "perdidos", "faltantes", "n ausente", "n perdidos", "n faltantes", "valores perdidos"}


def count_label(label):
    plain = "".join(c for c in unicodedata.normalize("NFD", label.lower()) if not unicodedata.combining(c))
    return " ".join(plain.split())


def table_counts(table):
    """Un resumen global puede poner n y ausencias como columnas o como medidas."""
    if len(table.filas) == 1:
        pairs = zip(table.columnas, table.filas[0])
    elif len(table.columnas) == 2:
        pairs = table.filas
    else:
        return None
    values = {}
    for label, value in pairs:
        if not isinstance(label, str):
            continue
        name = count_label(label)
        key = "valid" if name in VALID_COUNTS else "missing" if name in MISSING_COUNTS else None
        if key is None:
            continue
        if type(value) not in (int, float) or value < 0 or value != int(value) or key in values:
            raise ValueError("Conteos ambiguos o inválidos en la tabla descriptiva.")
        values[key] = int(value)
    if values.keys() == {"valid", "missing"}:
        return values["valid"], values["missing"]
    return None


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

    @model_validator(mode="after")
    def reconcile_descriptive_counts(self):
        # Con varias variables, grupos o fuentes, las ausencias por celda no determinan un n global.
        if self.tipo != "descriptivo" or len(self.datos) != 1 or len(self.variables) != 1:
            return self
        counts = {count for table in self.tablas if (count := table_counts(table)) is not None}
        if not counts:
            return self
        if len(counts) != 1:
            raise ValueError("Las tablas descriptivas discrepan en el número de casos.")
        used, missing = counts.pop()
        total = self.datos[0].filas
        if used + missing > total or (not self.filtros and used + missing != total):
            raise ValueError("Los conteos de la tabla descriptiva no cuadran con su fuente.")
        self.n_usado, self.n_excluido = used, total - used
        return self
