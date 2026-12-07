"""Relectura acotada y decisiones locales a la ejecución; nunca escribe originales."""

import itertools
import re
from dataclasses import dataclass

from app.models.analysis import ExecutionSpec
from app.models.chat import Plan
from app.services.profiling import numeric
from app.services.statistics.catalog import CATALOG

QUANTITATIVE = {"continuous", "discrete"}
CATEGORICAL = {"nominal", "binary", "ordinal"}
# Filas por lote entre el proceso lector y el de cálculo.
READ_BATCH = 20_000
COMPARISONS = {"student_t", "welch_t", "anova", "welch_anova"}
INDEPENDENT_GROUPS = COMPARISONS | {"mann_whitney", "kruskal"}


class AnalysisError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise AnalysisError(message)


def key(variable):
    return variable.file_id, variable.sheet, variable.column


def sources(plan):
    steps = plan.components if plan.procedure == "integral" else [plan]
    selectors = {key(v) for v in plan.variables if v.role == "filter"}
    step_selectors = {key(v) for s in steps for v in s.variables if v.role == "filter"}
    if not selectors and not step_selectors:
        return steps
    require(
        selectors <= {key(f.variable) for f in plan_filters(plan)} and step_selectors <= selectors,
        "Cada variable exclusiva de filtro debe estar declarada con sus valores en el plan.",
    )
    require(
        not any(key(v) in selectors and v.role != "filter" for s in [plan, *steps] for v in s.variables),
        "Una variable exclusiva de filtro no puede tener simultáneamente un rol de análisis.",
    )
    projected = [s.model_copy(update={"variables": [v for v in s.variables if v.role != "filter"]}) for s in steps]
    require(
        all(s.variables for s in projected), "Cada procedimiento necesita una variable de análisis además del filtro."
    )
    return projected


def component_order(plan):
    pending = set(range(len(sources(plan))))
    ordered = []
    while pending:
        ready = sorted(i for i in pending if set(getattr(sources(plan)[i], "depends_on", [])) <= set(ordered))
        require(
            bool(ready),
            "Las dependencias del plan son cíclicas o apuntan a componentes inexistentes. Revisa la propuesta.",
        )
        ordered.extend(ready)
        pending.difference_update(ready)
    return ordered


def plan_filters(plan):
    legacy = plan.comparison.filters if plan.comparison else []
    require(
        not plan.filters or not legacy or plan.filters == legacy,
        "El plan contiene filtros contradictorios. Solicita una propuesta revisada.",
    )
    return plan.filters or legacy


def active_spec(plan, spec):
    """Decisiones de las columnas usadas; las demás se conservan en la auditoría."""
    active = {key(v) for c in spec.components for v in sources(plan)[c.source_index].variables}
    active.update(key(f.variable) for f in spec.filters)
    if plan.comparison and plan.comparison.strata:
        active.add(key(plan.comparison.strata.variable))
    return spec.model_copy(update={"decisions": [d for d in spec.decisions if key(d.variable) in active]})


def validate_spec(plan: Plan, spec: ExecutionSpec, *, require_confirmation=True, check_products=True):
    from app.services.plan_capabilities import validate_products
    from app.services.planning_errors import PlanningError

    try:
        if check_products:
            validate_products(plan, decisions=spec.decisions, execution_components=spec.components)
    except PlanningError as exc:
        raise AnalysisError(str(exc)) from None
    if require_confirmation:
        require(spec.decisions_confirmed, "Confirma las decisiones de ejecución antes de calcular.")
    require(not plan.joins, "Las uniones entre tablas no están implementadas. Solicita análisis separados.")
    components = sources(plan)
    component_order(plan)
    require(bool(components), "El plan integral antiguo no declara componentes. Solicita una propuesta actualizada.")
    require(
        (
            len({c.source_index for c in spec.components}) == len(spec.components)
            and all(c.source_index < len(components) for c in spec.components)
            and (
                spec.partial_execution
                or sorted(c.source_index for c in spec.components) == list(range(len(components)))
            )
        ),
        "Debes resolver exactamente una vez cada componente del plan, sin omisiones.",
    )
    expected = {key(v) for v in plan.variables}
    decisions = {key(d.variable): d for d in spec.decisions}
    require(
        len(decisions) == len(spec.decisions) and set(decisions) == expected,
        "Confirma los tipos y las ausencias de todas las variables del plan, sin agregar otras.",
    )
    for d in spec.decisions:
        require(
            not (set(d.missing_markers) & set(d.retained_markers)),
            "Un marcador no puede conservarse y excluirse a la vez.",
        )
    for confirmation in plan.type_confirmations:
        decision = next((d for d in spec.decisions if key(d.variable) == key(confirmation.variable)), None)
        require(
            decision is not None and decision.statistical_type == confirmation.statistical_type,
            "Conserva el tipo cuantitativo confirmado en el plan aceptado.",
        )
    comparison = plan.comparison
    required_filters = plan_filters(plan)
    require(
        [f.model_dump() for f in spec.filters] == [f.model_dump() for f in required_filters],
        "Los filtros deben coincidir exactamente con el alcance del plan aceptado.",
    )
    if comparison:
        if any(c.method in {"paired_t", "wilcoxon"} for c in spec.components):
            require(
                comparison.effect_size.standardizer == "none" and comparison.effect_size.name == "mean_difference",
                "El efecto del plan pareado exige una variante no implementada. Solicita un plan centrado en la diferencia de medidas.",
            )
        if comparison.multiplicity != "pending":
            require(
                spec.multiplicity == comparison.multiplicity, "Conserva el ajuste de multiplicidad del plan aceptado."
            )
        require(
            (
                comparison.effect_size.name in ("cohen_d", "hedges_g")
                and comparison.effect_size.standardizer == "pooled_sd"
            )
            or (comparison.effect_size.name == "mean_difference" and comparison.effect_size.standardizer == "none"),
            "Este plan pide otro efecto o estandarizador. Solicita un plan con d/g de SD combinada o diferencia sin estandarizar.",
        )
    scope_keys = {key(f.variable) for f in required_filters} | (
        {key(comparison.strata.variable)} if comparison and comparison.strata else set()
    )
    require(
        {key(v) for s in components for v in s.variables} | scope_keys == expected,
        "Los componentes deben cubrir todas las variables declaradas por el plan.",
    )
    for component in spec.components:
        source = components[component.source_index]
        if component.method == "descriptive" and component.descriptive_intervals:
            require(
                component.design == "independent",
                "Los intervalos de media requieren independencia confirmada; desactiva los intervalos para describir únicamente los registros observados.",
            )
        from app.services.statistics.methods import named_methods

        named = named_methods(source)
        require(
            len(named) != 1 or component.method in named,
            "El método cambia el procedimiento expresamente aceptado. Solicita una propuesta revisada antes de ejecutarlo.",
        )
        if (
            comparison
            and comparison.design != "unknown"
            and component.method in INDEPENDENT_GROUPS | {"paired_t", "wilcoxon"}
        ):
            require(component.design == comparison.design, "El diseño debe coincidir con el plan aceptado.")
        require(
            source.procedure in CATALOG[component.method].families,
            "El procedimiento confirmado no corresponde a la familia del componente aceptado.",
        )
        variables = source.variables
        require(all(key(v) in expected for v in variables), "El componente contiene referencias ajenas al plan.")
        if component.method != "descriptive":
            require(
                len({(v.file_id, v.sheet) for v in variables}) == 1,
                "Este procedimiento requiere una única tabla; no se emparejan filas de archivos diferentes.",
            )
        require(
            component.posthoc == "none" or component.method in {"anova", "welch_anova"},
            "Las comparaciones Welch-Holm solo están disponibles tras un ANOVA confirmado.",
        )
        if component.method in INDEPENDENT_GROUPS:
            require(component.design == "independent", "Confirma un diseño de grupos independientes.")
            require(
                sum(v.role == "outcome" for v in variables) == 1 and sum(v.role == "group" for v in variables) == 1,
                "Selecciona un plan con una variable de resultado y una agrupación.",
            )
            if comparison:
                require(
                    component.group_values == comparison.groups, "Conserva los dos grupos y su orden del plan aceptado."
                )
            require(
                component.method not in {"student_t", "anova"} or component.equal_variances_confirmed,
                "Student y ANOVA clásico requieren confirmar la igualdad de varianzas. Considera Welch.",
            )
        if component.method in {"paired_t", "wilcoxon"}:
            require(
                component.design == "paired",
                "Confirma el diseño pareado y un identificador de par válido en tabla ancha.",
            )
            require(
                sum(v.role == "outcome" for v in variables) == 2 and sum(v.role == "pair_id" for v in variables) == 1,
                "El plan pareado requiere dos resultados y un identificador único de par explícito.",
            )
        if component.method in {"chi_square", "fisher_exact", "pearson", "spearman"}:
            require(
                component.design == "independent"
                or (component.method == "pearson" and component.design == "exploratory"),
                "Confirma que las observaciones son independientes según el diseño de recolección.",
            )
        if component.method in {"pearson", "spearman"}:
            measures = [v for v in variables if v.role not in {"group", "time", "pair_id"}]
            require(2 <= len(measures) <= 8, "La correlación requiere entre 2 y 8 variables de medida.")
            for v in measures:
                allowed = QUANTITATIVE | ({"ordinal"} if component.method == "spearman" else set())
                require(
                    decisions[key(v)].statistical_type in allowed,
                    "Pearson exige medidas cuantitativas; Spearman también permite ordinales con orden confirmado.",
                )


# Nombres que el motor revisa como posible dependencia entre filas (pistas, no diseño confirmado).
CLUSTER_TOKENS = {
    "cluster",
    "clusterid",
    "idcluster",
    "householdid",
    "familyid",
    "schoolid",
    "classroomid",
    "conglomerado",
    "idfamilia",
    "idhogar",
    "idaula",
    "pairid",
    "idpar",
    "visit",
    "visita",
    "timepoint",
}
SUBJECT_TOKENS = {"id", "subject", "participant", "patient", "sujeto", "paciente", "participante"}
SUBJECT_PATTERN = (
    r"(?:id)?(?:subject|participant|patient|person|student|sujeto|paciente|participante|persona|alumno)(?:id)?"
)


def name_token(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def subject_name(name):
    token = name_token(name)
    return token in SUBJECT_TOKENS or re.fullmatch(SUBJECT_PATTERN, token) is not None


def referenced_columns(value, file_id, found):
    """Columnas de un archivo citadas por el plan o la especificación (variables, filtros, estratos)."""
    if isinstance(value, dict):
        if value.get("file_id") == file_id and isinstance(value.get("column"), str):
            found.add(value["column"])
        for item in value.values():
            referenced_columns(item, file_id, found)
    elif isinstance(value, list):
        for item in value:
            referenced_columns(item, file_id, found)
    return found


def spaced(number):
    return f"{number:,}".replace(",", " ")


def original_table(file, path, settings, needed, emit):
    """Lee del derivado solo las columnas que la ejecución usa, con su perfil fresco.

    Se cargan las columnas del plan (incluidos filtros y estratos), las que el motor examina
    como posible dependencia por su nombre y los tres primeros identificadores para la
    evidencia de unidades. El resto de columnas conserva su entrada del perfil guardado y
    no se lee: el motor no accede a sus valores.
    """
    from app.services.columnar import connect, read_values, row_count, table_metadata
    from app.services.profiling import column_profile

    sheet = file["metadata"].get("selected_sheet")
    require(file["file_type"] != "xlsx" or sheet, "Selecciona la hoja antes de ejecutar.")
    fresh_settings = settings.model_copy(update={"missing_value_overrides": {}})
    con = connect(settings)
    try:
        meta = table_metadata(con, path)
        require(meta["sheet"] == sheet, "La hoja original no coincide con la seleccionada.")
        require(
            meta["source"] == file["file_type"],
            "El formato registrado no coincide con el nombre y contenido del original.",
        )
        require(not meta.get("exec_error"), meta.get("exec_error"))
        headers, typed, kind = meta["headers"], meta["typed"], meta["source"]
        exec_headers = meta.get("exec_headers") or headers
        rows = row_count(con, path)
        stored = {c["name"]: c for c in (file["metadata"].get("profile") or {}).get("columns", [])}
        load = {i for i, name in enumerate(headers) if name in needed or subject_name(name)}
        fresh = {}

        def profile(index):
            if index not in fresh:
                fresh[index] = column_profile(con, path, index, headers[index], rows, typed, fresh_settings, kind)[0]
            return fresh[index]

        confirmed = 0
        for index, name in enumerate(headers):
            if confirmed == 3:
                break
            entry = stored.get(name)
            if entry is not None and not (entry.get("possible_identifier") and not entry.get("possible_temporal")):
                continue
            column = profile(index)
            if column["possible_identifier"] and not column["possible_temporal"]:
                confirmed += 1
                load.add(index)
        cells = rows * max(1, len(load))
        require(
            cells <= settings.max_execution_cells,
            f"La ejecución carga como máximo {spaced(settings.max_execution_cells)} celdas por archivo "
            f"(filas × columnas usadas) y esta tabla requiere {spaced(cells)}. "
            "Reduce las variables del análisis o divide el archivo.",
        )
        for index in load:
            profile(index)
        columns = []
        for index, name in enumerate(headers):
            if index in fresh:
                columns.append(fresh[index])
            else:
                columns.append(
                    dict(stored.get(name) or {"name": name, "possible_identifier": False, "possible_temporal": False})
                )
        loaded = sorted(load)
        names = [exec_headers[i] for i in loaded]
        if loaded:
            # Igual que antes: XLSX se ejecuta con el texto de la fórmula, no con su valor guardado.
            values = read_values(con, path, meta, loaded, formulas=kind == "xlsx")
        else:
            values = ([] for _ in range(rows))
        while batch := list(itertools.islice(values, READ_BATCH)):
            emit(names, batch)
    finally:
        con.close()
    return {"row_count": rows, "column_count": len(headers), "columns": columns}


def load_original(file, settings, needed):
    """(perfil, filas, huella) leídos en un proceso lector breve: el cálculo nunca carga DuckDB."""
    from app.services.statistics.reader import read_in_child

    profile, records, source = read_in_child(file, settings, needed)
    if trace := source.pop("view", None):
        from app.services.table_views import remember_trace

        remember_trace(file, trace)
    return profile, records, source


def read_view(file, settings, emit):
    """Vista declarada en el plan: se materializa en el proceso lector, con sus columnas usadas."""
    from app.services.sheet_tables import source_sha256
    from app.services.table_views import ViewError, sheet_source, trace_of, view_table

    source = sheet_source(file)
    try:
        profile, records = view_table(file, source, settings, file["metadata"].get("view_columns") or [])
    except ViewError as exc:
        raise AnalysisError(str(exc)) from None
    size = len(source) if isinstance(source, bytes) else next(iter(source.values()))["bytes"]
    for start in range(0, len(records), READ_BATCH):
        emit(None, records[start : start + READ_BATCH])
    return profile, {"sha256": source_sha256(source), "bytes": size, "view": trace_of(file)}


def read_original(file, settings, needed, emit):
    """(perfil, huella) en el proceso lector, desde el derivado o derivando antes el original.

    Las filas se entregan por lotes con ``emit(columnas, filas)``: el lector nunca las acumula.
    """
    if file["metadata"].get("view"):
        return read_view(file, settings, emit)
    if "table" in file:
        from app.services.derived import local_table

        source = file["table"]
        sheet = file["metadata"].get("selected_sheet") if file["file_type"] == "xlsx" else "tabla"
        require(file["file_type"] != "xlsx" or sheet, "Selecciona la hoja antes de ejecutar.")
        with local_table(source, file["file_type"], sheet, settings) as path:
            profile = original_table(file, path, settings, needed, emit)
        return profile, {"sha256": source["sha256"], "bytes": source["bytes"]}
    import base64
    import hashlib

    from app.services.columnar import new_workdir, remove_tree
    from app.services.derived import derive_original
    from app.services.workbook import header_row_for

    data = base64.b64decode(file["data"], validate=True)
    sheet = file["metadata"].get("selected_sheet")
    require(file["file_type"] != "xlsx" or sheet, "Selecciona la hoja antes de ejecutar.")
    workdir = new_workdir()
    try:
        original = workdir / f"original.{file['file_type']}"
        original.write_bytes(data)
        header_row = header_row_for(file["metadata"], sheet)
        table = derive_original(file["file_type"], original, settings, workdir, sheet, header_row)
        profile = original_table(file, table["path"], settings, needed, emit)
    finally:
        remove_tree(workdir)
    return profile, {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def load_originals(job, settings):
    """Una lectura por archivo y trabajo; las columnas se deducen de plan(es) y especificación."""
    scope = {name: job.get(name) for name in ("plan", "plans", "specification")}
    return {
        file["id"]: load_original(file, settings, referenced_columns(scope, file["id"], set())) for file in job["files"]
    }


@dataclass
class Prepared:
    file_id: str
    sheet: str
    initial: int
    rows: list[dict]
    decisions: dict
    filtered_out: int


def prepare(file, spec, settings, original, *, last_use=False):
    """Valores tipados y filtrados. Con ``last_use`` transforma las filas leídas en lugar de copiarlas."""
    profile, rows = original[0], original[1]
    records = rows if last_use else [row.copy() for row in rows]
    columns = {c["name"]: c for c in profile["columns"]}
    decisions = {d.variable.column: d for d in spec.decisions if d.variable.file_id == file["id"]}
    candidate_tokens = {v.strip().casefold() for v in settings.missing_value_markers.split(",") if v.strip()}
    for name, d in decisions.items():
        require(
            d.variable.sheet == file["metadata"].get("selected_sheet") and name in columns,
            f"La hoja o columna «{name}» ya no existe en el original.",
        )
        require(
            not columns[name]["possible_identifier"] or d.statistical_type not in QUANTITATIVE,
            f"«{name}» está identificada como posible identificador; no se admite como medida sin revisar el plan.",
        )
        values = [r[name] for r in records]
        candidates = {v.strip() for v in values if isinstance(v, str) and v.strip().casefold() in candidate_tokens}
        require(
            candidates <= set(d.missing_markers) | set(d.retained_markers),
            f"Confirma si cada marcador de «{name}» significa ausencia o un valor legítimo: {', '.join(sorted(candidates))}.",
        )
        numeric_markers = {numeric(m) for m in d.missing_markers if numeric(m) is not None}
        for row in records:
            value = row[name]
            marker = str(value).strip() if value is not None else ""
            declared_missing = marker in d.missing_markers or (
                d.statistical_type in QUANTITATIVE and numeric(value) is not None and numeric(value) in numeric_markers
            )
            if value is None or (isinstance(value, str) and not value.strip()) or declared_missing:
                row[name] = None
                continue
            if d.statistical_type in QUANTITATIVE:
                converted = numeric(value)
                require(
                    converted is not None,
                    f"«{name}» contiene valores no numéricos o fórmulas. Resuelve su significado; no se descartan silenciosamente.",
                )
                require(
                    d.statistical_type != "discrete" or converted.is_integer(),
                    f"«{name}» contiene decimales y fue declarada discreta.",
                )
                row[name] = converted
            else:
                row[name] = str(value)
        present = {row[name] for row in records if row[name] is not None}
        require(d.statistical_type != "binary" or len(present) <= 2, f"«{name}» tiene más de dos categorías.")
        if d.statistical_type == "ordinal":
            require(
                len(d.ordinal_order) == len(set(d.ordinal_order)) and present <= set(d.ordinal_order),
                f"Confirma el orden completo y sin duplicados de las categorías de «{name}».",
            )
    initial = len(records)
    for selection in spec.filters:
        if selection.variable.file_id != file["id"]:
            continue
        require(selection.variable.column in decisions, "El filtro no tiene una decisión de tipo declarada.")
        name = selection.variable.column
        present = {str(row[name]) for row in records if row[name] is not None}
        # Numeric confirmed columns use their numeric canonical representation for filters.
        chosen = (
            {str(float(v)) for v in selection.values}
            if decisions[name].statistical_type in QUANTITATIVE
            else set(selection.values)
        )
        require(
            chosen <= present, f"El filtro de «{name}» contiene valores inexistentes después de preparar los datos."
        )
        records = [row for row in records if row[name] is not None and str(row[name]) in chosen]
    require(bool(records), "Los filtros dejan la tabla sin observaciones.")
    return Prepared(file["id"], file["metadata"]["selected_sheet"], initial, records, decisions, initial - len(records))
