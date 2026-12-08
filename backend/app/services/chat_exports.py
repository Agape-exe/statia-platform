"""ZIP de un análisis del chat: tablas en CSV, gráficos en PNG y resumen en Markdown."""

import csv
import io
import re
import zipfile

from app.services.analysis_exports import csv_value

NAMES = {
    "exploracion": "Exploración",
    "descriptivo": "Descriptivos",
    "comparacion_grupos": "Comparación de grupos",
    "comparacion_pareada": "Antes y después",
    "fiabilidad": "Fiabilidad",
    "correlacion": "Correlación",
    "asociacion": "Asociación",
    "regresion": "Regresión",
    "factorial": "Análisis factorial",
    "otro": "Otros análisis",
}


def file_name(number, title, extension):
    return f"{number:02d}_{re.sub(r'[^\w]+', '_', title).strip('_')[:60] or 'resultado'}.{extension}"


def table_csv(table):
    stream = io.StringIO(newline="")
    rows = [table["columnas"], *table["filas"]]
    csv.writer(stream, lineterminator="\r\n").writerows([csv_value(value) for value in row] for row in rows)
    return stream.getvalue().encode("utf-8-sig")


def line(value):
    """Texto de una línea que no altera el Markdown."""
    return re.sub(r"([\\`*_\[\]<>|#])", r"\\\1", " ".join(str(value).split()))


def cell(value, column):
    """Mismo redondeo que la pantalla; el CSV conserva todos los decimales."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, (int, float)) and re.match(r"p($|\s)", column, re.I):
        return "< 0.001" if value < 0.001 else f"{value:.4f}"
    if isinstance(value, float) and value.is_integer():
        return f"{value:.0f}"
    if isinstance(value, float):
        size = abs(value)
        return f"{value:.3e}" if size < 0.0001 else f"{value:.{4 if size < 1 else 2}f}".rstrip("0").rstrip(".")
    return line(value)


def bullets(title, values):
    return [f"## {title}", "", *[f"- {line(value)}" for value in values], ""] if values else []


def markdown(analysis, conversation, charts):
    manifest = analysis["manifest"]
    sources = [s["archivo"] + (f" / {s['hoja']}" if s["hoja"] else "") for s in manifest["datos"]]
    facts = {
        "Tipo": NAMES.get(analysis["analysis_type"], NAMES["otro"]),
        "Fecha (UTC)": str(analysis["created_at"])[:16].replace("T", " "),
        "Conversación": conversation,
        "Datos": "; ".join(dict.fromkeys(sources)),
        "Variables": ", ".join(manifest["variables"]),
        "Filtros": "; ".join(manifest["filtros"]) or "Ninguno",
        "Método": manifest["metodo"],
        "Casos": f"{manifest['n_usado']} usados y {manifest['n_excluido']} excluidos",
    }
    lines = [f"# {line(analysis['title'])}", "", *[f"- **{name}:** {line(value)}" for name, value in facts.items()], ""]
    lines += bullets("Casos excluidos", manifest["exclusiones"])
    for table in manifest["tablas"]:
        lines += [f"## {line(table['titulo'])}", ""]
        lines += ["| " + " | ".join(map(line, table["columnas"])) + " |", "|" + " --- |" * len(table["columnas"])]
        for row in table["filas"]:
            names = ["p"] * len(row) if row[0] == "p" else table["columnas"]
            lines.append("| " + " | ".join(map(cell, row, names)) + " |")
        lines.append("")
    for chart, name in zip(manifest["graficos"], charts):
        lines += [f"## {line(chart['titulo'])}", "", f"![{line(chart['titulo'])}](graficos/{name})", ""]
    lines += bullets("Limitaciones", manifest["limitaciones"])
    return "\n".join(lines)


def build_zip(analysis, conversation, charts):
    manifest = analysis["manifest"]
    names = [file_name(i, chart["titulo"], "png") for i, chart in enumerate(manifest["graficos"], 1)]
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as output:
        output.writestr("resumen.md", markdown(analysis, conversation, names))
        for i, table in enumerate(manifest["tablas"], 1):
            output.writestr("tablas/" + file_name(i, table["titulo"], "csv"), table_csv(table))
        for name, data in zip(names, charts):
            output.writestr("graficos/" + name, data)
    return archive.getvalue()
