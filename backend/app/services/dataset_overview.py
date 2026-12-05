"""Resumen determinista y acotado del perfil para describir un dataset recién adjuntado.

Solo reorganiza lo que ya calculó el perfil: tamaño, tipos, rangos, cuartiles, asimetría,
niveles más frecuentes, ausencias, duplicados e identificadores posibles. No incluye filas,
muestras ni valores de columnas identificadoras o sensibles; los niveles solo se envían en
las mismas columnas (hasta 20 valores distintos) cuyo perfil ya los compartía. El proveedor
redacta la descripción y el servidor valida que sus cifras procedan de este resumen.
"""

import json
import math

from app.services.analysis_context import safe_aggregate, shape_numbers
from app.services.profiling import SENSITIVE
from app.services.statistics.chart_shape import SKEW_SYMMETRIC

MAX_LEVELS = 6
LEVEL_CHARS = 60
MAX_CHARS = 14000


def number(value):
    """Seis cifras significativas: el modelo puede redondear sin perder la validación."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        return None
    return int(value) if float(value).is_integer() else float(f"{value:.6g}")


def percent(part, total):
    return round(part / total * 100, 1) if total else None


def kind(column):
    statistical = column.get("statistical_type")
    if column.get("possible_identifier") or statistical == "identifier":
        return "identificador"
    if column.get("possible_temporal") or statistical == "temporal":
        return "fecha o periodo"
    if statistical == "unknown" or column.get("physical_type") == "empty":
        return "vacía"
    if statistical == "mixed":
        return "mixta (números y texto)"
    if statistical == "quantitative":
        return "numérica"
    if column.get("unique") == 2:
        return "binaria"
    if column.get("physical_type") == "numeric":
        return "numérica con pocos valores (códigos, escala o conteo)"
    return "categórica"


def skew_label(skewness):
    if skewness is None:
        return None
    if abs(skewness) < SKEW_SYMMETRIC:
        return "aproximadamente simétrica"
    side = "positiva (cola hacia valores altos)" if skewness > 0 else "negativa (cola hacia valores bajos)"
    return ("asimetría moderada " if abs(skewness) < 1 else "asimetría marcada ") + side


def variable(column, rows):
    entry = {
        "name": column["name"],
        "kind": kind(column),
        "distinct": column.get("unique"),
        "missing": column.get("missing", 0),
        "missing_percent": percent(column.get("missing", 0), rows),
    }
    private = column.get("possible_identifier") or column.get("sensitive") or SENSITIVE.search(column["name"])
    if private:
        return entry  # Sin valores, rangos ni niveles: solo estructura.
    if column.get("unique") == 1:
        entry["constant"] = True
    if column.get("ambiguous_missing"):
        entry["possible_missing_markers"] = sum(column["ambiguous_missing"].values())
    if column.get("physical_type") == "numeric" and isinstance(column.get("min"), (int, float)):
        entry.update(min=number(column["min"]), max=number(column["max"]), mean=number(column.get("mean")))
        summary = column.get("numeric_summary") or {}
        for field in ("median", "q1", "q3", "skewness"):
            if summary.get(field) is not None:
                entry[field] = number(summary[field])
        if summary.get("outliers_iqr") is not None:
            entry["possible_outliers_iqr"] = summary["outliers_iqr"]
        if summary.get("integers") is not None:
            entry["integer_values"] = summary["integers"]
        entry["distribution"] = skew_label(summary.get("skewness"))
    elif isinstance(column.get("min"), str):
        entry.update(first=column["min"][:40], last=column["max"][:40])
    levels = column.get("levels")
    if levels:
        valid = sum(level["count"] for level in levels) or 1
        ordered = sorted(levels, key=lambda level: (-level["count"], str(level["value"])))
        entry["levels"] = [
            {
                "value": str(level["value"])[:LEVEL_CHARS],
                "count": level["count"],
                "percent": percent(level["count"], valid),
            }
            for level in ordered[:MAX_LEVELS]
        ]
        entry["levels_omitted"] = max(0, len(levels) - MAX_LEVELS)
        if ordered[0]["count"] / valid >= 0.6 and len(levels) > 1:
            entry["dominant_level"] = str(ordered[0]["value"])[:LEVEL_CHARS]
    return {key: value for key, value in entry.items() if value is not None}


def sheet_overviews(file, full=None):
    """Un resumen por hoja de datos del libro, con la misma estructura que el de una tabla.

    Las primeras `FULL_SHEETS` hojas llevan su resumen completo; el resto, compactado (variables,
    tipos, rangos y ausencias, sin niveles ni cuartiles). Ninguna hoja es «principal».
    """
    from app.services.sheet_roles import roles_for
    from app.services.workbook_context import FULL_SHEETS

    full = FULL_SHEETS if full is None else full
    out = []
    for entry in roles_for(file.get("metadata") or {}):
        if entry.get("role") != "datos" or entry.get("status") != "available" or not entry.get("profile"):
            continue
        overview = dataset_overview(
            {
                **file,
                "metadata": {**file.get("metadata", {}), "selected_sheet": entry["sheet"], "profile": entry["profile"]},
            }
        )
        if len(out) >= full:
            compact_overview(overview, limit=0)
        out.append(overview)
    return out


def dataset_overview(file):
    """Resumen de una tabla (CSV, JSON u hoja de un libro); None si aún no hay hoja perfilada."""
    metadata = file.get("metadata", {})
    profile = metadata.get("profile")
    if not profile:
        return None
    rows = profile["row_count"]
    columns = profile["columns"]
    variables = [variable(column, rows) for column in columns]
    kinds = {}
    for entry in variables:
        kinds[entry["kind"]] = kinds.get(entry["kind"], 0) + 1
    overview = {
        "file_name": file.get("original_name", "archivo de datos"),
        "sheet": metadata.get("selected_sheet"),
        "rows": rows,
        "columns": profile["column_count"],
        "duplicate_rows": profile.get("duplicate_rows", 0),
        "duplicate_percent": percent(profile.get("duplicate_rows", 0), rows),
        "missing_cells": profile.get("missing_count", 0),
        "missing_cells_percent": percent(profile.get("missing_count", 0), rows * profile["column_count"]),
        "columns_with_missing": [c["name"] for c in columns if c.get("missing")],
        "constant_columns": [c["name"] for c in columns if c.get("unique") == 1],
        "possible_identifiers": [c["name"] for c in columns if c.get("possible_identifier")],
        "temporal_columns": [c["name"] for c in columns if c.get("possible_temporal")],
        "variables_by_kind": kinds,
        "repeated_units": [
            {
                "identifier": unit["identifier"],
                "distinct": unit["distinct_identifiers"],
                "rows": unit["rows_with_identifier"],
                "repeated": unit["repeated"],
            }
            for unit in profile.get("unit_structure", [])
        ],
        "variables": variables,
    }
    return compact_overview(safe_aggregate(overview))


def compact_overview(overview, limit=MAX_CHARS):
    """Acota el tamaño sin perder variables: primero niveles y cuartiles, luego niveles completos."""

    def size():
        return len(json.dumps(overview, ensure_ascii=False))

    steps = [
        lambda entry: (
            entry.update(
                levels=entry["levels"][:3], levels_omitted=entry["levels_omitted"] + max(0, len(entry["levels"]) - 3)
            )
            if "levels" in entry
            else None
        ),
        lambda entry: [entry.pop(field, None) for field in ("q1", "q3", "first", "last")],
        lambda entry: (entry.pop("levels", None), entry.pop("levels_omitted", None)),
    ]
    for step in steps:
        if size() <= limit:
            break
        for entry in overview["variables"]:
            step(entry)
        overview["detail_limited"] = True
    return overview


def overview_numbers(overview):
    return shape_numbers(overview)


def overview_percents(value):
    """Solo los porcentajes calculados por el servidor: un conteo no acredita un «12 %»."""
    if isinstance(value, dict):
        return [
            n
            for key, item in value.items()
            for n in ([item] if "percent" in key and isinstance(item, (int, float)) else overview_percents(item))
        ]
    if isinstance(value, list):
        return [n for item in value for n in overview_percents(item)]
    return []
