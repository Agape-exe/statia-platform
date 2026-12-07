"""Alternativas exploratorias por tabla. Cada tarjeta pasa por los validadores del chat."""

import json
import re
from itertools import chain, combinations, product, zip_longest

from app.models.chat import AssistantReply, Comparison, DataSource, Plan, Variable
from app.services.conversation_text import more_options, normalize, option_count
from app.services.methodology import levels
from app.services.plan_capabilities import LABELS, key
from app.services.recommendations import candidates_for
from app.services.statistics.catalog import CATALOG
from app.services.statistics.methods import named_methods
from app.services.variable_types import bind_confirmations


def global_request(text):
    return bool(
        re.fullmatch(
            r"(?:hagamos |quiero |realiza |prepara |haz |dame )?(?:un |el )?(?:analisis )?descriptivo global(?:,? por favor)?",
            normalize(text),
        )
    )


def open_request(text, context):
    if context.get("integral_requested") or context.get("comparison_scope"):
        return False
    literal = normalize(text)
    return bool(
        context.get("recommendations_requested")
        and (
            more_options(text)
            or re.search(r"\b(?:algunos|varias|opciones|alternativas|recomiendame|sugiereme)\b", literal)
        )
    )


def signature(plan):
    methods = named_methods(plan)
    family = "association" if methods & {"chi_square", "fisher_exact"} else plan.procedure
    if plan.procedure == "group_comparison" and methods & {"anova", "welch_anova", "kruskal"}:
        family = "multiple_groups"
    if family == "exploratory":
        family = "descriptive"
    columns = tuple(sorted((key(v), v.role == "group") for v in plan.variables))
    return family, columns


def comparison(column):
    return Comparison(
        design="independent",
        groups=sorted(levels(column)),
        independence="Independencia pendiente de verificar con el diseño.",
        valid_observations="Una medida válida y un grupo conocido por observación.",
        missing_data="Se excluyen únicamente los casos incompletos del contraste.",
        outliers="Revisar valores extremos sin eliminarlos automáticamente.",
        normality="Revisar distribución y tamaño de cada grupo.",
        variance_assumption="unequal_allowed",
        purpose="exploratory",
        multiplicity="none",
        multiplicity_reason="Se plantea un único contraste exploratorio.",
        effect_size=dict(
            name="mean_difference",
            standardizer="none",
            definition="Media del primer grupo menos la media del segundo.",
            correction="Sin estandarización.",
            confidence_interval="Intervalo de Welch para la diferencia.",
        ),
    )


CHANGE = re.compile(r"ganancia|cambio|diferencia|mejora|gain|delta|incremento")


def options(file, context, source=None, label=None):
    """Candidatas sobre una tabla: la hoja de `selected_sheet` del archivo recibido o una vista.

    `label` nombra la hoja o vista en títulos y objetivos («en «2°A Pretest»») cuando el libro tiene
    varias tablas; `source` declara la vista en el plan (la fuente la fija el servidor).
    """
    meta = file["metadata"]
    profile = meta.get("profile")
    if not profile or not meta.get("selected_sheet"):
        return
    confirmed = {
        (d["variable"]["file_id"], d["variable"]["sheet"], d["variable"]["column"])
        for d in context.get("confirmed_variable_types", [])
    }
    columns = {
        c["name"]: {**c, "statistical_type": "quantitative"}
        if (file["id"], meta["selected_sheet"], c["name"]) in confirmed
        else c
        for c in profile["columns"]
        if not c["possible_identifier"]
        and not c["possible_temporal"]
        and not c.get("ambiguous_missing")
        and c.get("inferred_type") != "mixed"
        and c["unique"]
    }
    candidates = candidates_for({**profile, "columns": list(columns.values())})
    goal = normalize(
        json.dumps(
            [context.get("primary_goal"), context.get("research_context"), context.get("goal_evidence")],
            ensure_ascii=False,
        )
    )

    def rank(name):
        column = columns[name]
        # En una vista apilada, una ganancia o cambio es la medida natural para comparar secciones.
        change = bool(source and source.get("kind") == "stacked" and CHANGE.search(normalize(name)))
        return (not change, normalize(name) not in goal, column["missing"], -column["unique"])

    where = f" en «{label}»" if label else ""

    def variable(name, role="description"):
        return Variable(file_id=file["id"], sheet=meta["selected_sheet"], column=name, role=role)

    def plan(code, title, question, variables, products, reason, limits, **extra):
        entry = CATALOG[code]
        return Plan(
            title=title[:160],
            objective=question,
            variables=variables,
            procedure=entry.families[0],
            method=entry.name,
            justification=reason,
            requirements=entry.assumptions
            if code != "descriptive"
            else ["Revisar la codificación y los valores ausentes de cada columna."],
            limitations=limits,
            expected_outputs=[LABELS[p] for p in products],
            catalog_exploration=True,
            **({"data_source": DataSource.model_validate(source)} if source else {}),
            **extra,
        )

    names = [n for n, c in columns.items() if c["statistical_type"] == "quantitative" or c["unique"] <= 100][:40]
    if names:
        limits = [
            "Describe la muestra. Las medias y la dispersión numérica se reservan para las medidas cuantitativas."
        ]
        codes = [
            n
            for n in names
            if columns[n]["physical_type"] == "numeric" and columns[n]["statistical_type"] != "quantitative"
        ]
        if codes:
            limits.append("Se cuentan como categorías hasta conocer su escala: " + ", ".join(codes) + ".")
        omitted = [c["name"] for c in profile["columns"] if c["name"] not in names]
        if omitted:
            limits.append(
                "Quedan fuera por tipo, marcadores pendientes, cardinalidad o límite de 40 columnas: "
                + ", ".join(omitted)
                + "."
            )
        products = ["global", "valid_n", "missing_n"]
        if any(columns[n]["statistical_type"] in {"categorical", "categorical_or_ordinal"} for n in names):
            products.append("frequencies")
        yield plan(
            "descriptive",
            f"Descripción de la hoja «{label}»" if label else "Descripción global de la muestra",
            f"¿Cómo se distribuyen las variables{where} y cuánta información falta en cada una?"
            if label
            else "¿Cómo se distribuyen las variables de la muestra y cuánta información falta en cada una?",
            [variable(n) for n in names],
            products,
            "Resume cada columna de la hoja por separado y conserva las categorías observadas.",
            limits,
        )

    measures = sorted(candidates["descriptive"]["measures"], key=rank)
    caution = ["La inferencia depende de la independencia entre observaciones. Una asociación no establece causalidad."]
    if "pearson" in candidates:
        for a, b in combinations(measures, 2):
            yield plan(
                "pearson",
                f"Relación lineal entre {a} y {b}{where}",
                f"¿Qué dirección e intensidad tiene la relación lineal entre `{a}` y `{b}`{where}?",
                [variable(a, "outcome"), variable(b, "predictor")],
                ["correlation_coefficient"],
                "Pearson resume la relación lineal en pares completos.",
                caution + ["Revisar valores extremos."],
            )

    for code in ("welch_t", "welch_anova"):
        groups = candidates.get(code, {}).get("group", [])
        for a, b in product(measures, sorted(groups, key=rank)):
            binary = code == "welch_t"
            if binary and len(levels(columns[b])) != 2:
                continue
            products = ["group_means", "p_value"] + (
                ["mean_difference", "difference_interval"] if binary else ["global_test"]
            )
            yield plan(
                code,
                f"Comparar {a} entre {' y '.join(f'«{s}»' for s in source['sheets'])}"
                if source and source.get("kind") == "stacked" and b == source.get("origin_column")
                else f"Comparar {a} según {b}{where}",
                f"¿Difiere la media de `{a}` entre las categorías de `{b}`{where}?",
                [variable(a, "outcome"), variable(b, "group")],
                products,
                "Welch permite comparar medias con varianzas distintas. Cada grupo necesita variación y casos completos.",
                caution,
                comparison=comparison(columns[b]) if binary else None,
            )

    groups = sorted(
        candidates["descriptive"]["categories"], key=lambda n: (normalize(n) not in goal, columns[n]["unique"])
    )
    for a, b in combinations(groups, 2):
        pair = [columns[a], columns[b]]
        binary = all(c["unique"] == 2 for c in pair)
        if not binary and "chi_square" not in candidates:
            continue
        # Solo se puede acreditar el mínimo esperado por los márgenes completos.
        margins = [c.get("levels") or c.get("distribution", []) for c in pair]
        complete = all(
            not c["missing"] and len(m) == c["unique"] and all("count" in x for x in m) for c, m in zip(pair, margins)
        )
        enough = (
            complete
            and min(x["count"] for x in margins[0]) * min(x["count"] for x in margins[1]) >= 5 * profile["row_count"]
        )
        if not enough and not binary:
            continue
        code = "chi_square" if enough else "fisher_exact"
        yield plan(
            code,
            f"Asociación entre {a} y {b}{where}",
            f"¿Varía la distribución de `{a}` según la categoría de `{b}`{where}?",
            [variable(a), variable(b)],
            ["chi2_statistic", "cramers_v", "p_value"] if enough else ["p_value"],
            "La tabla de contingencia compara categorías sin imponer un orden.",
            caution,
        )


def paired_options(file, source, profile):
    """t pareada por cada medida presente en las dos hojas de una vista pareada (antes/después)."""
    left, right = source["sheets"]
    names = {c["name"]: c for c in profile["columns"]}
    key = source["keys"][0]["left"]
    if key not in names:
        return
    entry = CATALOG["paired_t"]
    for name, column in names.items():
        if not name.endswith(f" ({left})"):
            continue
        base = name[: -len(f" ({left})")]
        other = names.get(f"{base} ({right})")
        if not other or column["physical_type"] != "numeric" or other["physical_type"] != "numeric":
            continue
        if column["statistical_type"] != "quantitative" or other["statistical_type"] != "quantitative":
            continue
        yield Plan(
            title=f"Antes y después de {base}: «{left}» frente a «{right}»"[:160],
            objective=(
                f"¿Cambia `{base}` entre «{left}» y «{right}» en las mismas personas, emparejadas por `{key}`? "
                f"Se comparan `{name}` y `{base} ({right})`."
            ),
            variables=[
                Variable(file_id=file["id"], sheet=source["view"], column=name, role="outcome"),
                Variable(file_id=file["id"], sheet=source["view"], column=f"{base} ({right})", role="outcome"),
                Variable(file_id=file["id"], sheet=source["view"], column=key, role="pair_id"),
            ],
            procedure="paired_comparison",
            method=entry.name,
            justification="Cada fila de la vista es un par antes/después de la misma unidad; la t pareada resume el cambio medio.",
            requirements=entry.assumptions,
            limitations=[
                "Solo entran los pares presentes en ambas hojas.",
                "Un cambio medio no establece por sí solo su causa.",
            ],
            expected_outputs=[
                LABELS[p] for p in ("mean_difference", "paired_change_interval", "t_statistic", "p_value")
            ],
            catalog_exploration=True,
            data_source=DataSource.model_validate(source),
        )


def tables(file, context):
    """Tablas del archivo para el catálogo, sin hoja «principal».

    Un archivo de una tabla (CSV, JSON o libro con una hoja de datos) se recorre como siempre. En un
    libro con varias hojas de datos se recorren todas las hojas y las vistas vigentes; las candidatas
    se ordenan para que las primeras de cada familia sean las más informativas: descriptivos por hoja
    (las hojas enfocadas primero), pares antes/después, comparación entre hojas apiladas y el resto.
    """
    from app.services.sheet_roles import roles_for
    from app.services.table_views import view_profile
    from app.services.workbook_context import candidate_views, multi_sheet

    if not multi_sheet(file):
        yield from ((0, plan) for plan in options(file, context))
        return
    meta = file["metadata"]
    focus = [f["sheet"] for f in context.get("focus_sheets", []) if f["file_id"] == file["id"]]
    entries = [e for e in roles_for(meta) if e.get("role") == "datos" and e.get("status") == "available"]
    entries.sort(key=lambda e: e["sheet"] not in focus)
    profiles = {e["sheet"]: e["profile"] for e in entries}

    def table(sheet, profile):
        return {**file, "metadata": {**meta, "selected_sheet": sheet, "profile": profile}}

    for entry in entries:
        for plan in options(table(entry["sheet"], entry["profile"]), context, label=entry["sheet"]):
            yield (0 if plan.procedure == "descriptive" else 4), plan
    pairs = []
    for source in candidate_views(file):
        if any(s not in profiles for s in source["sheets"]):
            continue
        if focus and not set(focus) & set(source["sheets"]):
            continue
        profile = view_profile(source, {s: profiles[s] for s in source["sheets"]}, source["evidence"])
        if source["kind"] == "paired":
            pairs.append(list(paired_options(file, source, profile)))
        elif source["kind"] == "stacked":
            origin = source.get("origin_column") or "hoja_origen"
            for plan in options(
                table(source["view"], profile), context, source=source, label=" y ".join(source["sheets"])
            ):
                if any(v.role == "group" and v.column == origin for v in plan.variables):
                    yield 2, plan
        else:
            for plan in options(
                table(source["view"], profile), context, source=source, label=" y ".join(source["sheets"])
            ):
                if plan.procedure != "descriptive":
                    yield 3, plan
    # Pares antes/después alternando secciones: la segunda opción de la familia es otra sección.
    for row in zip_longest(*pairs):
        yield from ((1, plan) for plan in row if plan is not None)


def shortlist(file, context, previous, valid, global_only):
    from app.services.gemini import validate_plan
    from app.services.requested_scope import validate_plan_scope

    selected = []
    seen = set(previous)
    counts = {}
    # Orden estable por prioridad: la primera candidata es siempre un descriptivo de una hoja.
    ordered = [plan for _, plan in sorted(tables(file, context), key=lambda item: item[0])]
    if not ordered:
        return []
    first, generated = ordered[0], ordered[1:]
    candidates = [first] if global_only else chain([first], valid, generated)
    for candidate in candidates:
        if {v.file_id for v in candidate.variables} != {file["id"]}:
            continue
        identity = signature(candidate)
        family = identity[0]
        if identity in seen or counts.get(family, 0) >= 4:
            continue
        try:
            bound = bind_confirmations(
                AssistantReply(response="Revisión", suggested_stage="proposal", proposals=[candidate]),
                context.get("confirmed_variable_types", []),
                [file],
            ).proposals[0]
            validate_plan(bound, [file], {"project_type": context["project_mode"]}, context)
            validate_plan_scope(bound, context.get("requested_scope"), [file])
        except ValueError:
            continue
        selected.append(bound)
        seen.add(identity)
        counts[family] = counts.get(family, 0) + 1
    return selected


async def recover_options(text, files, project, context, previous, valid, store, conversation, settings, lock):
    from app.services.analysis_worker import run_calculation
    from app.services.execution_preparation import (
        LIMIT_NAMES,
        originals_for,
        preparation_context,
    )
    from app.services.gemini import validate_reply
    from app.services.requested_scope import validate_scope_reply

    global_only = global_request(text)
    requested = option_count(text) or context.get("proposal_limit")
    limit = 1 if global_only else min(requested or 3, 4)
    scope = context.get("requested_scope")
    seen = {signature(p) for p in previous}
    previous_families = {family for family, _ in seen}
    choices = {}
    design = await preparation_context(store, project, conversation, {})
    for file in files:
        if file["file_role"] != "dataset":
            continue
        candidates = shortlist(file, context, seen, valid, global_only)
        if not candidates:
            continue
        reading = originals_for(store, project, conversation, candidates[0], settings, candidates=candidates)
        async with lock, reading as originals:
            result = await run_calculation(
                {
                    **design,
                    "operation": "review_candidates",
                    "files": originals,
                    "limits": {name: getattr(settings, name) for name in LIMIT_NAMES},
                    "plans": [p.model_dump(mode="json") for p in candidates],
                }
            )
        for index in result["ready"]:
            plan = candidates[index]
            family, _ = signature(plan)
            choices.setdefault(family, []).append(plan)
    # Una asociación y un contraste responden a preguntas más distintas que dos
    # comparaciones de medias. Al continuar, priorizar también el contraste ómnibus.
    ranked = sorted(
        choices,
        key=lambda family: (family in previous_families, family == "multiple_groups" and "group_comparison" in choices),
    )
    plans = [choices[family][0] for family in ranked[:limit]]
    if requested and not global_only and len(plans) < limit:
        for family in ranked:
            if family != "descriptive":
                plans.extend(choices[family][1 : 1 + limit - len(plans)])
    if not plans and (global_only or scope and not previous):
        return None
    limitation = (
        "La selección depende de las hojas revisadas, la escala, la variación y los grupos disponibles. "
        "Se omiten preguntas repetidas y métodos incompatibles con el alcance."
    )
    if len(context.get("available_analyses", [])) == 1 and "association" not in choices:
        limitation = (
            "Para comparar o relacionar variables hacen falta medidas con variación y grupos con casos "
            "suficientes, dos medidas compatibles o dos categorías cruzables."
        )
    response = (
        "Estas propuestas exploratorias pasaron la revisión de datos y métodos de Statia. Revisa los supuestos antes de aceptar."
        if plans
        else "Se agotaron las alternativas distintas que pude validar. " + limitation
    )
    if plans and not global_only and len(plans) < (requested or limit):
        # Por qué hay menos opciones: cambia la interpretación, así que va en la prosa y no como aviso.
        response += " Hay menos opciones de las pedidas. " + limitation
    # Solo queda como aviso lo que es un límite del sistema.
    warnings = []
    if requested and requested > 4:
        warnings.append("Se pueden revisar hasta cuatro propuestas por turno. Puedes pedir más opciones después.")
    pending = bool(scope and not plans)
    reply = AssistantReply(
        response=response,
        suggested_stage="proposal" if plans else "clarification" if pending else "goal",
        proposals=plans,
        confirmation_required=bool(plans),
        warnings=warnings,
        clarification_required=pending,
        questions=["¿Quieres ampliar el alcance actual?"] if pending else [],
        involved_file_ids=sorted({v.file_id for p in plans for v in p.variables}),
    )
    validate_reply(reply, files, project, context, check_recommendations=False)
    validate_scope_reply(reply, scope, files)
    return reply
