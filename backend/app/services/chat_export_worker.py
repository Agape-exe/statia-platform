"""Proceso hijo del chat: exporta cada tabla derivada a CSV comprimido para el contenedor.

Parte del mismo Parquet que la vista Datos, así que los nombres y los encabezados coinciden. Los marcadores
que el perfil ya interpreta como ausencia salen vacíos; nada más se transforma y el original no se toca.
"""

import json
import sys

from fastapi import HTTPException

PROFILE_KEYS = (
    "name",
    "physical_type",
    "possible_identifier",
    "possible_temporal",
    "missing_markers",
    "ambiguous_missing",
)
MESSAGES = {
    "memory": "Los datos superan la memoria disponible para prepararlos. Reduce filas o columnas.",
    "timeout": "La preparación de los datos superó el tiempo disponible. Inténtalo de nuevo.",
    "failed": "No se pudieron preparar los datos para el análisis.",
}


def column_kind(profile):
    """Los identificadores quedan como texto para conservar ceros a la izquierda."""
    if profile.get("possible_identifier"):
        return "texto"
    if profile["physical_type"] == "numeric":
        return "numero"
    return "fecha" if profile.get("possible_temporal") else "texto"


def missing_tokens(profile):
    return sorted(set(profile.get("missing_markers") or {}) - set(profile.get("ambiguous_missing") or {}))


def value_sql(index, typed, tokens):
    from app.services.columnar import clean_sql

    value = clean_sql(index, typed)
    if typed:
        value = f"CASE WHEN t{index} = 'b' THEN lower(c{index}) ELSE ({value}) END"
    if tokens:
        listed = ", ".join("'" + t.replace("'", "''") + "'" for t in tokens)
        value = f"CASE WHEN ({value}) IN ({listed}) THEN NULL ELSE ({value}) END"
    return f"{value} AS c{index}"


def export(path, item, settings, workdir):
    """CSV por lotes de columnas: una tabla muy ancha no agota la memoria de DuckDB."""
    from app.services.columnar import (
        COLUMN_BATCH,
        connect,
        row_count,
        sql_path,
        table_metadata,
    )
    from app.services.data_preview import visible_columns

    con = connect(settings, workdir)
    try:
        meta = table_metadata(con, path)
        profiles = {c["name"]: c for c in item["columns"]}
        omit = item["table"].get("empty_unnamed_columns", item["omit"])
        visible = [i for i in visible_columns(meta, omit) if meta["headers"][i] in profiles]
        columns, parts = [], []
        for start in range(0, len(visible), COLUMN_BATCH):
            batch = visible[start : start + COLUMN_BATCH]
            select = [value_sql(i, meta["typed"], missing_tokens(profiles[meta["headers"][i]])) for i in batch]
            target = f"{item['output']}-{len(parts)}.csv.gz"
            con.execute(
                f"COPY (SELECT {', '.join(select)} FROM read_parquet('{sql_path(path)}')) "
                f"TO '{sql_path(target)}' (FORMAT csv, HEADER, COMPRESSION gzip)"
            )
            for i in batch:
                name = meta["headers"][i]
                kind = column_kind(profiles[name])
                columns.append({"nombre": name, "tipo": kind, "parte": len(parts), "clave": f"c{i}"})
            parts.append(target)
        return {"columns": columns, "parts": parts, "rows": row_count(con, path)}
    finally:
        con.close()


def main():
    from app.core.config import Settings
    from app.services.derived import local_table

    try:
        job = json.loads(sys.stdin.buffer.read())
        settings = Settings(_env_file=None, **job["limits"])
        output = []
        for item in job["tables"]:
            with local_table(item["table"], item["file_type"], item["sheet"], settings) as path:
                output.append(export(path, item, settings, job["workdir"]))
        response = {"tables": output}
    except HTTPException as exc:
        response = {"error": str(exc.detail), "status": exc.status_code}
    except Exception:
        response = {"error": MESSAGES["failed"], "status": 422}
    sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()
