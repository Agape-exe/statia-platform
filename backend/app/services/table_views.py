"""Vistas derivadas declaradas en el plan: hojas apiladas, unidas por clave o pareadas.

Una vista es una tabla más: los planes la referencian como `(file_id, "[vista] …", columna)`.
Nada se combina sin un plan aceptado; la vista se materializa en el subproceso de cálculo,
leyendo solo las columnas usadas, con validación de conteos antes de construir filas.

Para no tocar el motor ni los validadores, cada hoja de datos (salvo la que ya tiene su perfil en
`metadata.profile`, valor interno de compatibilidad) y cada vista se «virtualiza» como un archivo
con identificador derivado (UUID5) y esa hoja como `selected_sheet`. Ninguna hoja es «principal»:
un plan sin vista usa la hoja de sus variables. Las salidas se devuelven con el identificador real.
"""

import base64
import copy
import hashlib
from collections import Counter
from datetime import date, datetime
from uuid import NAMESPACE_URL, uuid5

from app.services.sheet_layout import present
from app.services.workbook import header_row_for

VIEW_PREFIX = "[vista] "
ORIGIN_COLUMN = "hoja_origen"
KIND_LABELS = {"stacked": "apilado", "joined": "unión", "paired": "pareado"}
MIN_COVERAGE = 50.0
CELL_LIMIT = 400000


class ViewError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ViewError(message)


def is_view(sheet):
    return isinstance(sheet, str) and sheet.startswith(VIEW_PREFIX)


def view_name(kind, sheets):
    joiner = ", " if kind == "stacked" else " + "
    name = f"{VIEW_PREFIX}{KIND_LABELS[kind]}: " + joiner.join(sheets)
    if len(name) > 120:
        name = name[:104].rstrip() + "… " + hashlib.sha1(name.encode()).hexdigest()[:8]
    return name


def table_id(file_id, sheet):
    return str(uuid5(NAMESPACE_URL, f"statia:tabla:{file_id}:{sheet}"))


def unique_name(name, used):
    base, copy_number = name, 2
    while name in used:
        name = f"{base} ({copy_number})"
        copy_number += 1
    used.add(name)
    return name


def data_source_of(plan):
    source = getattr(plan, "data_source", None)
    return source.model_dump(mode="json") if hasattr(source, "model_dump") else source


# --- Columnas y perfil de una vista (planificación) -------------------------------------


def view_columns(source, profiles):
    """Lista de (nombre en la vista, hoja de origen o None si es de todas, columna de origen)."""
    sheets, used, out = source["sheets"], set(), []
    if source["kind"] == "stacked":
        names = [c["name"] for c in profiles[sheets[0]]["columns"]]
        common = [n for n in names if all(n in {c["name"] for c in profiles[s]["columns"]} for s in sheets[1:])]
        for name in common:
            out.append((unique_name(name, used), None, name))
        out.append((unique_name(source.get("origin_column") or ORIGIN_COLUMN, used), "__origin__", None))
        return out
    left, right = sheets
    left_keys = [k["left"] for k in source["keys"]]
    right_keys = {k["right"] for k in source["keys"]}
    lnames = [c["name"] for c in profiles[left]["columns"]]
    rnames = [c["name"] for c in profiles[right]["columns"] if c["name"] not in right_keys]
    collide = set(lnames) & set(rnames)
    for name in lnames:
        shown = f"{name} ({left})" if name in collide and name not in left_keys else name
        out.append((unique_name(shown, used), left, name))
    for name in rnames:
        shown = f"{name} ({right})" if name in collide else name
        out.append((unique_name(shown, used), right, name))
    return out


def merge_stacked(columns, name):
    merged = copy.deepcopy(columns[0])
    merged["name"] = name
    present_types = {c["physical_type"] for c in columns} - {"empty"}
    merged["physical_type"] = present_types.pop() if len(present_types) == 1 else "text" if present_types else "empty"
    stats = {c["statistical_type"] for c in columns} - {"unknown"}
    if len(stats) > 1:
        merged["statistical_type"] = (
            "mixed"
            if merged["physical_type"] == "text" and "quantitative" in stats
            else ("quantitative" if stats <= {"quantitative"} else "categorical_or_ordinal")
        )
    for field in ("missing", "missing_confirmed", "missing_inferred"):
        merged[field] = sum(c.get(field, 0) for c in columns)
    merged["unique"] = max(c.get("unique", 0) for c in columns)
    merged["possible_identifier"] = any(c.get("possible_identifier") for c in columns)
    merged["possible_temporal"] = all(c.get("possible_temporal") for c in columns)
    if all("levels" in c for c in columns):
        counts = Counter()
        for c in columns:
            for level in c["levels"]:
                counts[level["value"]] += level["count"]
        merged["levels"] = [{"value": v, "count": n} for v, n in counts.items()]
        merged["unique"] = len(counts)
    else:
        merged.pop("levels", None)
    numbers = [c for c in columns if "min" in c and isinstance(c["min"], (int, float))]
    if len(numbers) == len(columns) and numbers:
        merged["min"] = min(c["min"] for c in numbers)
        merged["max"] = max(c["max"] for c in numbers)
    merged["warnings"] = []
    merged["view_estimate"] = True
    return merged


def view_profile(source, profiles, relation=None):
    """Perfil aproximado para validar el plan; la preparación lo recalcula con los datos."""
    columns = []
    rows = {s: profiles[s]["row_count"] for s in source["sheets"]}
    for shown, sheet, original in view_columns(source, profiles):
        if sheet == "__origin__":
            columns.append(
                {
                    "name": shown,
                    "physical_type": "text",
                    "statistical_type": "categorical",
                    "source_representation": "derived",
                    "inferred_type": "text",
                    "semantic_hint": "Hoja de origen de cada fila de la vista apilada.",
                    "missing": 0,
                    "missing_confirmed": 0,
                    "missing_inferred": 0,
                    "ambiguous_missing": {},
                    "missing_markers": {},
                    "unique": len(source["sheets"]),
                    "possible_identifier": False,
                    "possible_temporal": False,
                    "sensitive": False,
                    "type_evidence": None,
                    "warnings": [],
                    "distribution": [{"value": s[:120], "count": rows[s]} for s in source["sheets"][:5]],
                    "levels": [{"value": s, "count": rows[s]} for s in source["sheets"]],
                }
            )
            continue
        if sheet is None:
            parts = [next(c for c in profiles[s]["columns"] if c["name"] == original) for s in source["sheets"]]
            columns.append(merge_stacked(parts, shown))
            continue
        column = copy.deepcopy(next(c for c in profiles[sheet]["columns"] if c["name"] == original))
        column["name"] = shown
        column["view_estimate"] = True
        column["warnings"] = []
        columns.append(column)
    if source["kind"] == "stacked":
        total = sum(rows.values())
    elif relation:
        total = relation.get("joined_rows") or max(rows.values())
    else:
        total = max(rows.values())
    keys = [k["left"] for k in source.get("keys", [])]
    units = []
    if relation and keys:
        repeated = source.get("cardinality") in ("one_to_many", "many_to_one")
        distinct = (
            relation.get("left_distinct")
            if source.get("cardinality") == "one_to_many"
            else relation.get("right_distinct")
        )
        units.append(
            {
                "identifier": keys[0],
                "rows": total,
                "rows_with_identifier": total,
                "distinct_identifiers": distinct,
                "repeated": repeated,
                "evidence": (
                    f"«{keys[0]}» se repite en la vista unida: varias filas por unidad (medidas repetidas)."
                    if repeated
                    else f"«{keys[0]}» identifica una fila por unidad en la vista."
                ),
            }
        )
    return {
        "profile_version": 2,
        "row_count": total,
        "column_count": len(columns),
        "columns": columns,
        "missing_count": sum(c["missing"] for c in columns),
        "ambiguous_missing_count": 0,
        "duplicate_rows": 0,
        "numeric_variables": [
            c["name"]
            for c in columns
            if c["physical_type"] == "numeric" and not c["possible_identifier"] and not c.get("possible_temporal")
        ],
        "categorical_variables": [
            c["name"] for c in columns if c["statistical_type"] in ("categorical", "categorical_or_ordinal")
        ],
        "possible_identifiers": [c["name"] for c in columns if c["possible_identifier"]],
        "possible_temporal_variables": [c["name"] for c in columns if c.get("possible_temporal")],
        "unit_structure": units,
        "samples": [],
        "view": True,
    }


# --- Catálogo de tablas de un libro -------------------------------------------------------


def sheet_entries(file):
    from app.services.sheet_roles import roles_for

    return {e["sheet"]: e for e in roles_for(file.get("metadata") or {})}


def table_profile_for(file, sheet, source=None):
    """Perfil de la hoja seleccionada, de otra hoja de datos o de la vista declarada."""
    metadata = file.get("metadata") or {}
    if sheet == metadata.get("selected_sheet") and metadata.get("profile"):
        return metadata["profile"]
    if file.get("file_type") != "xlsx":
        return None
    entries = sheet_entries(file)
    if is_view(sheet):
        if not source or source.get("file_id") != file["id"] or source.get("view") != sheet:
            return None
        if any(entries.get(s, {}).get("status") != "available" for s in source["sheets"]):
            return None
        profiles = {s: entries[s]["profile"] for s in source["sheets"]}
        return view_profile(source, profiles, source.get("evidence"))
    entry = entries.get(sheet)
    if entry and entry.get("status") == "available" and entry.get("role") == "datos":
        return entry["profile"]
    return None


def walk_variables(value, visit):
    if isinstance(value, dict):
        if {"file_id", "sheet", "column"} <= value.keys():
            visit(value)
        for item in value.values():
            walk_variables(item, visit)
    elif isinstance(value, list):
        for item in value:
            walk_variables(item, visit)


def virtual_tables(payload, files, source=None):
    """Mapa (file_id, hoja) → archivo virtual para hojas no seleccionadas y vistas."""
    known = {f["id"]: f for f in files}
    tables, mapping = [], {}

    def visit(variable):
        pair = (variable["file_id"], variable["sheet"])
        if pair not in tables:
            tables.append(pair)

    walk_variables(payload, visit)
    for file_id, sheet in tables:
        file = known.get(file_id)
        selected = (file or {}).get("metadata", {}).get("selected_sheet")
        # Cualquier hoja de datos legible o vista vigente es una tabla del plan. `selected_sheet` es
        # solo un valor interno de compatibilidad: la hoja cuyo perfil está en `metadata.profile`.
        if not file or (sheet == selected and (file.get("metadata") or {}).get("profile")):
            continue
        profile = table_profile_for(file, sheet, source)
        if profile is None:
            continue
        vid = table_id(file_id, sheet)
        metadata = {
            **file["metadata"],
            "selected_sheet": sheet,
            "needs_sheet_selection": False,
            "profile": profile,
            "table_of": file_id,
        }
        metadata.pop("layout", None)
        if is_view(sheet):
            metadata["view"] = source
        else:
            layout = sheet_entries(file)[sheet].get("layout")
            if layout and not layout.get("legacy"):
                metadata["layout"] = layout
        table = {**file, "id": vid, "metadata": metadata}
        if "tables" in file and not is_view(sheet):
            table["table"] = local_source(file, sheet)
        mapping[(file_id, sheet)] = table
    return mapping


def local_source(file, sheet):
    """Tabla local de una hoja; en un libro sin derivados sirve su original ya descargado."""
    if sheet in file["tables"]:
        return file["tables"][sheet]
    original = next((t for t in file["tables"].values() if "original" in t), None)
    return original and {**original, "header_row": header_row_for(file["metadata"], sheet)}


def sheet_source(file):
    """Origen de las hojas de un trabajo: tablas locales o, en línea, los bytes del original."""
    return file["tables"] if "tables" in file else base64.b64decode(file["data"], validate=True)


def plan_sheets(file, plans):
    """Hojas reales de un libro que leen unos planes: las suyas, las de sus vistas o la interna."""
    sheets = []
    for plan in plans:
        source = data_source_of(plan)
        pairs = []
        walk_variables(plan.model_dump(mode="json"), lambda v: pairs.append((v["file_id"], v["sheet"])))
        for file_id, sheet in dict.fromkeys(pairs):
            if file_id != file["id"]:
                continue
            if table_profile_for(file, sheet, source) is None:
                sheets.append(file["metadata"].get("selected_sheet"))
            else:
                sheets.extend(source["sheets"] if is_view(sheet) else [sheet])
    return [sheet for sheet in dict.fromkeys(sheets) if sheet]


def rewrite(payload, mapping):
    payload = copy.deepcopy(payload)

    def visit(variable):
        target = mapping.get((variable["file_id"], variable["sheet"]))
        if target:
            variable["file_id"] = target["id"]

    walk_variables(payload, visit)
    return payload


def virtualize_plan(plan, files):
    """(plan, archivos) con hojas/vistas como tablas propias; sin cambios si no hay ninguna."""
    from app.models.chat import Plan

    source = data_source_of(plan)
    payload = plan.model_dump(mode="json")
    mapping = virtual_tables(payload, files, source)
    if not mapping:
        return plan, files
    virtual = Plan.model_validate(rewrite(payload, mapping))
    used = {f for f, _ in mapping}
    selected_used = {v.file_id for v in virtual.variables}
    kept = [f for f in files if f["id"] not in used or f["id"] in selected_used]
    return virtual, kept + list(mapping.values())


def virtualize_variables(variables, files, source=None):
    payload = [v.model_dump(mode="json") for v in variables]
    mapping = virtual_tables(payload, files, source)
    if not mapping:
        return variables, files
    model = type(variables[0])
    return [model.model_validate(v) for v in rewrite(payload, mapping)], files + list(mapping.values())


# --- Trabajo del subproceso ------------------------------------------------------------------


def virtualize_job(job):
    """Trabajo del worker con tablas virtuales; devuelve (job, inverso id virtual → real)."""
    plan = job["plan"]
    source = plan.get("data_source")
    mapping = virtual_tables(plan, job["files"], source)
    for (_, sheet), target in mapping.items():
        if is_view(sheet):
            columns = plan_columns(plan, sheet)
            # La clave viaja siempre: permite detectar medidas repetidas (independencia).
            for key in source.get("keys") or []:
                if key["left"] not in columns:
                    columns.append(key["left"])
            target["metadata"]["view_columns"] = columns
    if not mapping:
        return job, {}
    job = dict(job)
    job["plan"] = rewrite(plan, mapping)
    if job.get("specification"):
        job["specification"] = rewrite(job["specification"], mapping)
    if job.get("clarifications"):
        job["clarifications"] = rewrite(job["clarifications"], mapping)
    referenced = set()
    walk_variables(job["plan"], lambda v: referenced.add(v["file_id"]))
    job["files"] = [f for f in job["files"] if f["id"] in referenced] + list(mapping.values())
    inverse = {target["id"]: (file_id, sheet) for (file_id, sheet), target in mapping.items()}
    return job, inverse


def devirtualize(value, inverse):
    """Restituye identificadores reales en especificaciones, preguntas y procedencia."""
    if not inverse:
        return value
    value = copy.deepcopy(value)

    def visit(node):
        if isinstance(node, dict):
            for key in ("file_id", "id"):
                if isinstance(node.get(key), str) and node[key] in inverse:
                    node[key] = inverse[node[key]][0]
            for item in node.values():
                visit(item)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    visit(value)
    return value


# --- Materialización con validación previa ---------------------------------------------------


def plan_columns(plan, view):
    """Columnas de la vista que usa el plan (variables, filtros y estratos)."""
    columns = []

    def visit(variable):
        if variable["sheet"] == view and variable["column"] not in columns:
            columns.append(variable["column"])

    walk_variables(plan, visit)
    return columns


def scalar(value):
    return value.isoformat() if isinstance(value, (datetime, date)) else value


def column_kind(values):
    from app.services.profiling import numeric

    kinds = set()
    for value in values:
        if not present(value):
            continue
        kinds.add("numeric" if not isinstance(value, bool) and numeric(value) is not None else "text")
        if len(kinds) > 1:
            break
    return kinds


def materialize(file, data, settings, needed):
    """(encabezados, registros, traza) de la vista; lanza ViewError con motivo en español.

    Corre en el proceso lector. `data` son los bytes del original o `{hoja: tabla local}`. Primero
    lee solo las claves y valida los conteos; después, las columnas usadas.
    """
    from app.services.sheet_tables import opened_sheets, source_sha256

    source = file["metadata"]["view"]
    expected = (source.get("evidence") or {}).get("content_sha256")
    require(
        not expected or expected == source_sha256(data),
        "El libro original cambió desde que se declaró la vista. Solicita una propuesta revisada.",
    )
    names = file["metadata"].get("sheets") or source["sheets"]
    for sheet in source["sheets"]:
        require(sheet in names, f"La hoja «{sheet}» de la vista ya no existe en el libro.")
    # Fórmulas literales, como en la preparación de una hoja: no se evalúan ni se rellenan.
    with opened_sheets(file, data, source["sheets"], settings, formulas=True) as tables:
        profiles = {sheet: {"columns": [{"name": h} for h in table.headers]} for sheet, table in tables.items()}
        shown = {name: (sheet, original) for name, sheet, original in view_columns(source, profiles)}
        for column in needed:
            require(
                column in shown, f"La columna «{column}» ya no existe en la vista. Solicita una propuesta revisada."
            )
        trace = {
            "kind": source["kind"],
            "view": source["view"],
            "sheets": source["sheets"],
            "rows_by_sheet": {s: tables[s].rows for s in source["sheets"]},
            "columns_used": list(needed),
        }
        if source["kind"] == "stacked":
            return list(needed), stacked(source, tables, needed, shown, trace), trace
        return list(needed), joined(source, tables, needed, shown, trace, settings), trace


def joined(source, tables, needed, shown, trace, settings):
    from app.services.workbook_relations import exact_key, normalized_key

    left, right = source["sheets"]
    left_rows, right_rows = tables[left].rows, tables[right].rows
    for key in source["keys"]:
        for side, sheet in (("left", left), ("right", right)):
            require(
                key[side] in tables[sheet].headers,
                f"La columna clave «{key[side]}» ya no existe en la hoja «{sheet}».",
            )
    keyer = normalized_key if source.get("key_match") == "normalized" else exact_key
    left_values = tables[left].columns([k["left"] for k in source["keys"]])
    right_values = tables[right].columns([k["right"] for k in source["keys"]])

    def keys_of(columns, fn):
        out = []
        for row in zip(*columns):
            parts = tuple(fn(value) for value in row)
            out.append(None if any(p is None for p in parts) else parts)
        return out

    lkeys, rkeys = keys_of(left_values, keyer), keys_of(right_values, keyer)
    lc, rc = Counter(k for k in lkeys if k is not None), Counter(k for k in rkeys if k is not None)
    dup_left = any(n > 1 for n in lc.values())
    dup_right = any(n > 1 for n in rc.values())
    cardinality = source.get("cardinality")
    require(
        not (dup_left and dup_right),
        f"La clave se repite en «{left}» y en «{right}»: la unión multiplicaría filas (N:M). No se ejecuta.",
    )
    require(
        not (cardinality == "one_to_one" and (dup_left or dup_right)),
        "Se declaró una relación 1:1, pero hay claves duplicadas. Revisa la clave o solicita otra propuesta.",
    )
    require(
        not (cardinality == "one_to_many" and dup_left),
        f"Se declaró una fila por clave en «{left}», pero hay claves duplicadas en esa hoja.",
    )
    require(
        not (cardinality == "many_to_one" and dup_right),
        f"Se declaró una fila por clave en «{right}», pero hay claves duplicadas en esa hoja.",
    )
    common = lc.keys() & rc.keys()
    inner = sum(lc[k] * rc[k] for k in common)
    left_unmatched = sum(1 for k in lkeys if k is None or k not in rc)
    right_unmatched = sum(1 for k in rkeys if k is None or k not in lc)
    output = inner + (left_unmatched if source.get("join_type") == "left" else 0)
    require(inner > 0, "Ninguna fila tiene pareja con la clave declarada. Revisa la clave antes de ejecutar.")
    if source.get("key_match") != "normalized":
        nl = Counter(k for k in keys_of(left_values, normalized_key) if k is not None)
        nr = Counter(k for k in keys_of(right_values, normalized_key) if k is not None)
        normalized_rows = sum(nr[k] for k in nl.keys() & nr.keys())
        require(
            normalized_rows <= sum(rc[k] for k in common) + max(1, right_rows) * 0.2,
            "Las claves coinciden mucho más al igualar mayúsculas, espacios o ceros a la izquierda: "
            "su representación es incompatible. Solicita una propuesta que lo declare.",
        )
        del nl, nr
    del left_values, right_values
    many = right if cardinality in ("one_to_many", "one_to_one") else left
    many_rows = right_rows if many == right else left_rows
    many_matched = sum(rc[k] for k in common) if many == right else sum(lc[k] for k in common)
    cover = round(100 * many_matched / max(1, many_rows), 1)
    if cardinality == "one_to_one":
        cover = min(cover, round(100 * sum(lc[k] for k in common) / max(1, left_rows), 1))
    require(
        cover >= MIN_COVERAGE,
        f"Solo el {cover:g} % de las filas tiene pareja con la clave declarada (mínimo {MIN_COVERAGE:g} %). "
        "Revisa la clave antes de ejecutar.",
    )
    require(
        output * max(1, len(needed)) <= CELL_LIMIT,
        f"La vista tendría {output} filas y superaría el límite de {CELL_LIMIT} celdas. Reduce columnas o filas.",
    )
    require(
        output <= settings.max_rows,
        f"La vista tendría {output} filas y supera el límite de {settings.max_rows} filas por tabla.",
    )
    lpos = {}
    for index, key in enumerate(rkeys):
        if key is not None:
            lpos.setdefault(key, []).append(index)
    pick = [(shown[c][0] == left, shown[c][1]) for c in needed]
    read = {
        True: iter(tables[left].columns([name for from_left, name in pick if from_left])),
        False: iter(tables[right].columns([name for from_left, name in pick if not from_left])),
    }
    values = [(from_left, next(read[from_left])) for from_left, _ in pick]
    records = []
    for i, key in enumerate(lkeys):
        matches = lpos.get(key, []) if key is not None else []
        if not matches and source.get("join_type") == "left":
            records.append([scalar(column[i]) if from_left else None for from_left, column in values])
        for j in matches:
            records.append([scalar(column[i if from_left else j]) for from_left, column in values])
    trace.update(
        {
            "keys": source["keys"],
            "join_type": source.get("join_type") or "inner",
            "key_match": source.get("key_match", "exact"),
            "cardinality": cardinality,
            "matched_rows": {left: sum(lc[k] for k in common), right: sum(rc[k] for k in common)},
            "unmatched_rows": {left: left_unmatched, right: right_unmatched},
            "output_rows": len(records),
            "coverage_pct": cover,
            "excluded_rows": {left: 0 if source.get("join_type") == "left" else left_unmatched, right: right_unmatched},
        }
    )
    return records


def stacked(source, tables, needed, shown, trace):
    origin = next(name for name, (sheet, _) in shown.items() if sheet == "__origin__")
    total = sum(tables[s].rows for s in source["sheets"])
    # El tamaño se comprueba antes de leer ninguna columna.
    require(
        total * max(1, len(needed)) <= CELL_LIMIT,
        f"La vista apilada tendría {total} filas y superaría el límite de {CELL_LIMIT} celdas.",
    )
    measured = [c for c in needed if c != origin]
    values = {s: dict(zip(measured, tables[s].columns([shown[c][1] for c in measured]))) for s in source["sheets"]}
    conflicts = [c for c in measured if len(set().union(*(column_kind(values[s][c]) for s in source["sheets"]))) > 1]
    require(
        not conflicts,
        "Las hojas guardan con tipos distintos (número y texto) estas columnas: "
        + ", ".join(f"«{c}»" for c in conflicts)
        + ". No se apilan sin revisar la propuesta.",
    )
    records = []
    for sheet in source["sheets"]:
        for i in range(tables[sheet].rows):
            records.append([sheet if c == origin else scalar(values[sheet][c][i]) for c in needed])
    trace.update({"origin_column": origin, "output_rows": len(records)})
    return records


def view_table(file, data, settings, needed):
    """(perfil, registros) de la vista con el mismo perfilado que una hoja, sin overrides globales."""
    from app.services.profiling import table_profile

    headers, records, trace = materialize(file, data, settings, needed)
    require(records, "La vista no contiene filas.")
    require(
        len(records) <= settings.max_rows,
        f"La vista tiene {len(records)} filas y supera el límite de {settings.max_rows} filas por tabla.",
    )
    profile = table_profile(headers, iter(records), settings.model_copy(update={"missing_value_overrides": {}}), "xlsx")
    origin = trace.get("origin_column")
    for column in profile["columns"]:
        if column["name"] == origin:
            # Etiqueta de la hoja de origen: siempre nominal, aunque el nombre de la hoja parezca un número.
            for field in ("min", "max", "mean", "numeric_summary"):
                column.pop(field, None)
            column.update(
                physical_type="text",
                inferred_type="text",
                statistical_type="categorical",
                source_representation="derived",
                type_evidence=None,
                possible_identifier=False,
                semantic_hint="Hoja de origen de cada fila de la vista apilada.",
            )
    remember_trace(file, trace)
    return profile, [dict(zip(headers, row)) for row in records]


TRACES = {}


def trace_key(file):
    return file["metadata"].get("table_of", file["id"]), file["metadata"]["view"]["view"]


def remember_trace(file, trace):
    TRACES[trace_key(file)] = trace


def trace_of(file):
    return TRACES[trace_key(file)]


TRACE_FIELDS = (
    "kind",
    "view",
    "sheets",
    "rows_by_sheet",
    "keys",
    "join_type",
    "key_match",
    "cardinality",
    "matched_rows",
    "unmatched_rows",
    "excluded_rows",
    "output_rows",
    "coverage_pct",
    "origin_column",
)
KIND_TEXT = {"stacked": "apilado", "joined": "unión por clave", "paired": "emparejamiento por identificador"}


def trace_summary(trace):
    """Agregados de la vista: hojas, clave, tipo de unión y conteos; nunca filas ni valores."""
    if not isinstance(trace, dict):
        return None
    return {field: copy.deepcopy(trace[field]) for field in TRACE_FIELDS if trace.get(field) is not None}


def trace_text(trace):
    """Frase en español con la procedencia de una vista derivada."""
    sheets = trace.get("sheets") or []
    names = ", ".join(f"«{s}»" for s in sheets)
    rows = trace.get("rows_by_sheet") or {}
    if trace.get("kind") == "stacked":
        detail = " + ".join(f"{rows.get(s, 0)} de «{s}»" for s in sheets)
        return (
            f"Tabla derivada por apilado de {names}: {trace.get('output_rows', 0)} filas ({detail}); "
            f"la columna «{trace.get('origin_column', ORIGIN_COLUMN)}» indica la hoja de origen."
        )
    keys = ", ".join(
        f"«{k['left']}»" + ("" if k["left"] == k["right"] else f"/«{k['right']}»") for k in trace.get("keys") or []
    )
    join = (
        "conservando todas las filas de la primera hoja"
        if trace.get("join_type") == "left"
        else "solo filas con pareja"
    )
    matched = trace.get("matched_rows") or {}
    lost = trace.get("excluded_rows") or {}
    parts = "; ".join(
        f"«{s}»: {rows.get(s, 0)} filas, {matched.get(s, 0)} con pareja, {lost.get(s, 0)} fuera del análisis"
        for s in sheets
    )
    normalized = (
        " La clave se comparó normalizada (mayúsculas, espacios y ceros a la izquierda)."
        if trace.get("key_match") == "normalized"
        else ""
    )
    return (
        f"Tabla derivada por {KIND_TEXT.get(trace.get('kind'), 'unión')} de {names} con la clave {keys} "
        f"({join}): {trace.get('output_rows', 0)} filas resultantes, {trace.get('coverage_pct', 0):g} % de "
        f"coincidencia. {parts}.{normalized}"
    )
