"""Confirmaciones por referencia exacta; nunca convertir códigos automáticamente."""

import copy
import re

from app.services.planning_errors import PlanningError


def confirmed_files(plan, files):
    if not plan.type_confirmations:
        return files
    result = copy.deepcopy(files)
    seen = set()
    for decision in plan.type_confirmations:
        v = decision.variable
        key = v.file_id, v.sheet, v.column
        if key in seen or key not in {(x.file_id, x.sheet, x.column) for x in plan.variables}:
            raise PlanningError("variable_type", "La confirmación debe referirse a una variable única del plan.")
        seen.add(key)
        file = next(
            (f for f in result if f["id"] == v.file_id and f["metadata"].get("selected_sheet") == v.sheet), None
        )
        column = next(
            (
                c
                for c in (file or {}).get("metadata", {}).get("profile", {}).get("columns", [])
                if c["name"] == v.column
            ),
            None,
        )
        if (
            not column
            or column["physical_type"] != "numeric"
            or column.get("possible_identifier")
            or column.get("possible_temporal")
        ):
            raise PlanningError(
                "variable_type", "Solo pueden confirmarse medidas numéricas; no identificadores ni fechas."
            )
        column["statistical_type"] = "quantitative"
    return result


def capture_confirmations(content, files, previous):
    decisions = {(d["variable"]["file_id"], d["variable"]["sheet"], d["variable"]["column"]): d for d in previous}
    declaration = (
        r"(?:^|[.;\n]\s*)(?:confirmo que |la variable )?`?([^`\n:;?]+?)`?"
        r"(?: es |:\s*)(?:(?:una )?(?:variable |cantidad )?)?(?:cuantitativa )?(discreta|continua)"
        r"(?=\s*(?:[.;\n]|$))"
    )
    for match in re.finditer(declaration, content.strip(), re.IGNORECASE):
        name, kind = match.groups()
        candidates = [
            (f, c)
            for f in files
            if f["file_role"] == "dataset"
            for c in f["metadata"].get("profile", {}).get("columns", [])
            if c["name"].casefold() == name.strip().casefold()
        ]
        if not candidates and not match[0].strip().casefold().startswith("confirmo que"):
            continue
        if len(candidates) != 1:
            raise PlanningError(
                "variable_type",
                "La columna debe existir en un único archivo asociado para confirmar su tipo desde el chat.",
            )
        file, column = candidates[0]
        if column["physical_type"] != "numeric" or column.get("possible_identifier") or column.get("possible_temporal"):
            raise PlanningError(
                "variable_type",
                "La columna debe contener valores numéricos y no representar identificadores ni fechas.",
            )
        variable = {
            "file_id": file["id"],
            "sheet": file["metadata"]["selected_sheet"],
            "column": column["name"],
            "role": "description",
        }
        decisions[(file["id"], variable["sheet"], column["name"])] = {
            "variable": variable,
            "statistical_type": "discrete" if kind.lower() == "discreta" else "continuous",
        }
    return list(decisions.values())


def study_confirmations(research, files, previous):
    if not research:
        return previous
    documented = {}
    for item in research["document"].get("variables", []):
        try:
            declarations = capture_confirmations(item, files, [])
        except PlanningError:
            continue
        for decision in declarations:
            v = decision["variable"]
            ref = v["file_id"], v["sheet"], v["column"]
            documented.setdefault(ref, {})[decision["statistical_type"]] = decision
    explicit = {(d["variable"]["file_id"], d["variable"]["sheet"], d["variable"]["column"]) for d in previous}
    return previous + [
        {**next(iter(values.values())), "research_revision": research["revision"]}
        for ref, values in documented.items()
        if len(values) == 1 and ref not in explicit
    ]


async def check_study_revision(plan, store, project):
    from fastapi import HTTPException

    from app.services.research_context import current_context

    revisions = {d.research_revision for d in plan.type_confirmations if d.research_revision is not None}
    if revisions:
        research = await current_context(store, project)
        if not research or revisions != {research["revision"]}:
            raise HTTPException(409, "Cambió la documentación de las escalas. Solicita una propuesta actualizada.")


def bind_confirmations(reply, decisions, files):
    from app.models.chat import TypeConfirmation

    for plan in reply.proposals:
        selected = {(v.file_id, v.sheet, v.column): v for v in plan.variables}
        plan.type_confirmations = [
            TypeConfirmation(
                variable=selected[key],
                statistical_type=d["statistical_type"],
                research_revision=d.get("research_revision"),
            )
            for d in decisions
            if (key := (d["variable"]["file_id"], d["variable"]["sheet"], d["variable"]["column"])) in selected
        ]
        confirmed_files(plan, files)
    return type(reply).model_validate(reply.model_dump())
