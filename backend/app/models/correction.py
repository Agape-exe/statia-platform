"""Contratos de «Corregir dataset»: archivos JSON del contenedor y solicitudes del navegador."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Count = Annotated[int, Field(ge=0)]
CellKind = Literal[
    "marcadores",
    "espacios",
    "numero_texto",
    "coma_decimal",
    "fechas",
    "fechas_dia_mes",
    "categorias",
    "variantes",
    "indicacion",
]
RowKind = Literal["filas_vacias", "filas_repetidas", "indicacion"]
ColumnKind = Literal["columnas_vacias", "columnas_sin_datos", "indicacion"]


class AffectedColumn(BaseModel):
    name: str
    count: Count
    examples: list[tuple[str, str]]


class FoundCorrection(BaseModel):
    id: str
    kind: str
    unit: Literal["celdas", "filas", "columnas", "encabezados"]
    count: Count
    columns: list[AffectedColumn]
    recommended: bool


class Note(BaseModel):
    kind: str
    column: str
    count: Count
    examples: list[str]


class Missing(BaseModel):
    column: str
    type: str
    count: Count


class Categories(BaseModel):
    position: Count
    column: str
    values: list[tuple[str, Count]]


class DiagnosedSheet(BaseModel):
    index: Count
    sheet: str
    tabular: bool
    rows: Count
    columns: Count
    names: list[tuple[str, str]]
    corrections: list[FoundCorrection]
    notes: list[Note]
    missing: list[Missing]
    categories: list[Categories]


class Diagnosis(BaseModel):
    """`diagnostico.json`, escrito por el módulo verificado."""

    file_type: Literal["csv", "xlsx"]
    recoded: bool
    sheets: Annotated[list[DiagnosedSheet], Field(min_length=1, max_length=30)]


class RemovedColumn(BaseModel):
    position: Count
    name: str
    kind: ColumnKind


class RenamedColumn(BaseModel):
    position: Count
    before: str
    after: str


class ChangedColumn(BaseModel):
    position: Count
    name: str
    total: Count
    actions: dict[CellKind, Count]


class Pending(BaseModel):
    kind: str
    column: str | None
    count: Count


class SheetChanges(BaseModel):
    index: Count
    sheet: str
    header_row: Count | None
    removed_rows: dict[RowKind, list[Count]]
    removed_columns: list[RemovedColumn]
    renamed: list[RenamedColumn]
    columns: list[ChangedColumn]
    pending: list[Pending]


class Changes(BaseModel):
    """`cambios.json`: el verificador del servidor lo contrasta con los dos archivos."""

    sheets: Annotated[list[SheetChanges], Field(min_length=1, max_length=30)]
    adjusted: bool


class CorrectionOrder(BaseModel):
    selected: Annotated[list[Annotated[str, Field(max_length=60)]], Field(max_length=400)]
    instruction: Annotated[str, Field(max_length=600)] = ""
