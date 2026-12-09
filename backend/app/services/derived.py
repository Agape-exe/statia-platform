"""Acceso a las tablas derivadas de un archivo del proyecto, con el JWT del usuario.

Una referencia (file_id, hoja) se resuelve así:
1. Derivado vigente (ingesta lista, misma huella del original y versión de esquema):
   se descarga de Storage por bloques, se verifica su SHA-256 y se guarda en una caché
   local acotada, nombrada por esa huella. Solo se usa tras leer el registro con RLS.
2. Archivo histórico o derivado ausente: se descarga el original a un directorio temporal
   y el proceso hijo que lo use (ejecución o «Ver datos») lo deriva de forma efímera en su
   propio directorio. El proceso de la API nunca carga DuckDB. No se persiste nada.
"""

import asyncio
import os
import tempfile
import time
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from app.services.columnar import MIME, SCHEMA_VERSION, new_workdir, remove_tree
from app.services.formats import STATISTICAL, WORKBOOKS
from app.services.workbook import header_row_for

CACHE = Path(tempfile.gettempdir()) / "statia-derivados"


def derive_original(file_type, path, settings, workdir, sheet, header_row=None, *, preview=False):
    """Deriva una tabla o una hoja concreta de un libro desde un original en disco."""
    from app.services.derivation import csv_table, json_table
    from app.services.statfiles import stat_table
    from app.services.workbook import workbook_tables

    try:
        if file_type in ("csv", "tsv"):
            try:
                return csv_table(path, settings, workdir, "\t" if file_type == "tsv" else None).describe()
            except UnicodeDecodeError:
                raise HTTPException(
                    422, "No se pudo leer la codificación. Guarda el archivo como UTF-8 o UTF-8 con BOM."
                ) from None
        if file_type == "json":
            return json_table(path, settings, workdir).describe()
        if file_type in STATISTICAL:
            return stat_table(path, file_type, settings, workdir).describe()
        if file_type in WORKBOOKS:
            entry = workbook_tables(path, settings, workdir, [sheet], header_rows={sheet: header_row})[1][0]
            if entry["table"] is None:
                prefix = "No se puede leer esta hoja: " if preview else "No se puede perfilar esta hoja: "
                raise HTTPException(422, prefix + " ".join(entry["warnings"]))
            return {**entry["table"].describe(), "empty_unnamed_columns": entry["layout"]["empty_unnamed_columns"]}
    except HTTPException as exc:
        if preview and exc.detail == "La hoja seleccionada no existe en el libro.":
            raise HTTPException(422, "La hoja seleccionada no existe en el original.") from None
        raise
    except Exception:
        raise HTTPException(
            422,
            "No se pudo leer el original. Comprueba su formato y hoja seleccionada."
            if preview
            else "No se pudo interpretar el archivo. Comprueba su formato, estructura y límites.",
        ) from None
    raise HTTPException(422, "Ver datos solo está disponible para datasets.")


def ingestion_status(file):
    """Estado de la ingesta en segundo plano; los archivos históricos no tienen estado."""
    return (file.get("metadata", {}).get("ingestion") or {}).get("status")


def derived_entry(file, sheet):
    metadata = file.get("metadata", {})
    derived = metadata.get("derived") or {}
    if (
        ingestion_status(file) != "listo"
        or derived.get("schema_version") != SCHEMA_VERSION
        or not metadata.get("content_sha256")
        or derived.get("source_sha256") != metadata.get("content_sha256")
    ):
        return None
    # Otra fila de encabezado es otra lectura de la hoja: su derivado anterior deja de servir.
    header_row = header_row_for(metadata, sheet)
    return next(
        (t for t in derived.get("tables", []) if t.get("sheet") == sheet and t.get("header_row") == header_row), None
    )


def cached(sha256):
    path = CACHE / f"{sha256}.parquet"
    if path.exists():
        try:
            os.utime(path)
        except OSError:
            return None
        return path
    return None


def evict(settings, keep):
    limit = settings.derived_cache_mb * 1024 * 1024
    files = sorted(CACHE.glob("*.parquet"), key=lambda item: item.stat().st_mtime)
    total = sum(item.stat().st_size for item in files)
    for item in files:
        if total <= limit:
            break
        if item == keep:
            continue
        total -= item.stat().st_size
        try:
            item.unlink()
        except OSError:
            pass


async def fetch_derived(store, entry, settings):
    """Derivado verificado por SHA-256 en la caché local; nunca se confía en un archivo parcial."""
    hit = cached(entry["sha256"])
    if hit is not None:
        return hit
    CACHE.mkdir(parents=True, exist_ok=True)
    partial = CACHE / f".{entry['sha256']}.{os.getpid()}.{time.monotonic_ns()}.partial"
    try:
        size, digest = await store.download_to(entry["path"], partial, max_bytes=max(entry["bytes"], 1))
        if size != entry["bytes"] or digest != entry["sha256"]:
            raise HTTPException(
                409, "El derivado guardado no coincide con su huella. Reintenta el procesamiento del archivo."
            )
        target = CACHE / f"{entry['sha256']}.parquet"
        os.replace(partial, target)
    finally:
        if partial.exists():
            partial.unlink()
    await asyncio.to_thread(evict, settings, target)
    return target


@asynccontextmanager
async def opened_tables(store, settings):
    """Prepara tablas locales para un proceso hijo y elimina los temporales al salir.

    Devuelve ``{"path"}`` (derivado verificado) u ``{"original"}`` (original descargado que
    el hijo deriva con ``local_table``), siempre con la huella y el tamaño del original.
    """
    workdirs, downloaded = [], {}

    async def open_table(file, sheet):
        entry = derived_entry(file, sheet)
        if entry is not None:
            try:
                path = await fetch_derived(store, entry, settings)
                return {"path": str(path), "sha256": file["metadata"]["content_sha256"], "bytes": file.get("file_size")}
            except HTTPException as exc:
                if exc.status_code != 422:
                    raise
                # Derivado ausente en Storage: se conserva el acceso mediante el original.
        if file["id"] not in downloaded:
            workdir = new_workdir()
            workdirs.append(workdir)
            source = workdir / f"original.{file['file_type']}"
            size, digest = await store.download_to(file["storage_path"], source, max_bytes=settings.max_file_bytes)
            downloaded[file["id"]] = {"original": str(source), "sha256": digest, "bytes": size}
        return {**downloaded[file["id"]], "header_row": header_row_for(file["metadata"], sheet)}

    try:
        yield open_table
    finally:
        for workdir in workdirs:
            await asyncio.to_thread(remove_tree, workdir)


def table_entry(table, path, header_row=None):
    """Registro de un derivado guardado en ``metadata.derived.tables``."""
    return {
        "sheet": table["sheet"],
        "path": path,
        "sha256": table["sha256"],
        "bytes": table["bytes"],
        "rows": table["rows"],
        "columns": len(table["headers"]),
        **({"header_row": header_row} if header_row is not None else {}),
    }


async def replace_derived(store, file, metadata, sheet, tables):
    """Guarda el derivado de una hoja releída con otro encabezado: (metadatos, objeto obsoleto).

    Si el bucket no admite el nuevo derivado, la hoja se deriva del original en cada uso.
    """
    derived = metadata.get("derived")
    if not derived:
        return metadata, None
    previous = next((t["path"] for t in derived["tables"] if t["sheet"] == sheet), None)
    kept = [t for t in derived["tables"] if t["sheet"] != sheet]
    table = next(t for t in tables if t["sheet"] == sheet)
    path = f"{file['storage_path'].rsplit('/', 1)[0]}/statia-derivado-{uuid4().hex}.parquet"
    try:
        await store.upload_file(path, table["path"], MIME)
        kept.append(table_entry(table, path, header_row_for(metadata, sheet)))
    except HTTPException as exc:
        if (exc.headers or {}).get("X-Statia-Error") not in ("storage_mime", "storage_size"):
            raise
    return {**metadata, "derived": {**derived, "tables": kept}}, previous


@contextmanager
def local_table(table, file_type, sheet, settings, *, preview=False):
    """En el proceso hijo: ruta del Parquet, derivando antes si solo llegó el original."""
    if "original" not in table:
        yield table["path"]
        return
    workdir = new_workdir()
    try:
        original, header_row = Path(table["original"]), table.get("header_row")
        derived = derive_original(file_type, original, settings, workdir, sheet, header_row, preview=preview)
        # La vista Datos omite estas columnas; un histórico puede no tenerlas en sus metadatos.
        table["empty_unnamed_columns"] = derived.get("empty_unnamed_columns", [])
        yield derived["path"]
    finally:
        remove_tree(workdir)
