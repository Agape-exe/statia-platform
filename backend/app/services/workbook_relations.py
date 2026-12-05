"""Evidencia determinista de relaciones entre hojas de datos de un mismo libro.

Se ejecuta en el subproceso de cálculo (barrera de memoria y tiempo). Lee los valores de
las hojas, pero solo devuelve agregados: nombres de hojas y columnas, conteos y
porcentajes. Nunca devuelve valores de observaciones ni claves concretas.

Umbrales de confianza (documentados en STATISTICAL_ENGINE.md):
- fuerte: clave única en al menos un lado, cobertura del lado «muchos» >= 95 %, tipos y
  representación compatibles sin normalizar y nombres coherentes.
- media: clave única en al menos un lado y cobertura >= 70 % (o fuerte que requiere
  igualar representación: mayúsculas, espacios o ceros a la izquierda).
- débil: cobertura >= 30 % o claves repetidas en ambos lados (N:M).
- Por debajo de 30 % no se informa relación.
"""

import hashlib
import io
import json
import re
from collections import Counter
from datetime import date, datetime
from itertools import combinations

from openpyxl import load_workbook

from app.services.sheet_layout import present, read_table
from app.services.sheet_roles import plain, roles_for
from app.services.workbook import header_row_for, stored_layout, validate_archive

RELATIONS_VERSION = 1
STRONG, MEDIUM, WEAK = 95.0, 70.0, 30.0
PAIRED_MEDIUM = 80.0
MAX_SHEETS = 10
MAX_PAIRS = 45
MAX_KEYS_PER_PAIR = 3
ID_NAME = re.compile(r"(?:^|\s)(?:id|cod|codigo|clave|key|folio|dni|nro|numero|code)(?:\s|$)|(?:^|\s)id\w+|\w+id$")
CONFIDENCE_ORDER = {"fuerte": 3, "media": 2, "debil": 1}


def fingerprint(data, metadata):
    """Huella del original y de las correcciones de encabezado que cambian su lectura."""
    digest = hashlib.sha256(data).hexdigest()
    overrides = json.dumps((metadata or {}).get("header_overrides") or {}, sort_keys=True)
    return hashlib.sha256(f"{digest}:{overrides}:{RELATIONS_VERSION}".encode()).hexdigest()


def exact_key(value):
    if not present(value):
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def normalized_key(value):
    """Igualación declarada: espacios exteriores, mayúsculas y ceros a la izquierda."""
    key = exact_key(value)
    if key is None:
        return None
    key = " ".join(key.split()).casefold()
    if key.isdigit():
        key = key.lstrip("0") or "0"
    return key


def identifier_like(name, column):
    return bool(column.get("possible_identifier")) or bool(ID_NAME.search(plain(name)))


def key_candidate(column):
    """Columnas que pueden actuar de clave: no fechas ni medidas con decimales."""
    if column.get("possible_temporal") or column.get("physical_type") in ("empty", "boolean"):
        return False
    summary = column.get("numeric_summary") or {}
    if column.get("physical_type") == "numeric" and summary and not summary.get("integers", True):
        return False
    return True


def names_coherent(a, b):
    pa, pb = plain(a), plain(b)
    if pa == pb:
        return True
    ta, tb = set(pa.split()) - {"id", "cod", "codigo"}, set(pb.split()) - {"id", "cod", "codigo"}
    return bool(ta & tb)


def side_stats(values, keyer):
    keys = [keyer(v) for v in values]
    counts = Counter(k for k in keys if k is not None)
    return counts, sum(k is None for k in keys)


def compare(left_values, right_values, keyer):
    lc, lm = side_stats(left_values, keyer)
    rc, rm = side_stats(right_values, keyer)
    common = lc.keys() & rc.keys()
    l_unique = all(c == 1 for c in lc.values())
    r_unique = all(c == 1 for c in rc.values())
    return {
        "left_distinct": len(lc),
        "right_distinct": len(rc),
        "left_missing": lm,
        "right_missing": rm,
        "left_unique": l_unique,
        "right_unique": r_unique,
        "left_in_right_pct": round(100 * len(common) / len(lc), 1) if lc else 0.0,
        "right_in_left_pct": round(100 * len(common) / len(rc), 1) if rc else 0.0,
        "left_rows_matched_pct": round(100 * sum(lc[k] for k in common) / max(1, len(left_values)), 1),
        "right_rows_matched_pct": round(100 * sum(rc[k] for k in common) / max(1, len(right_values)), 1),
        "joined_rows": sum(lc[k] * rc[k] for k in common),
    }


def cardinality(stats):
    if stats["left_unique"] and stats["right_unique"]:
        return "one_to_one"
    if stats["left_unique"]:
        return "one_to_many"
    if stats["right_unique"]:
        return "many_to_one"
    return "many_to_many"


def coverage(stats, kind):
    """Cobertura relevante: filas del lado «muchos» (o el mínimo en 1:1) con pareja."""
    if kind == "one_to_many":
        return stats["right_rows_matched_pct"]
    if kind == "many_to_one":
        return stats["left_rows_matched_pct"]
    return min(stats["left_rows_matched_pct"], stats["right_rows_matched_pct"])


def confidence_for(kind, cover, coherent, compatible, normalized):
    if kind == "many_to_many":
        return "debil" if cover >= WEAK else None
    if cover >= STRONG and coherent and compatible and not normalized:
        return "fuerte"
    if cover >= MEDIUM and compatible:
        return "media"
    return "debil" if cover >= WEAK else None


def read_sheets(data, metadata, names, settings, data_only=True):
    """Encabezados y registros de las hojas de datos, con la misma región que el perfil."""
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=data_only, keep_links=False)
    tables = {}
    try:
        for name in names:
            layout = stored_layout(metadata, name)
            override = header_row_for(metadata, name)
            usable = layout if layout and not layout.get("legacy") else None
            headers, records, _ = read_table(
                book[name],
                settings.max_rows,
                settings.max_columns,
                layout=usable,
                header_row=None if usable else override,
            )
            tables[name] = (headers, records)
    finally:
        book.close()
    return tables


def evaluate_pair(left, right, tables, profiles):
    lh, lr = tables[left]
    rh, rr = tables[right]
    lcols = {c["name"]: c for c in profiles[left]["columns"]}
    rcols = {c["name"]: c for c in profiles[right]["columns"]}
    shared = [h for h in lh if h in rcols]
    candidates = []
    for a in lh:
        for b in rh:
            ca, cb = lcols.get(a), rcols.get(b)
            if not ca or not cb or not key_candidate(ca) or not key_candidate(cb):
                continue
            same = plain(a) == plain(b)
            ids = identifier_like(a, ca) and identifier_like(b, cb) and names_coherent(a, b)
            if not (same or ids):
                continue
            # Columnas compartidas sin aspecto de identificador (medidas, categorías) solo son
            # candidatas si son únicas en alguna hoja.
            if (
                same
                and not ids
                and not (
                    ca.get("unique") == profiles[left]["row_count"] or cb.get("unique") == profiles[right]["row_count"]
                )
            ):
                continue
            candidates.append((a, b, ids))
    results = []
    for a, b, ids in candidates:
        result = key_evidence(a, b, ids or plain(a) == plain(b), tables[left], tables[right], lcols, rcols)
        if result["confidence"] is not None:
            results.append(result)
    results.sort(key=lambda r: (-CONFIDENCE_ORDER[r["confidence"]], -r["coverage_pct"], r["keys"][0]["left"]))
    best = results[:MAX_KEYS_PER_PAIR]
    if not best:
        return None, shared
    return orient(best[0], left, right, shared, len(best) - 1), shared


def key_evidence(a, b, coherent, left_table, right_table, lcols, rcols):
    """Contención, cardinalidad y confianza de una clave concreta (sin valores en la salida)."""
    lh, lr = left_table
    rh, rr = right_table
    li, ri = lh.index(a), rh.index(b)
    lvals, rvals = [r[li] for r in lr], [r[ri] for r in rr]
    exact = compare(lvals, rvals, exact_key)
    norm = compare(lvals, rvals, normalized_key)
    kind = cardinality(exact)
    normalized = coverage(norm, cardinality(norm)) > coverage(exact, kind) + 0.5
    stats, kind = (norm, cardinality(norm)) if normalized else (exact, kind)
    cover = coverage(stats, kind)
    compatible = lcols[a]["physical_type"] == rcols[b]["physical_type"] or normalized
    level = confidence_for(kind, cover, coherent, compatible, normalized)
    reasons = []
    if kind == "many_to_many":
        reasons.append("Los valores se repiten en ambas hojas: unirlas multiplicaría filas (N:M).")
    if normalized:
        reasons.append("Las claves solo coinciden al igualar mayúsculas, espacios o ceros a la izquierda.")
    if lcols[a]["physical_type"] != rcols[b]["physical_type"]:
        reasons.append("La clave se guarda como número en una hoja y como texto en la otra.")
    if cover < MEDIUM:
        reasons.append(f"Solo el {cover:g} % de las filas tiene pareja con esta clave.")
    return {
        "keys": [{"left": a, "right": b}],
        "key_match": "normalized" if normalized else "exact",
        "cardinality": kind,
        "confidence": level,
        "coverage_pct": cover,
        **stats,
        "left_rows": len(lr),
        "right_rows": len(rr),
        "reasons": reasons,
    }


def orient(best, left, right, shared, alternatives=0):
    top = dict(best)
    # Orientación legible: la hoja «uno» a la izquierda.
    if top["cardinality"] == "many_to_one":
        top = flip(top)
        left, right = right, left
    top.update(left=left, right=right, alternatives=alternatives)
    key_names = {top["keys"][0]["left"], top["keys"][0]["right"]}
    measures = [c for c in shared if c not in key_names]
    if (
        top["cardinality"] == "one_to_one"
        and measures
        and min(top["left_in_right_pct"], top["right_in_left_pct"]) >= PAIRED_MEDIUM
    ):
        top["kind"] = "paired"
        top["paired_columns"] = measures[:20]
        if top["confidence"] == "fuerte" and min(top["left_in_right_pct"], top["right_in_left_pct"]) < STRONG:
            top["confidence"] = "media"
    else:
        top["kind"] = "joined"
    return top


def flip(item):
    swap = {
        "left_distinct": "right_distinct",
        "left_missing": "right_missing",
        "left_unique": "right_unique",
        "left_in_right_pct": "right_in_left_pct",
        "left_rows_matched_pct": "right_rows_matched_pct",
        "left_rows": "right_rows",
    }
    out = dict(item)
    for a, b in swap.items():
        out[a], out[b] = item[b], item[a]
    out["keys"] = [{"left": k["right"], "right": k["left"]} for k in item["keys"]]
    out["cardinality"] = {"many_to_one": "one_to_many", "one_to_many": "many_to_one"}.get(
        item["cardinality"], item["cardinality"]
    )
    return out


def compatible_type(a, b):
    return a == b or "empty" in (a, b)


def stack_groups(names, profiles):
    """Hojas con exactamente las mismas columnas; los tipos incompatibles bloquean el apilado."""
    groups = []
    signature = {}
    for name in names:
        signature.setdefault(tuple(c["name"] for c in profiles[name]["columns"]), []).append(name)
    for columns, members in signature.items():
        if len(members) < 2:
            continue
        conflicts = [
            c
            for i, c in enumerate(columns)
            if len({profiles[m]["columns"][i]["physical_type"] for m in members} - {"empty"}) > 1
        ]
        groups.append(
            {
                "sheets": members,
                "columns": list(columns),
                "confidence": "media" if conflicts else "fuerte",
                "stackable": not conflicts,
                "type_conflicts": conflicts[:20],
                "rows": {m: profiles[m]["row_count"] for m in members},
            }
        )
    # Solape parcial (>= 80 % de columnas comunes) como evidencia media, sin columnas extra.
    for a, b in combinations(names, 2):
        if any(a in g["sheets"] and b in g["sheets"] for g in groups):
            continue
        ca = [c["name"] for c in profiles[a]["columns"]]
        cb = {c["name"] for c in profiles[b]["columns"]}
        common = [c for c in ca if c in cb]
        union = len(set(ca) | cb)
        if union and len(common) / union >= 0.8 and len(common) >= 2:
            ta = {c["name"]: c["physical_type"] for c in profiles[a]["columns"]}
            tb = {c["name"]: c["physical_type"] for c in profiles[b]["columns"]}
            conflicts = [c for c in common if not compatible_type(ta[c], tb[c])]
            groups.append(
                {
                    "sheets": [a, b],
                    "columns": common,
                    "confidence": "media",
                    "stackable": not conflicts,
                    "type_conflicts": conflicts[:20],
                    "partial": True,
                    "rows": {a: profiles[a]["row_count"], b: profiles[b]["row_count"]},
                }
            )
    return groups


def pattern_for(relations, groups, count):
    if count < 2:
        return "single"
    strong = [r for r in relations if r["confidence"] in ("fuerte", "media")]
    kinds = {r["kind"] for r in strong}
    if (
        "paired" in kinds
        and len(kinds) == 1
        and not any(g["stackable"] for g in groups if g["confidence"] == "fuerte" and len(g["sheets"]) > 2)
    ):
        return "paired"
    if strong and any(g["stackable"] and g["confidence"] == "fuerte" for g in groups):
        return "mixed"
    if strong:
        return "related"
    if any(g["stackable"] for g in groups):
        return "stackable"
    return "independent"


def percent(value):
    return f"{value:g} %"


def summary_text(evidence):
    """Frase determinista en español; el proveedor la reescribe con naturalidad."""
    parts = []
    for r in evidence["relations"]:
        key = (
            r["keys"][0]["left"]
            if r["keys"][0]["left"] == r["keys"][0]["right"]
            else (f"{r['keys'][0]['left']}/{r['keys'][0]['right']}")
        )
        label = {"fuerte": "fuerte", "media": "media", "debil": "débil"}[r["confidence"]]
        if r["kind"] == "paired":
            parts.append(
                f"`{r['left']}` y `{r['right']}` parecen mediciones pareadas por `{key}` "
                f"({percent(min(r['left_in_right_pct'], r['right_in_left_pct']))} de coincidencia; evidencia {label})."
            )
        elif r["cardinality"] == "many_to_many":
            parts.append(
                f"`{r['left']}` y `{r['right']}` comparten `{key}`, pero se repite en ambas (N:M): no se unirán."
            )
        else:
            parts.append(
                f"`{r['left']}` y `{r['right']}` se relacionan por `{key}` "
                f"({percent(r['coverage_pct'])} de las filas con pareja; {CARDINALITY_TEXT[r['cardinality']]}; evidencia {label})."
            )
    for g in evidence["stack_groups"]:
        names = ", ".join(f"`{s}`" for s in g["sheets"])
        parts.append(
            f"{names} tienen las mismas columnas y podrían apilarse."
            if g["stackable"]
            else f"{names} tienen columnas parecidas pero tipos incompatibles; no se apilarán."
        )
    if not parts and len(evidence["data_sheets"]) > 1:
        parts.append("No se encontró evidencia de relación entre las hojas de datos: se tratarán por separado.")
    if evidence.get("sheets_omitted"):
        parts.append(
            f"Por límite, no se evaluaron relaciones de {len(evidence['sheets_omitted'])} hoja(s): "
            + ", ".join(f"`{s}`" for s in evidence["sheets_omitted"][:5])
            + "."
        )
    if evidence.get("pairs_omitted"):
        parts.append(f"Por límite, se omitieron {evidence['pairs_omitted']} pares de hojas sin evaluar.")
    return " ".join(parts)


CARDINALITY_TEXT = {
    "one_to_one": "1:1",
    "one_to_many": "1:N, una fila de la primera por varias de la segunda",
    "many_to_one": "N:1",
    "many_to_many": "N:M",
}


def workbook_evidence(file, data, settings):
    metadata = file["metadata"]
    validate_archive(data, settings)
    entries = roles_for(metadata)
    profiles = {e["sheet"]: e["profile"] for e in entries if e.get("profile")}
    data_names = [e["sheet"] for e in entries if e.get("role") == "datos" and e.get("status") == "available"]
    evaluated_names = data_names[:MAX_SHEETS]
    evidence = {
        "version": RELATIONS_VERSION,
        "file_id": file["id"],
        "fingerprint": fingerprint(data, metadata),
        "data_sheets": data_names,
        "auxiliary_sheets": [
            {"sheet": e["sheet"], "aux_kind": e.get("aux_kind"), "reason": e.get("role_reason")}
            for e in entries
            if e.get("role") == "auxiliar"
        ],
        "unreadable_sheets": [
            {"sheet": e["sheet"], "reason": e.get("role_reason")} for e in entries if e.get("role") == "ilegible"
        ],
        "sheets_omitted": data_names[MAX_SHEETS:],
        "relations": [],
        "stack_groups": [],
        "pairs_evaluated": 0,
        "pairs_omitted": 0,
    }
    if len(evaluated_names) >= 2:
        tables = read_sheets(data, metadata, evaluated_names, settings)
        pairs = list(combinations(evaluated_names, 2))
        evidence["pairs_omitted"] = max(0, len(pairs) - MAX_PAIRS)
        for left, right in pairs[:MAX_PAIRS]:
            relation, _ = evaluate_pair(left, right, tables, profiles)
            evidence["pairs_evaluated"] += 1
            if relation:
                relation["id"] = f"r{len(evidence['relations']) + 1}"
                evidence["relations"].append(relation)
        evidence["stack_groups"] = stack_groups(evaluated_names, profiles)
        declared_joins(evidence, metadata.get("relation_corrections") or [], tables, profiles)
        del tables
    evidence["pattern"] = pattern_for(evidence["relations"], evidence["stack_groups"], len(data_names))
    evidence["summary"] = summary_text(evidence)
    return evidence


def declared_joins(evidence, corrections, tables, profiles):
    """Claves indicadas por el usuario: se evalúan igual y prevalecen sobre la inferencia."""
    for item in corrections:
        if item.get("decision") != "join" or len(item.get("sheets", [])) != 2 or not item.get("keys"):
            continue
        left, right = item["sheets"]
        key = item["keys"][0]
        if left not in tables or right not in tables:
            continue
        lcols = {c["name"]: c for c in profiles[left]["columns"]}
        rcols = {c["name"]: c for c in profiles[right]["columns"]}
        if key["left"] not in lcols or key["right"] not in rcols:
            continue
        result = key_evidence(key["left"], key["right"], True, tables[left], tables[right], lcols, rcols)
        result["confidence"] = result["confidence"] or "debil"
        shared = [h for h in tables[left][0] if h in rcols]
        relation = orient(result, left, right, shared)
        relation["declared_by_user"] = True
        evidence["relations"] = [r for r in evidence["relations"] if {r["left"], r["right"]} != {left, right}]
        relation["id"] = f"r{len(evidence['relations']) + 1}"
        evidence["relations"].append(relation)


def relations_job(job):
    """Operación del worker: evidencia por libro, solo agregados."""
    import base64

    from app.core.config import Settings

    settings = Settings(_env_file=None, **job["limits"])
    output = {}
    for file in job["files"]:
        data = base64.b64decode(file["data"], validate=True)
        output[file["id"]] = workbook_evidence(file, data, settings)
    return {"relations": output}
