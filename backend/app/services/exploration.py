"""Exploración general de una tabla para la vista Datos. No llama a ningún proveedor de IA.

Parte del perfil v2 guardado (conteos, ausencias, distintos, categorías, duplicados) y añade lo
que ese contrato no incluye: desviación estándar, cuartiles sin redondear e histogramas. Todo se
calcula sobre todos los registros. El perfil guardado no se modifica; si es anterior a la versión
2 o no corresponde a la tabla leída, se recalcula de forma efímera en el mismo proceso hijo.
"""

import hashlib
import json
import math
import os
import tempfile
import time
from bisect import bisect_right
from datetime import date, datetime
from itertools import accumulate
from pathlib import Path

from app.services.dataset_overview import kind
from app.services.formats import WORKBOOKS

VERSION = 3
MAX_BINS = 20
MAX_CATEGORIES = 10
CACHE = Path(tempfile.gettempdir()) / "statia-exploraciones"
CACHE_FILES = 200


def label(column, present):
    """Tipo en español claro; distingue el texto libre de las categorías repetidas."""
    if column["statistical_type"] == "categorical" and column["unique"] > present / 2:
        return "texto"
    return kind(column)


def histogram(pairs, total, integers):
    """Intervalos iguales [desde, hasta); el último incluye el máximo."""
    low, high = pairs[0][0], pairs[-1][0]
    if low == high or not math.isfinite(high - low):
        return None
    if integers and high - low < MAX_BINS:
        bins = [{"from": v, "to": v, "count": 0} for v in range(int(low), int(high) + 1)]
        for value, count in pairs:
            bins[int(value - low)]["count"] += count
        return bins
    size = min(MAX_BINS, max(5, math.ceil(math.log2(total)) + 1))
    width = (high - low) / size
    edges = [low + width * i for i in range(size)] + [high]
    counts = [0] * size
    for value, count in pairs:
        counts[min(size - 1, max(0, bisect_right(edges, value) - 1))] += count
    return [{"from": edges[i], "to": edges[i + 1], "count": counts[i]} for i in range(size)]


def numeric_details(pairs, total):
    """Media, dispersión (n - 1), cuartiles inclusivos y atípicos 1,5 × RIC desde (valor, repeticiones)."""
    pairs = sorted(pairs)
    bounds = list(accumulate(count for _, count in pairs))

    def quantile(quarter):
        index, rest = divmod(quarter * (total - 1), 4)
        low = pairs[bisect_right(bounds, index)][0]
        high = pairs[bisect_right(bounds, min(index + 1, total - 1))][0]
        return low + (high - low) * rest / 4

    q1, median, q3 = (quantile(i) for i in (1, 2, 3))
    margin = 1.5 * (q3 - q1)
    mean = math.fsum(v * c for v, c in pairs) / total
    variance = math.fsum((v - mean) ** 2 * c for v, c in pairs) / (total - 1) if total > 1 else None
    return {
        "min": pairs[0][0],
        "max": pairs[-1][0],
        "mean": mean,
        "median": median,
        "q1": q1,
        "q3": q3,
        "std": None if variance is None else math.sqrt(variance),
        "outliers": sum(c for v, c in pairs if v < q1 - margin or v > q3 + margin),
    }


def categories(column):
    items = column.get("levels") or column.get("distribution") or []
    ordered = sorted(items, key=lambda item: -item["count"])[:MAX_CATEGORIES]
    if not ordered or (ordered[0]["count"] == 1 and column["unique"] > MAX_CATEGORIES):
        return []  # Todos los valores son distintos: no hay categorías frecuentes que mostrar.
    names = column.get("value_labels") or {}
    return [{"value": coded(str(item["value"]), names)[:120], "count": item["count"]} for item in ordered]


def coded(code, names):
    """Categoría de SPSS o Stata con su etiqueta y su código: «Hombre (1)»."""
    return f"{names[code]} ({code})" if code in names else code


def explore_column(column, rows, entries):
    """entries: etiquetas, textos y repeticiones de la columna; solo en numéricas y fechas."""
    from app.services.profiling import numeric, python_value

    present = rows - column["missing"]
    result = {
        "name": column["name"],
        "type": label(column, present),
        "present": present,
        "missing": column["missing"],
        "possible_missing": sum((column.get("ambiguous_missing") or {}).values()),
        "distinct": column["unique"],
    }
    if column.get("label"):
        result["label"] = column["label"]
    declared = column.get("declared_missing") or {}
    if declared:
        names = column.get("value_labels") or {}
        result["declared_missing"] = [{"value": coded(c, names)[:120], "count": n} for c, n in declared.items() if n][
            :20
        ]
    identifier = column["possible_identifier"]
    temporal = column["possible_temporal"] and not identifier
    if temporal:
        result["range"] = {
            "first": str(column["min"]).removesuffix(".0"),
            "last": str(column["max"]).removesuffix(".0"),
        }
    if entries is None:
        if not identifier:
            result["categories"] = categories(column)
        return result
    # Los marcadores que el perfil interpretó como ausencia no son valores de la columna.
    absent = set(column.get("missing_markers") or {}) - set(column.get("ambiguous_missing") or {})
    values = [
        (python_value(tag, text), count)
        for tag, text, count in zip(*entries)
        if text not in declared and not (tag in ("s", "d") and text in absent)
    ]
    merged = {}
    dates = column["physical_type"] != "numeric"
    for value, count in values:
        key = datetime.fromisoformat(value).toordinal() if dates else numeric(value)
        merged[key] = merged.get(key, 0) + count
    pairs = sorted(merged.items())
    if not pairs:
        return result
    total = sum(merged.values())
    try:
        if not temporal:
            details = numeric_details(pairs, total)
            if all(v is None or math.isfinite(v) for v in details.values()):
                result["numeric"] = details
        if column["statistical_type"] == "categorical_or_ordinal":
            result["categories"] = categories(column)
        bins = histogram(pairs, total, dates or all(float(v).is_integer() for v, _ in pairs))
    except OverflowError:
        bins = None  # Magnitudes extremas: se conservan los conteos sin inventar cifras.
    if bins and dates:
        for item in bins:
            item.update({edge: date.fromordinal(int(item[edge])).isoformat() for edge in ("from", "to")})
    if bins:
        result["histogram"] = bins
    return result


def value_counts(con, path, indices, typed):
    """Valores distintos y repeticiones de varias columnas; sin el orden que necesita el perfil."""
    from app.services.columnar import clean_sql

    if len(indices) == 1:
        index = indices[0]
        tag = f"t{index}" if typed else "'s'"
        rows = con.execute(
            f"SELECT {tag} AS tag, {clean_sql(index, typed)} AS v, count(*) FROM read_parquet(?) GROUP BY ALL",
            [str(path)],
        ).fetchall()
        return {index: tuple(zip(*(row for row in rows if row[1] is not None))) or ((), (), ())}
    values = ", ".join(
        f"{clean_sql(i, typed)} AS v{i}, {f't{i}' if typed else chr(39) + 's' + chr(39)} AS g{i}" for i in indices
    )
    on = ", ".join(f'(v{i}, g{i}) AS "{i}"' for i in indices)
    cursor = con.execute(
        f"SELECT CAST(i AS INTEGER), tag, v, count(*) FROM (UNPIVOT (SELECT {values} FROM read_parquet(?)) "
        f"ON {on} INTO NAME i VALUE v, tag) WHERE v IS NOT NULL GROUP BY i, tag, v",
        [str(path)],
    )
    entries = {i: ([], [], []) for i in indices}
    while batch := cursor.fetchmany(50000):
        for index, *item in batch:
            for target, value in zip(entries[index], item):
                target.append(value)
    return entries


def usable(profile, headers, rows):
    return (
        bool(profile)
        and profile.get("profile_version") == 2
        and profile.get("row_count") == rows
        and [c["name"] for c in profile["columns"]] == headers
    )


def explore_table(path, profile, settings, omit=()):
    """En el proceso hijo: resumen y columnas de un derivado, una columna o un lote cada vez."""
    from app.services.columnar import connect, row_count, table_metadata
    from app.services.data_preview import visible_columns
    from app.services.profiling import profile_table

    con = connect(settings)
    try:
        meta = table_metadata(con, path)
        rows, headers, typed = row_count(con, path), meta["headers"], meta["typed"]
        if not usable(profile, headers, rows):
            table = {
                "path": path,
                "headers": headers,
                "typed": typed,
                "source": meta["source"],
            }
            profile = profile_table(con, table, settings)
        # Las columnas sin título ni valores no se muestran ni se cuentan; el perfil no cambia.
        columns = {i: profile["columns"][i] for i in visible_columns(meta, omit)}
        pending = [
            i
            for i, c in columns.items()
            if not c["possible_identifier"] and (c["physical_type"] == "numeric" or c["possible_temporal"])
        ]
        # Agrupar columnas solo compensa en tablas con pocas filas.
        step = max(1, min(128, 200_000 // max(rows, 1))) if rows < 20_000 else 1
        explored = {}
        for start in range(0, len(pending), step):
            batch = pending[start : start + step]
            entries = value_counts(con, path, batch, typed)
            for index in batch:
                explored[index] = explore_column(columns[index], rows, entries.pop(index))
        return {
            "rows": rows,
            "columns": len(columns),
            "cells": rows * len(columns),
            "omitted_columns": len(headers) - len(columns),
            "missing": sum(c["missing"] for c in columns.values()),
            "duplicate_rows": profile["duplicate_rows"],
            "constant_columns": [c["name"] for c in columns.values() if c["unique"] == 1],
            "possible_identifiers": [c["name"] for c in columns.values() if c["possible_identifier"]],
            "variables": [explored.get(i) or explore_column(c, rows, None) for i, c in columns.items()],
        }
    finally:
        con.close()


def sheet_list(file):
    """Hojas del libro con su rol; las auxiliares y las ilegibles se listan como tales."""
    from app.services.sheet_roles import roles_for

    if file["file_type"] not in WORKBOOKS:
        return []
    return [
        {
            "sheet": entry["sheet"],
            "role": entry["role"],
            "reason": entry.get("role_reason"),
            "available": entry.get("status") == "available" and bool(entry.get("profile")),
        }
        for entry in roles_for(file["metadata"])
    ]


def initial_sheet(sheets):
    readable = [s for s in sheets if s["available"]]
    return next(
        (s["sheet"] for s in readable if s["role"] == "datos"),
        readable[0]["sheet"] if readable else None,
    )


def stored_profile(file, sheet):
    metadata = file["metadata"]
    if file["file_type"] not in WORKBOOKS:
        return metadata.get("profile")
    return next(
        (e.get("profile") for e in metadata.get("sheet_profiles") or [] if e["sheet"] == sheet),
        None,
    )


def cache_path(file, sheet, settings):
    """El original de un id no cambia; sí pueden cambiar el encabezado elegido y los marcadores."""
    from app.services.workbook import header_row_for

    key = [VERSION, file["id"], sheet, header_row_for(file["metadata"], sheet)]
    key += [
        file["metadata"].get("content_sha256"),
        settings.missing_value_markers,
        settings.missing_value_overrides,
    ]
    return CACHE / (hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest() + ".json")


def read_cache(path):
    """Disco efímero del servidor; solo se consulta tras leer el registro del archivo con RLS."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_cache(path, table):
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(f".{os.getpid()}.{time.monotonic_ns()}.partial")
        partial.write_text(json.dumps(table, ensure_ascii=False), encoding="utf-8")
        os.replace(partial, path)
        for old in sorted(CACHE.glob("*.json"), key=lambda item: item.stat().st_mtime)[:-CACHE_FILES]:
            old.unlink()
    except OSError:
        pass  # Sin caché se vuelve a calcular.
