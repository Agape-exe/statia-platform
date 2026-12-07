"""Capa columnar derivada: Parquet privado por tabla u hoja, leído con DuckDB acotado.

El derivado conserva cada celda como texto sin pérdida y, en JSON/XLSX, el tipo nativo:
- ``c{i}``: texto canónico del valor (``str`` del valor Python; cadenas sin recortar).
- ``t{i}``: etiqueta del tipo nativo (solo JSON/XLSX): s texto, i entero, f real,
  b booleano, d fecha/hora (texto ISO).
- ``o{i}``: representación original alternativa, solo si alguna celda difiere: fórmula
  XLSX (``s``/``x`` + texto) o literal numérico JSON (``n`` + literal).
Nunca se convierten ni limpian valores al derivar: la tipificación sigue siendo la del
perfilador y las decisiones del usuario. Las columnas se nombran por posición para no
depender de los encabezados del usuario dentro de SQL.

DuckDB se importa solo dentro de las funciones que lo usan: en Linux su biblioteca y su
asignador retienen ~40-60 MiB por proceso, así que el proceso de la API nunca lo carga y
todo el trabajo columnar ocurre en procesos hijos acotados.
"""

import hashlib
import json
import tempfile
from pathlib import Path

# 2: hojas XLSX con lectura tolerante de encabezados (la 1 solo admitía la fila 1).
SCHEMA_VERSION = 2
MIME = "application/vnd.apache.parquet"
# Caracteres que str.strip() elimina; trim() de DuckDB recibe exactamente el mismo conjunto.
PY_WHITESPACE = "".join(chr(c) for c in range(0x110000) if chr(c).isspace())
TYPE_NAMES = {"s": "str", "d": "str", "i": "int", "f": "float", "b": "bool"}
NON_FINITE = ("inf", "-inf", "nan")


def connect(settings, workdir=None, *, memory_mb=None):
    """Una conexión acotada: memoria, un hilo, derrame a un directorio temporal propio."""
    import duckdb

    con = duckdb.connect(config={"autoinstall_known_extensions": False, "autoload_known_extensions": False})
    temp = Path(workdir or tempfile.gettempdir()) / "duckdb-spill"
    con.execute(f"SET memory_limit='{int(memory_mb or settings.duckdb_memory_mb)}MB'")
    con.execute("SET threads=1")
    con.execute("SET preserve_insertion_order=true")
    con.execute("SET enable_progress_bar=false")
    con.execute(f"SET temp_directory='{sql_path(temp)}'")
    con.execute(f"SET max_temp_directory_size='{int(settings.duckdb_temp_mb)}MB'")
    # Tablas anchas: sin caché, cada consulta vuelve a leer el esquema del Parquet.
    con.execute("SET parquet_metadata_cache=true")
    # Literal (no concatenación de chr()): expresiones pequeñas aunque haya miles de columnas.
    con.execute(f"CREATE TEMP MACRO py_ws() AS '{PY_WHITESPACE}'")
    # clean() del perfil: recorta como str.strip() y convierte la cadena vacía en ausencia.
    con.execute("CREATE TEMP MACRO py_clean(v) AS nullif(trim(v, py_ws()), '')")
    return con


def sql_path(path):
    return str(path).replace("\\", "/").replace("'", "''")


def encode(value):
    """(texto, etiqueta) sin pérdida para valores ya validados por clean()."""
    from datetime import date, datetime

    if value is None:
        return None, None
    if isinstance(value, str):
        return value, "s"
    if isinstance(value, bool):
        return ("True" if value else "False"), "b"
    if isinstance(value, int):
        return str(value), "i"
    if isinstance(value, float):
        return repr(value), "f"
    if isinstance(value, (datetime, date)):
        return value.isoformat(), "d"
    raise TypeError("Valor no admitido en el derivado.")


def decode(text, tag):
    """Valor Python de la ruta de ejecución (fechas como texto ISO, igual que antes)."""
    if text is None:
        return None
    if tag in (None, "s", "d"):
        return text
    if tag == "i":
        return int(text)
    if tag == "f":
        return float(text)
    return text == "True"


class FormulaValue:
    """Fórmula XLSX no textual (p. ej. matricial): ni número ni texto del original."""

    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text

    def __str__(self):
        return self.text


def read_values(con, path, meta, indices, *, formulas):
    """Filas (listas de valores Python) de las columnas pedidas, en el orden del archivo.

    Con ``formulas`` una celda XLSX con fórmula devuelve su texto, no el valor calculado.
    """
    typed = meta["typed"]
    overlay = set(meta.get("overlay", [])) if formulas else set()
    select = []
    for index in indices:
        select.append(f"c{index}")
        if typed:
            select.append(f"t{index}")
        if index in overlay:
            select.append(f"o{index}")
    cursor = con.execute(f"SELECT {', '.join(select)} FROM read_parquet(?)", [str(path)])
    while batch := cursor.fetchmany(20000):
        for raw in batch:
            if not typed:
                yield list(raw)
                continue
            row, position = [], 0
            for index in indices:
                value = decode(raw[position], raw[position + 1])
                position += 2
                if index in overlay:
                    if (formula := raw[position]) is not None:
                        value = formula[1:] if formula[0] == "s" else FormulaValue(formula[1:])
                    position += 1
                row.append(value)
            yield row


class TableWriter:
    """Escritura incremental en una base DuckDB temporal y copia final a Parquet."""

    def __init__(self, settings, workdir, name, width, *, typed):
        self.path = Path(workdir) / f"{name}.parquet"
        self.width, self.typed, self.rows = width, typed, 0
        self.overlay = set()
        self.preview_error = None
        self.batch = max(256, min(50_000, 400_000 // max(1, width)))
        self.buffer, self.overlays = [], []
        self.db = Path(workdir) / f"{name}.duckdb"
        import duckdb

        self.con = duckdb.connect(
            str(self.db), config={"autoinstall_known_extensions": False, "autoload_known_extensions": False}
        )
        self.con.execute(f"SET memory_limit='{int(settings.duckdb_memory_mb)}MB'")
        self.con.execute("SET threads=1")
        self.con.execute("SET preserve_insertion_order=true")
        self.con.execute(f"SET temp_directory='{sql_path(Path(workdir) / 'duckdb-spill')}'")
        self.con.execute(f"SET max_temp_directory_size='{int(settings.duckdb_temp_mb)}MB'")
        self.names = [f"c{i}" for i in range(width)]
        if typed:
            self.names += [f"t{i}" for i in range(width)] + [f"o{i}" for i in range(width)]
        self.con.execute("CREATE TABLE data(" + ", ".join(f"{n} VARCHAR" for n in self.names) + ")")

    def append(self, cells, overlay=None):
        """cells: textos (CSV) o pares (texto, etiqueta); overlay: {columna: texto con prefijo}."""
        self.buffer.append(cells)
        self.overlays.append(overlay)
        if overlay:
            self.overlay.update(overlay)
        self.rows += 1
        if len(self.buffer) >= self.batch:
            self.flush()

    def flush(self):
        if not self.buffer:
            return
        # Diferido: solo quien escribe derivados paga los ~20 MiB de NumPy.
        import numpy as np

        if self.typed:
            frame = {f"c{i}": np.array([row[i][0] for row in self.buffer], dtype=object) for i in range(self.width)}
        else:
            frame = {f"c{i}": np.array([row[i] for row in self.buffer], dtype=object) for i in range(self.width)}
        if self.typed:
            for i in range(self.width):
                frame[f"t{i}"] = np.array([row[i][1] for row in self.buffer], dtype=object)
                frame[f"o{i}"] = np.array([(o or {}).get(i) for o in self.overlays], dtype=object)
        import duckdb

        self.con.register("batch", frame)
        try:
            self.con.execute("INSERT INTO data SELECT " + ", ".join(self.names) + " FROM batch")
        except (UnicodeEncodeError, duckdb.Error):
            from fastapi import HTTPException

            raise HTTPException(422, "El archivo contiene caracteres Unicode no válidos.") from None
        finally:
            self.con.unregister("batch")
        self.buffer, self.overlays = [], []

    def finish(self, metadata):
        self.flush()
        select = [f"c{i}" for i in range(self.width)]
        if self.typed:
            select += [f"t{i}" for i in range(self.width)] + [f"o{i}" for i in sorted(self.overlay)]
        metadata = {**metadata, "overlay": sorted(self.overlay), "typed": self.typed}
        kv = json.dumps({"statia": metadata}, ensure_ascii=True).replace("'", "''")
        self.con.execute(
            f"COPY (SELECT {', '.join(select)} FROM data) TO '{sql_path(self.path)}' "
            f"(FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 65536, KV_METADATA {{statia: '{kv}'}})"
        )
        self.close()
        return {
            "path": str(self.path),
            "rows": self.rows,
            "bytes": self.path.stat().st_size,
            "sha256": file_sha256(self.path),
        }

    def close(self):
        try:
            self.con.close()
        finally:
            for path in (self.db, Path(str(self.db) + ".wal")):
                if path.exists():
                    path.unlink()


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def table_metadata(con, path):
    """Metadatos del derivado escritos por TableWriter (encabezados, tipos, versión)."""
    rows = con.execute("SELECT value FROM parquet_kv_metadata(?) WHERE key = 'statia'", [str(path)]).fetchall()
    if not rows:
        raise ValueError("El derivado no contiene metadatos de Statia.")
    value = rows[0][0]
    return json.loads(value.decode() if isinstance(value, (bytes, bytearray)) else value)["statia"]


def row_count(con, path):
    return con.execute("SELECT count(*) FROM read_parquet(?)", [str(path)]).fetchone()[0]


def clean_sql(index, typed):
    """Expresión SQL equivalente a profiling.clean() sobre el texto del derivado."""
    if not typed:
        return f"py_clean(c{index})"
    return (
        f"CASE WHEN t{index} = 's' THEN py_clean(c{index}) "
        f"WHEN t{index} = 'f' AND c{index} IN ('inf', '-inf', 'nan') THEN NULL ELSE c{index} END"
    )


def key_sql(index, typed):
    """Clave (tipo tras clean, texto) del perfil para duplicados de filas completas."""
    if not typed:
        return clean_sql(index, False)
    return (
        f"CASE WHEN ({clean_sql(index, True)}) IS NULL THEN NULL "
        f"ELSE (CASE t{index} WHEN 'd' THEN 's' ELSE t{index} END) || ':' || ({clean_sql(index, True)}) END"
    )


# DuckDB reserva bloques por columna leída: con cientos de columnas a la vez se agota la
# memoria acotada. Las lecturas anchas se hacen por lotes de columnas, en orden de archivo.
COLUMN_BATCH = 96


def fetch_columns(con, path, expressions, tail="", params=()):
    """Filas de muchas expresiones, leídas por lotes de columnas y unidas en el mismo orden."""
    rows = None
    for start in range(0, len(expressions), COLUMN_BATCH):
        part = con.execute(
            f"SELECT {', '.join(expressions[start : start + COLUMN_BATCH])} FROM read_parquet(?){tail}",
            [str(path), *params],
        ).fetchall()
        rows = part if rows is None else [left + right for left, right in zip(rows, part)]
    return rows or []


def distinct_rows(con, path, width, typed):
    """Filas distintas (mismas claves que el perfil). En tablas anchas, por huella encadenada.

    La huella es SHA-256 de una serialización inyectiva de las claves (longitud + texto, o «~»
    para ausencia), encadenada por lotes de columnas: dos filas tienen la misma huella solo si
    sus claves coinciden (salvo una colisión de SHA-256).
    """
    keys = [key_sql(i, typed) for i in range(width)]
    if width <= COLUMN_BATCH:
        return con.execute(
            f"SELECT count(*) FROM (SELECT DISTINCT {', '.join(keys)} FROM read_parquet(?))", [str(path)]
        ).fetchone()[0]

    def serial(batch):
        parts = [f"CASE WHEN ({k}) IS NULL THEN '~' ELSE length({k})::VARCHAR || ':' || ({k}) END" for k in batch]
        return f"concat({', '.join(parts)})"

    batches = [keys[start : start + COLUMN_BATCH] for start in range(0, width, COLUMN_BATCH)]
    con.execute(
        f"CREATE OR REPLACE TEMP TABLE statia_huella AS SELECT sha256({serial(batches[0])}) AS h FROM read_parquet(?)",
        [str(path)],
    )
    for batch in batches[1:]:
        con.execute(
            "CREATE OR REPLACE TEMP TABLE statia_huella AS SELECT sha256(d.h || p.s) AS h FROM statia_huella d "
            f"POSITIONAL JOIN (SELECT {serial(batch)} AS s FROM read_parquet(?)) p",
            [str(path)],
        )
    try:
        return con.execute("SELECT count(DISTINCT h) FROM statia_huella").fetchone()[0]
    finally:
        con.execute("DROP TABLE IF EXISTS statia_huella")


def remove_tree(path):
    import shutil

    shutil.rmtree(path, ignore_errors=True)


def new_workdir(prefix="statia-"):
    return Path(tempfile.mkdtemp(prefix=prefix))
