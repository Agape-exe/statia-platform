"""Estructura del libro en la conversación: evidencia, correcciones y vistas candidatas.

La evidencia la calcula Python en el subproceso acotado y se guarda en
`stage_data.workbook_structure[file_id]` con una huella (original, encabezados corregidos y
correcciones). Las correcciones del usuario viven en `stage_data.workbook_corrections` y
prevalecen sobre la inferencia desde ese turno. El proveedor solo recibe agregados.
"""

import asyncio
import hashlib
import json
import logging
import re

from fastapi import HTTPException

from app.services.formats import WORKBOOKS
from app.services.planning_errors import PlanningError
from app.services.sheet_layout import layout_notes
from app.services.sheet_roles import data_sheets, plain, roles_for
from app.services.table_views import is_view, view_columns, view_name, view_profile
from app.services.workbook_relations import MAX_SHEETS, RELATIONS_VERSION

STRUCTURE_KEY = "workbook_structure"
CORRECTIONS_KEY = "workbook_corrections"
LOCK_WAIT_SECONDS = 20
ASSUME = {"fuerte"}
MENTION = {"media"}


def multi_sheet(file):
    if file.get("file_role") != "dataset" or file.get("file_type") != "xlsx":
        return False
    entries = roles_for(file.get("metadata") or {})
    return sum(e.get("role") == "datos" and e.get("status") == "available" for e in entries) >= 2


def structure_fingerprint(file, corrections):
    metadata = file.get("metadata") or {}
    basis = {
        "file": file["id"],
        "content": metadata.get("content_sha256") or file.get("storage_path"),
        "overrides": metadata.get("header_overrides") or {},
        "corrections": corrections or [],
        "version": RELATIONS_VERSION,
    }
    return hashlib.sha256(json.dumps(basis, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def corrections_for(stage_data, file_id):
    return list(((stage_data or {}).get(CORRECTIONS_KEY) or {}).get(file_id, []))


def stored_structure(stage_data, file):
    item = ((stage_data or {}).get(STRUCTURE_KEY) or {}).get(file["id"])
    if item and item.get("fingerprint") == structure_fingerprint(file, corrections_for(stage_data, file["id"])):
        return item
    return None


async def ensure_structure(store, files, stage_data, settings, lock):
    """Calcula la evidencia que falte o esté obsoleta. Devuelve stage_data actualizado."""
    pending = [f for f in files if multi_sheet(f) and stored_structure(stage_data, f) is None]
    if not pending:
        return stage_data
    from app.services.analysis_worker import run_calculation
    from app.services.derived import opened_tables
    from app.services.execution_preparation import LIMIT_NAMES

    data = dict(stage_data or {})
    structures = dict(data.get(STRUCTURE_KEY) or {})

    def unavailable(**state):
        for file in pending:
            structures[file["id"]] = {"fingerprint": None, **state}
        data[STRUCTURE_KEY] = structures
        return data

    async with opened_tables(store, settings) as open_table:
        originals = []
        for file in pending:
            sheets = data_sheets(file["metadata"])[:MAX_SHEETS]
            originals.append(
                {
                    "id": file["id"],
                    "original_name": file["original_name"],
                    "file_type": file["file_type"],
                    "metadata": {**file["metadata"], "relation_corrections": corrections_for(data, file["id"])},
                    "tables": {sheet: await open_table(file, sheet) for sheet in sheets},
                }
            )
        job = {
            "operation": "relations",
            "files": originals,
            "limits": {name: getattr(settings, name) for name in LIMIT_NAMES},
        }
        try:
            # Un solo subproceso por API: se espera brevemente al motor y, si sigue ocupado, se omite.
            await asyncio.wait_for(lock.acquire(), timeout=LOCK_WAIT_SECONDS)
        except TimeoutError:
            return unavailable(status="pending")
        try:
            output = await run_calculation(job, timeout=45)
        except HTTPException as exc:
            logging.getLogger(__name__).info("Evidencia de relaciones no disponible status=%s", exc.status_code)
            return unavailable(
                status="failed", reason="No se pudo calcular la evidencia de relaciones dentro de los límites."
            )
        finally:
            lock.release()
    for file in pending:
        evidence = output["relations"][file["id"]]
        evidence["status"] = "available"
        evidence["fingerprint"] = structure_fingerprint(file, corrections_for(data, file["id"]))
        structures[file["id"]] = evidence
    data[STRUCTURE_KEY] = structures
    return data


def attach_structure(files, stage_data):
    """Copia en memoria (no persistida) de la evidencia vigente junto a cada libro."""
    out = []
    for file in files:
        structure = stored_structure(stage_data, file) if multi_sheet(file) else None
        if structure:
            file = {
                **file,
                "workbook_structure": structure,
                "workbook_corrections": corrections_for(stage_data, file["id"]),
            }
        out.append(file)
    return out


# --- Perfil de todas las hojas para el proveedor ---------------------------------------------

# Presupuesto de contexto por libro (hasta 30 hojas): las primeras FULL_SHEETS hojas de datos van
# con su perfil agregado completo (rangos, medias, niveles, ausencias y candidatos); el resto, en
# versión compacta (nombres, tipos y ausencias). Una hoja con las mismas columnas y tipos que otra
# anterior lo indica en `same_structure_as` y omite los campos repetidos de tipo. Si aún así el
# contexto excede el límite, `compact_context` recorta columnas de las hojas más largas y lo
# declara en `columns_omitted`; nunca se omiten hojas ni sus dimensiones.
FULL_SHEETS = 6
REPEATED_FIELDS = ("physical_type", "statistical_type", "source_representation", "inferred_type", "type_evidence")


def structure_signature(profile):
    return tuple((c["name"], c["physical_type"], c["statistical_type"]) for c in profile["columns"])


def provider_sheets(file, column_view, *, with_candidates=False, samples=False):
    """Cada hoja del libro con el mismo nivel de detalle; ninguna es «principal»."""
    from app.services.gemini import compact_column, provider_samples
    from app.services.recommendations import candidates_for

    out, seen, full = [], {}, 0
    for entry in roles_for(file.get("metadata") or {}):
        summary = {k: entry[k] for k in ("sheet", "status", "warnings") if k in entry}
        summary["role"] = entry.get("role")
        profile = entry.get("profile")
        if not profile or entry.get("role") != "datos" or entry.get("status") != "available":
            out.append(summary)
            continue
        summary.update(
            {
                k: profile[k]
                for k in ("row_count", "column_count", "missing_count", "ambiguous_missing_count", "duplicate_rows")
                if k in profile
            }
        )
        summary["unit_structure"] = profile.get("unit_structure", [])
        signature = structure_signature(profile)
        detailed = full < FULL_SHEETS
        full += detailed
        columns = [column_view(c) if detailed else compact_column(c) for c in profile["columns"]]
        if signature in seen:
            summary["same_structure_as"] = seen[signature]
            columns = [{k: v for k, v in c.items() if k not in REPEATED_FIELDS} for c in columns]
        else:
            seen[signature] = entry["sheet"]
        summary["columns"] = columns
        if not detailed:
            summary["detail"] = "compact"
        if detailed and with_candidates:
            summary["candidates"] = candidates_for(profile)
        if detailed and samples:
            summary["samples"] = provider_samples(profile)
        out.append(summary)
    return out


def structure_groups(sheets):
    """Grupos de hojas con columnas idénticas («2°A y 2°B tienen las mismas columnas»)."""
    groups = {}
    for entry in sheets:
        if entry.get("columns") is None:
            continue
        groups.setdefault(entry.get("same_structure_as") or entry["sheet"], []).append(entry["sheet"])
    return [members for members in groups.values() if len(members) > 1]


# --- Vistas candidatas ----------------------------------------------------------------------


def pair_decision(corrections, a, b):
    """Última corrección del usuario para el par de hojas (sin orden)."""
    pair = {a, b}
    for item in reversed(corrections or []):
        if set(item.get("sheets", [])) == pair or (len(item.get("sheets", [])) > 2 and pair <= set(item["sheets"])):
            return item
    return None


def relation_source(file, relation, declared=False):
    left, right = relation["left"], relation["right"]
    kind = relation["kind"]
    source = {
        "kind": kind,
        "file_id": file["id"],
        "view": view_name(kind, [left, right]),
        "sheets": [left, right],
        "keys": relation["keys"],
        "join_type": "inner",
        "cardinality": relation["cardinality"] if relation["cardinality"] != "many_to_many" else None,
        "key_match": relation.get("key_match", "exact"),
        "evidence": {
            "confidence": "usuario" if declared else relation["confidence"],
            "coverage_pct": relation.get("coverage_pct"),
            "left_rows": relation.get("left_rows"),
            "right_rows": relation.get("right_rows"),
            "joined_rows": relation.get("joined_rows"),
            "left_distinct": relation.get("left_distinct"),
            "right_distinct": relation.get("right_distinct"),
            "content_sha256": (file.get("metadata") or {}).get("content_sha256"),
            "declared_by_user": declared,
        },
    }
    return source


def stack_source(file, group, declared=False):
    return {
        "kind": "stacked",
        "file_id": file["id"],
        "view": view_name("stacked", group["sheets"]),
        "sheets": group["sheets"],
        "keys": [],
        "join_type": None,
        "cardinality": None,
        "key_match": "exact",
        "origin_column": "hoja_origen",
        "evidence": {
            "confidence": "usuario" if declared else group["confidence"],
            "sheet_rows": [{"sheet": k, "rows": v} for k, v in (group.get("rows") or {}).items()],
            "content_sha256": (file.get("metadata") or {}).get("content_sha256"),
            "declared_by_user": declared,
        },
    }


def candidate_views(file):
    """Fuentes derivadas viables según la evidencia y las correcciones del usuario."""
    structure = file.get("workbook_structure")
    if not structure or structure.get("status") != "available":
        return []
    corrections = file.get("workbook_corrections") or []
    views = []
    for relation in structure.get("relations", []):
        decision = pair_decision(corrections, relation["left"], relation["right"])
        if decision and decision["decision"] == "independent":
            continue
        declared = bool(decision and decision["decision"] == "join")
        if relation["cardinality"] == "many_to_many":
            continue
        if relation["confidence"] in ASSUME | MENTION or (declared and relation.get("declared_by_user")):
            views.append(relation_source(file, relation, declared))
    for group in structure.get("stack_groups", []):
        if not group.get("stackable"):
            continue
        decision = next(
            (
                pair_decision(corrections, a, b)
                for a in group["sheets"]
                for b in group["sheets"]
                if a < b and pair_decision(corrections, a, b)
            ),
            None,
        )
        if decision and decision["decision"] == "independent":
            continue
        views.append(stack_source(file, group, bool(decision and decision["decision"] == "stack")))
    return views


def handling(source):
    """Qué hace el asistente por defecto según la confianza (modo general)."""
    confidence = source["evidence"]["confidence"]
    if confidence in ("fuerte", "usuario"):
        return "assume"
    return "mention"


def provider_structure(file):
    """Contexto agregado para Terra y Gemini por igual: nombres, conteos y porcentajes."""
    structure = file.get("workbook_structure")
    entries = roles_for(file.get("metadata") or {})
    sheets = []
    for entry in entries:
        layout = entry.get("layout") or {}
        item = {"sheet": entry["sheet"], "role": entry.get("role"), "role_reason": entry.get("role_reason")}
        if entry.get("aux_kind"):
            item["aux_kind"] = entry["aux_kind"]
        if layout and not layout.get("legacy"):
            item["header_row"] = layout["header_row"]
        if layout:
            item["reading_notes"] = layout_notes(layout)[:6]
        sheets.append(item)
    result = {"sheets": sheets}
    corrections = file.get("workbook_corrections") or []
    if corrections:
        result["user_corrections"] = [
            {k: c[k] for k in ("sheets", "decision", "keys") if k in c} for c in corrections[-10:]
        ]
    if not structure:
        result["relations_status"] = "not_computed" if multi_sheet(file) else "single_data_sheet"
        return result
    if structure.get("status") != "available":
        result["relations_status"] = structure.get("status", "failed")
        return result
    result["relations_status"] = "available"
    result["pattern"] = structure["pattern"]
    result["summary"] = structure["summary"]
    keep = (
        "id",
        "kind",
        "left",
        "right",
        "keys",
        "key_match",
        "cardinality",
        "confidence",
        "coverage_pct",
        "left_rows",
        "right_rows",
        "left_distinct",
        "right_distinct",
        "left_in_right_pct",
        "right_in_left_pct",
        "joined_rows",
        "reasons",
        "paired_columns",
        "declared_by_user",
    )
    result["relations"] = [{k: r[k] for k in keep if k in r} for r in structure.get("relations", [])]
    result["stack_groups"] = [
        {k: g[k] for k in ("sheets", "confidence", "stackable", "type_conflicts", "rows", "partial") if k in g}
        for g in structure.get("stack_groups", [])
    ]
    if structure.get("pairs_omitted") or structure.get("sheets_omitted"):
        result["omitted"] = {"pairs": structure.get("pairs_omitted", 0), "sheets": structure.get("sheets_omitted", [])}
    profiles = {e["sheet"]: e.get("profile") for e in entries}
    views = []
    for source in candidate_views(file):
        if any(not profiles.get(s) for s in source["sheets"]):
            continue
        profile = view_profile(source, {s: profiles[s] for s in source["sheets"]}, source["evidence"])
        views.append(
            {
                "view": source["view"],
                "kind": source["kind"],
                "sheets": source["sheets"],
                "keys": source["keys"],
                "cardinality": source["cardinality"],
                "confidence": source["evidence"]["confidence"],
                "default_handling": handling(source),
                "estimated_rows": profile["row_count"],
                "repeated_measures": any(u["repeated"] for u in profile["unit_structure"]),
                "columns": [
                    {"name": c["name"], "physical_type": c["physical_type"], "statistical_type": c["statistical_type"]}
                    for c in profile["columns"]
                ],
            }
        )
    result["candidate_views"] = views
    return result


# --- Planes con fuente declarada -------------------------------------------------------------


def bind_data_sources(reply, files):
    """El servidor fija la fuente de una vista referenciada a partir de las candidatas vigentes."""
    known = {f["id"]: f for f in files}
    changed = []
    for plan in reply.proposals:
        views = {(v.file_id, v.sheet) for v in plan.variables if is_view(v.sheet)}
        if not views:
            if plan.data_source is not None:
                plan = plan.model_copy(update={"data_source": None})
            changed.append(plan)
            continue
        unknown = sorted({file_id for file_id, _ in views if file_id not in known})
        if unknown:
            # Mensaje preciso para que el proveedor corrija el identificador, no la estructura del plan.
            raise PlanningError(
                "cross_table_relation",
                f"El file_id {unknown[0]} no corresponde a ningún archivo del proyecto; copia el id exacto del libro.",
            )
        if len(views) != 1:
            raise PlanningError(
                "cross_table_relation",
                "Un plan admite una única vista derivada. Para repetir el análisis en varias secciones o pares "
                "de hojas, devuelve una propuesta por vista (hasta cuatro por turno), cada una con su vista.",
            )
        file_id, view = next(iter(views))
        file = known.get(file_id)
        candidates = {c["view"]: c for c in candidate_views(file)} if file else {}
        if view not in candidates:
            raise PlanningError(
                "cross_table_relation",
                f"La vista «{view}» no está entre las fuentes disponibles del "
                "libro. Usa una de candidate_views o analiza las hojas por separado.",
            )
        from app.models.chat import DataSource

        # La vista ya declara la unión desde la evidencia: se descartan joins propuestos por el modelo.
        changed.append(
            plan.model_copy(update={"data_source": DataSource.model_validate(candidates[view]), "joins": []})
        )
    return reply.model_copy(update={"proposals": changed})


def validate_data_source(plan, files):
    """Revalida la fuente declarada contra la evidencia y las correcciones vigentes."""
    source = plan.data_source
    views = {(v.file_id, v.sheet) for v in plan.variables if is_view(v.sheet)}
    if source is None:
        if views:
            raise PlanningError("cross_table_relation", "El plan usa una vista sin declarar su fuente de datos.")
        return
    if views != {(source.file_id, source.view)}:
        raise PlanningError(
            "cross_table_relation", "Las variables deben referenciar la vista declarada en la fuente de datos."
        )
    file = next((f for f in files if f["id"] == source.file_id), None)
    if not file or file.get("file_type") != "xlsx":
        raise PlanningError("cross_table_relation", "La fuente declarada debe pertenecer a un libro asociado.")
    entries = {e["sheet"]: e for e in roles_for(file.get("metadata") or {})}
    for sheet in source.sheets:
        entry = entries.get(sheet)
        if not entry or entry.get("status") != "available" or entry.get("role") != "datos":
            raise PlanningError("cross_table_relation", f"La hoja «{sheet}» no es una hoja de datos legible del libro.")
    if source.kind in ("joined", "paired"):
        if len(source.sheets) != 2 or not source.keys:
            raise PlanningError("cross_table_relation", "Una unión declara exactamente dos hojas y su clave.")
        if source.kind == "paired" and (source.cardinality != "one_to_one" or source.join_type != "inner"):
            raise PlanningError("cross_table_relation", "Un pareado exige relación 1:1 y unión interna.")
        if source.cardinality is None:
            raise PlanningError(
                "cross_table_relation", "La unión necesita una cardinalidad 1:1 o 1:N confirmada por la evidencia."
            )
    decision = pair_decision(file.get("workbook_corrections"), *source.sheets[:2]) if len(source.sheets) >= 2 else None
    if decision and decision["decision"] == "independent":
        raise PlanningError(
            "cross_table_relation", "El usuario indicó que esas hojas no se relacionan; analízalas por separado."
        )
    candidates = {c["view"]: c for c in candidate_views(file)}
    expected = candidates.get(source.view)
    if expected is None:
        raise PlanningError(
            "cross_table_relation",
            "No hay evidencia vigente que respalde esta vista. "
            "Pide la comprensión del libro o analiza las hojas por separado.",
        )
    declared = source.model_dump(mode="json")
    for key in ("kind", "sheets", "keys", "cardinality", "key_match"):
        if declared.get(key) != expected.get(key):
            raise PlanningError(
                "cross_table_relation", "La fuente declarada no coincide con la evidencia vigente del libro."
            )
    profiles = {e: entries[e]["profile"] for e in source.sheets}
    names = {name for name, _, _ in view_columns(declared, profiles)}
    for variable in plan.variables:
        if is_view(variable.sheet) and variable.column not in names:
            raise PlanningError("column_reference", f"Columna inexistente en la vista: {variable.column}.")


def check_corrections(plan, stage_data):
    """Una corrección posterior a la aceptación invalida el plan que dependía de esa relación."""
    source = plan.data_source
    if source is None:
        return
    decision = pair_decision(corrections_for(stage_data, source.file_id), *source.sheets[:2])
    if decision and decision["decision"] == "independent":
        raise HTTPException(
            409,
            "Indicaste que esas hojas no se relacionan. Este plan dependía de esa relación; "
            "solicita una propuesta nueva.",
        )


def describe_source(source):
    """Frase en lenguaje claro de la fuente declarada (tarjeta, narración y exportaciones)."""
    if not source:
        return None
    sheets = source["sheets"]
    evidence = source.get("evidence") or {}
    if source["kind"] == "stacked":
        return (
            f"Apilaré las hojas {', '.join(f'«{s}»' for s in sheets)} en una sola tabla con la columna "
            f"«{source.get('origin_column') or 'hoja_origen'}» que indica la hoja de origen."
        )
    key = source["keys"][0]["left"]
    coverage = evidence.get("coverage_pct")
    match = f", {coverage:g} % de coincidencia" if isinstance(coverage, (int, float)) else ""
    if source["kind"] == "paired":
        return f"Emparejaré «{sheets[0]}» y «{sheets[1]}» por «{key}»{match}: cada fila es un par antes/después."
    detail = (
        " (varias filas por unidad: medidas repetidas)"
        if source.get("cardinality") in ("one_to_many", "many_to_one")
        else ""
    )
    return f"Uniré «{sheets[0]}» y «{sheets[1]}» por «{key}»{match}{detail}."


# --- Correcciones del usuario ------------------------------------------------------------


INDEPENDENT_TEXT = re.compile(
    r"\b(?:no se relacionan|no estan relacionadas|no tienen relacion|son independientes|no (?:las )?unas|no unir|"
    r"no las combines|no se unen)\b"
)
JOIN_TEXT = re.compile(r"\b(?:se unen|unelas|unir(?:las)?|relacionan|se relacionan|enlazalas|cruzalas) por\b")


def text_correction(text, files):
    """Corrección explícita en el chat; solo si es inequívoca (hojas y clave reconocibles)."""
    normalized = plain(text)
    books = [f for f in files if multi_sheet(f)]
    if not books:
        return None
    for file in books:
        data_sheets = [e["sheet"] for e in roles_for(file["metadata"]) if e.get("role") == "datos"]
        named = [s for s in data_sheets if re.search(rf"(?:^|\s){re.escape(plain(s))}(?:\s|$)", normalized)]
        sheets = named if len(named) >= 2 else data_sheets if len(data_sheets) == 2 else None
        if INDEPENDENT_TEXT.search(normalized) and sheets:
            return file, {"sheets": sheets, "decision": "independent", "source": "chat"}
        if JOIN_TEXT.search(normalized) and sheets and len(sheets) == 2:
            column = re.search(r"por\s+`([^`]{1,240})`", text) or re.search(
                r"por\s+([\w.\- ]{1,80}?)(?:[.,;?!]|$)", text
            )
            if not column:
                continue
            name = column.group(1).strip()
            profiles = {e["sheet"]: e.get("profile") for e in roles_for(file["metadata"])}
            found = []
            for sheet in sheets:
                match = next(
                    (
                        c["name"]
                        for c in (profiles.get(sheet) or {}).get("columns", [])
                        if plain(c["name"]) == plain(name)
                    ),
                    None,
                )
                found.append(match)
            if all(found):
                return file, {
                    "sheets": sheets,
                    "decision": "join",
                    "source": "chat",
                    "keys": [{"left": found[0], "right": found[1]}],
                }
    return None


def apply_correction(stage_data, file_id, correction):
    data = dict(stage_data or {})
    corrections = dict(data.get(CORRECTIONS_KEY) or {})
    items = [c for c in corrections.get(file_id, []) if set(c.get("sheets", [])) != set(correction["sheets"])]
    if correction["decision"] != "reset":
        items.append(correction)
    corrections[file_id] = items[-20:]
    data[CORRECTIONS_KEY] = corrections
    return data


def correction_message(correction):
    sheets = " y ".join(f"«{s}»" for s in correction["sheets"])
    if correction["decision"] == "independent":
        return (
            f"Entendido: trataré {sheets} como hojas independientes y no las uniré. Las propuestas que dependían "
            "de esa relación dejan de ser válidas; puedo recomendarte análisis por hoja."
        )
    if correction["decision"] == "join":
        key = correction["keys"][0]
        same = key["left"] == key["right"]
        return (
            f"Entendido: consideraré que {sheets} se relacionan por «{key['left']}»"
            + ("" if same else f" / «{key['right']}»")
            + ". Python comprobará la coincidencia y la cardinalidad antes de proponer o ejecutar una unión."
        )
    if correction["decision"] == "stack":
        return f"Entendido: consideraré apilar {sheets} si tienen las mismas columnas y tipos compatibles."
    return f"Restablecí la estructura detectada para {sheets}."


# Órdenes deterministas por chat; se interpretan sin llamar al proveedor.
SHEET_COMMAND = re.compile(
    r"^(?:por favor )?(?:usa|utiliza|usar|utilizar|cambia a|cambiar a|elige|selecciona|toma|trabaja con|"
    r"enfocate en|enfoca los analisis en|centrate en|concentrate en)"
    r"(?: como (?:hoja )?principal)? (?:la )?hoja (?P<sheet>.+?)(?: como (?:hoja )?principal)?(?: por favor)?$"
    r"|^(?:la )?hoja principal (?:es|sera|debe ser) (?:la )?(?:hoja )?(?P<named>.+)$"
)
HEADER_COMMAND = re.compile(
    r"\b(?:encabezados?|cabeceras?|tabla|datos)\b.{0,80}?\b(?:empiezan?|comienzan?|inician?|estan?|van?|"
    r"se encuentran?)\b.{0,20}?\bfila (?P<row>\d{1,3})$"
)


def xlsx_books(files):
    return [f for f in files if f.get("file_role") == "dataset" and f.get("file_type") in WORKBOOKS]


def named_sheets(normalized, files):
    """(archivo, hoja) cuyo nombre aparece completo en el texto normalizado."""
    return [
        (file, sheet)
        for file in xlsx_books(files)
        for sheet in (file.get("metadata") or {}).get("sheets") or []
        if plain(sheet) and re.search(rf"(?:^|\s){re.escape(plain(sheet))}(?:\s|$)", normalized)
    ]


def sheet_command(text, files):
    """«usa la hoja X» / «enfócate en la hoja X»: (archivo, hoja) si la hoja se reconoce en un único libro.

    No cambia ningún estado global: solo enfoca las propuestas del asistente en esa hoja.
    """
    match = SHEET_COMMAND.search(plain(text))
    if not match:
        return None
    wanted = match.group("sheet") or match.group("named")
    found = [
        (file, sheet)
        for file in xlsx_books(files)
        for sheet in (file.get("metadata") or {}).get("sheets") or []
        if plain(sheet) == wanted
    ]
    return found[0] if len(found) == 1 else None


def header_command(text, files):
    """«la tabla empieza en la fila 3» o «el encabezado de la hoja X está en la fila 3».

    Devuelve (archivo, hoja, fila); el archivo es None si la hoja no puede determinarse.
    Sin hoja nombrada solo se resuelve si el único libro tiene una única hoja de datos.
    """
    normalized = plain(text)
    match = HEADER_COMMAND.search(normalized)
    books = xlsx_books(files)
    if not match or not books:
        return None
    row = int(match.group("row"))
    named = named_sheets(normalized, files)
    if len(named) == 1:
        return named[0][0], named[0][1], row
    if not named and len(books) == 1:
        data = [e["sheet"] for e in roles_for(books[0]["metadata"]) if e.get("role") == "datos"]
        if len(data) == 1:
            return books[0], data[0], row
    return None, None, row
