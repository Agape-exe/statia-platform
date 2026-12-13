"""Ingesta de datasets en segundo plano dentro del mismo proceso, con estados persistidos.

Estados en ``project_files.metadata.ingestion``: pendiente → procesando → listo | fallido.
No hay cola durable: si el proceso reinicia, un estado pendiente/procesando sin latido
reciente se presenta como fallido y se puede reintentar. La tarea usa el JWT del usuario
y la clave publicable; su tiempo se acota por la caducidad del token.
"""

import asyncio
import base64
import json
import logging
import os
import time
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException

from app.services.analysis_worker import run_calculation
from app.services.columnar import MIME, SCHEMA_VERSION, remove_tree
from app.services.derivation import size_error
from app.services.derived import table_entry
from app.services.ingestion_worker import limits, log_preview_failure, read_progress
from app.services.xlsform import has_data_sheets

logger = logging.getLogger(__name__)
STALE_SECONDS = 90
ACTIVE = ("pendiente", "procesando")
INTERRUPTED = "El procesamiento se interrumpió (por ejemplo, por un reinicio del servidor). Pulsa Reintentar."
FORM = "Este libro parece un instrumento (formulario XLSForm de Kobo u ODK), no un dataset."
FORM_AND_DATA = "Este libro incluye un formulario XLSForm de Kobo u ODK, además de otras hojas."
MESSAGES = {
    "memory": "El archivo supera la memoria disponible para procesarlo en este servidor. Reduce filas o columnas, "
    "o divide el archivo.",
    "timeout": "El procesamiento superó el tiempo disponible y se detuvo. Reintenta cuando el servidor esté libre "
    "o divide el archivo.",
    "failed": "No se pudo procesar el archivo dentro de los límites permitidos.",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def age(value):
    try:
        return time.time() - datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return float("inf")


def effective(file, registry):
    """Estado visible: una tarea activa sin latido ni registro en este proceso quedó interrumpida."""
    state = (file.get("metadata") or {}).get("ingestion")
    if not state:
        return None
    if state.get("status") in ACTIVE and file["id"] not in registry and age(state.get("updated_at")) > STALE_SECONDS:
        return {**state, "status": "fallido", "error": INTERRUPTED, "retryable": True, "stale": True}
    return state


def visible(file, registry):
    state = effective(file, registry)
    if state is None or state is file["metadata"].get("ingestion"):
        return file
    return {**file, "metadata": {**file["metadata"], "ingestion": state}}


def status(file, registry):
    return (effective(file, registry) or {}).get("status")


def token_expiry(token):
    """Caducidad declarada del JWT ya validado por Supabase Auth (no se usa para autenticar)."""
    try:
        payload = token.split(".")[1]
        return float(json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["exp"])
    except (IndexError, KeyError, TypeError, ValueError):
        return None


async def receive(upload, target, max_bytes, settings, *, error=None):
    """Copia la subida por bloques a un archivo temporal acotado, con SHA-256 en streaming."""
    import hashlib

    digest, size = hashlib.sha256(), 0
    with open(target, "wb") as output:
        while chunk := await upload.read(1024 * 1024):
            size += len(chunk)
            if size > max_bytes:
                raise error or size_error(settings)
            digest.update(chunk)
            output.write(chunk)
    await upload.close()
    return size, digest.hexdigest()


class Ingestion:
    """Una tarea por archivo; el registro vive en app.state (un worker, como el resto del motor)."""

    def __init__(self, app, store, user_id, record, source, workdir):
        self.app, self.store, self.user_id = app, store, user_id
        self.token = getattr(store, "token", "")
        self.record, self.source, self.workdir = record, source, workdir
        self.metadata = dict(record["metadata"])
        self.settings = app.state.settings

    async def patch(self, store, **state):
        self.metadata["ingestion"] = {**self.metadata.get("ingestion", {}), **state, "updated_at": now()}
        await store.update("project_files", {"id": self.record["id"]}, {"metadata": self.metadata})

    async def run(self):
        store = self.store
        uploaded = []
        try:
            expiry = token_expiry(self.token)
            budget = (expiry - time.time() - 60) if expiry else self.settings.ingest_timeout_seconds
            if budget < 45:
                raise HTTPException(
                    401, "Tu sesión caduca en menos de un minuto. Vuelve a iniciar sesión y pulsa Reintentar."
                )
            async with self.app.state.profile_lock:
                await self.patch(store, status="procesando", progress=0.02, stage="Leyendo el archivo", error=None)
                timeout = int(min(self.settings.ingest_timeout_seconds, max(30, budget - 30)))

                async def tick():
                    fraction = read_progress(self.workdir)
                    if fraction is not None:
                        await self.patch(store, progress=round(0.05 + 0.85 * fraction, 3), stage="Perfilando columnas")
                    else:
                        await self.patch(store)

                messages = dict(MESSAGES)
                if expiry and timeout < self.settings.ingest_timeout_seconds:
                    messages["timeout"] = (
                        "Tu sesión caduca antes de terminar el procesamiento. Vuelve a iniciar sesión y pulsa Reintentar."
                    )
                output = await run_calculation(
                    {
                        "name": self.record["original_name"],
                        "path": str(self.source),
                        "workdir": str(self.workdir),
                        "limits": limits(self.settings),
                    },
                    timeout=timeout,
                    memory_mb=320,
                    module="app.services.ingestion_worker",
                    messages=messages,
                    on_tick=tick,
                    output_limit=128 * 1024 * 1024,
                )
            log_preview_failure(output)
            if output["tables"]:
                await self.patch(store, progress=0.92, stage="Guardando el derivado privado")
            base = self.record["storage_path"].rsplit("/", 1)[0]
            tables, skipped = [], None
            for index, table in enumerate(output["tables"]):
                path = f"{base}/statia-derivado-{index}.parquet"
                if self.metadata["ingestion"].get("attempts", 1) > 1:
                    # Un reinicio puede dejar este objeto antes de publicar sus metadatos.
                    await store.remove_object(path)
                try:
                    await store.upload_file(path, table["path"], MIME)
                except HTTPException as exc:
                    reason = (exc.headers or {}).get("X-Statia-Error")
                    if reason not in ("storage_mime", "storage_size"):
                        raise
                    # El derivado es una aceleración: sin él se deriva de forma efímera desde el original.
                    skipped = (
                        "El derivado columnar no se guardó porque el bucket aún no admite Parquet "
                        "(migración 202612040011_derived_tables.sql). Se usa el original, con más espera."
                        if reason == "storage_mime"
                        else "El derivado columnar supera el tamaño por archivo de Storage. Se usa el original, "
                        "con más espera."
                    )
                    logger.warning("Derivado no guardado (%s); se usará el original.", reason)
                    for done in uploaded:
                        await store.remove_object(done)
                    uploaded.clear()
                    tables = []
                    break
                uploaded.append(path)
                tables.append(table_entry(table, path))
            state = self.metadata["ingestion"]
            only = output["metadata"].get("original_only")
            form = None
            if output["metadata"].get("looks_like_instrument"):
                form = FORM_AND_DATA if has_data_sheets(output["metadata"]) else FORM
            warning = " ".join(
                filter(
                    None,
                    [
                        form,
                        skipped,
                        output["metadata"]["warnings"][0] if only else None,
                    ],
                )
            )
            self.metadata = {
                **output["metadata"],
                "content_sha256": self.metadata["content_sha256"],
                **(
                    {
                        "derived": {
                            "schema_version": SCHEMA_VERSION,
                            "source_sha256": self.metadata["content_sha256"],
                            "tables": tables,
                        }
                    }
                    if skipped is None
                    else {}
                ),
                "ingestion": {
                    **state,
                    "status": "listo",
                    "progress": 1,
                    "stage": "Listo",
                    "error": None,
                    "finished_at": now(),
                    **({"warning": warning} if warning else {}),
                },
            }
            await self.patch(store)
            if skipped is None:
                self.warm_cache(output["tables"])
        except BaseException as exc:
            failure = exc if isinstance(exc, HTTPException) else None
            retryable = failure is None or failure.status_code in (401, 409, 502, 503, 504)
            message = failure.detail if failure else "El procesamiento se interrumpió. Pulsa Reintentar."
            try:
                for path in uploaded:
                    await asyncio.shield(store.remove_object(path))
                await asyncio.shield(
                    self.patch(
                        store, status="fallido", stage="Falló", error=message, retryable=retryable, finished_at=now()
                    )
                )
            except Exception:
                logger.warning("No se pudo registrar el fallo de una ingesta; se mostrará como interrumpida.")
            self.failure = failure or HTTPException(502, message)
            if not isinstance(exc, Exception):
                raise
        finally:
            await asyncio.to_thread(remove_tree, self.workdir)
            await store.close()

    def warm_cache(self, tables):
        """Los derivados recién verificados alimentan la caché local de «Ver datos»."""
        from app.services.derived import CACHE, evict

        if self.settings.derived_cache_mb <= 0:
            return
        try:
            CACHE.mkdir(parents=True, exist_ok=True)
            for table in tables:
                target = CACHE / f"{table['sha256']}.parquet"
                os.replace(table["path"], target)
                evict(self.settings, target)
        except OSError:
            pass


def start(app, store, user_id, record, source, workdir):
    """``store`` debe ser independiente de la petición (``fork``): la tarea la cierra al terminar."""
    registry = app.state.ingestions
    job = Ingestion(app, store, user_id, record, source, workdir)
    job.failure = None
    task = asyncio.create_task(job.run())
    registry[record["id"]] = task
    task.add_done_callback(lambda _: registry.pop(record["id"], None))
    return job, task


def new_state(attempts=1):
    return {
        "version": 1,
        "status": "pendiente",
        "progress": 0,
        "stage": "En espera",
        "error": None,
        "retryable": False,
        "attempt": str(uuid4()),
        "attempts": attempts,
        "started_at": now(),
        "updated_at": now(),
    }
