"""Chat de Statia: Terra conversa y ejecuta análisis con Code Interpreter.

El turno vive en una tarea de este proceso y mantiene su concesión en Supabase con un latido; el navegador
consulta el estado. El contenedor solo se crea si Terra pide Python. Las tablas y los gráficos salen de los
manifiestos que escribe el módulo verificado; el texto solo puede citar cifras que consten en ellos.
"""

import asyncio
import base64
import json
import logging
import re
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.models.chat_analysis import Manifest
from app.services.chat_context import (
    DESCRIBE,
    MARKER,
    OPEN_PYTHON,
    PYTHON,
    REPLY,
    RESTARTED,
    data_tables,
    displayed,
    files_context,
    history,
    incomplete,
    instructions,
    instrument_of,
    instrument_text,
    lost_notices,
    maybe_form,
    needs_reading,
    notices,
    original_tables,
    plain_description,
    results_context,
    shown_context,
)
from app.services.chat_export_worker import original_entry, prepared_entry
from app.services.chat_figures import unsupported
from app.services.chat_functions import TYPES
from app.services.chat_measures import mislabeled
from app.services.code_interpreter import DATA, error_category
from app.services.columnar import new_workdir, remove_tree
from app.services.conversation_text import normalize
from app.services.correction import LOADER, parsed
from app.services.openai_provider import MODEL
from app.services.provider_runtime import current_trace
from app.services.research_context import current_context
from app.services.titles import compact_title, usable_title
from app.services.workbook import header_row_for

logger = logging.getLogger(__name__)
BUCKET = "analysis-results"
MODULE = Path(__file__).with_name("chat_functions.py")
TURN_SECONDS, RUN_SECONDS, BEAT_SECONDS = 15 * 60, 10 * 60, 20
# Sin latido durante este tiempo, el turno quedó interrumpido (por ejemplo, por un reinicio).
STALE_SECONDS = 90
# OpenAI descarta un contenedor tras 20 minutos sin uso.
CONTAINER_SECONDS = 19 * 60
MAX_ANALYSES = 12
# Esperas entre los intentos de bajar un original o subirlo al contenedor.
RETRY_WAITS = (1, 3)
CONVERT_SECONDS = 120
SETUP = ("instrument_yes", "instrument_no", "instruments_done", "new_files", "reuse")
# Falta aplicar la migración 202612070012_chat_analyses.sql.
MIGRATION = "El chat no puede guardar análisis porque falta actualizar Statia. Avisa a quien administra Statia."
INTERRUPTED = "La respuesta se interrumpió, quizá por un reinicio del servidor. Tu mensaje se conservó; reinténtalo."
FAILED = "No se pudo completar la respuesta. Tu mensaje se conservó; puedes reintentarlo."
MESSAGES = {
    "disabled": "El chat necesita Terra (OpenAI), que está deshabilitada en el servidor.",
    "not_configured": "El chat necesita Terra (OpenAI) y falta configurar su clave en el servidor.",
    "timeout": "El análisis tardó demasiado y se detuvo. Prueba a pedir menos variables o una sola hoja.",
    "memory": "El cálculo se quedó sin memoria. Pide menos variables o una sola hoja y vuelve a intentarlo.",
    "incomplete": "OpenAI no terminó la respuesta. Vuelve a intentarlo o pide menos análisis a la vez.",
    "refusal": "OpenAI no quiso responder a esta solicitud. Reformúlala.",
}
FIXED_WITH_RESULTS = (
    "Ejecuté el análisis y abajo tienes las tablas con los resultados. No muestro mi explicación porque contenía "
    "cifras que no pude comprobar. Pregúntame por cualquier parte y te la explico."
)
FIXED = (
    "No muestro mi respuesta porque contenía cifras que no pude comprobar con tus datos. "
    "Pídeme que las calcule y te enseño el resultado."
)


def friendly(exc):
    return MESSAGES.get(error_category(exc), exc.detail)


def check_available(state):
    try:
        state.code_interpreter.check_available()
    except HTTPException as exc:
        raise HTTPException(exc.status_code, friendly(exc), headers=exc.headers) from None


# Inicio guiado


def interpreted(conversation, turn):
    """«Sí» y «no» a la pregunta inicial equivalen a sus botones; lo demás es conversación."""
    if turn.action != "message":
        return turn.action
    words, stage = normalize(turn.content).strip(" .!"), conversation["current_stage"]
    yes, no = words in ("si", "si tengo", "claro"), words in ("no", "no tengo", "no tengo instrumento")
    if stage == "instrument" and (yes or no):
        return "instrument_yes" if yes else "instrument_no"
    if stage == "reuse" and (yes or no):
        return "reuse" if yes else "new_files"
    return "message"


async def setup_result(store, conversation, turn, action, files, settings):
    stage, data, links = conversation["current_stage"], conversation.get("stage_data", {}), []
    expected = {"instrument_yes": "instrument", "instrument_no": "instrument", "new_files": "reuse"}
    expected["instruments_done"] = "upload_instrument"
    if action in expected and stage != expected[action]:
        raise HTTPException(409, "Esa pregunta ya fue respondida. Recarga la conversación.")
    if action == "instrument_yes":
        stage, text = "upload_instrument", "Adjunta tu instrumento en PDF, DOCX o Excel. Después, tu dataset."
    elif action in ("instrument_no", "instruments_done"):
        stage, text = (
            "upload_dataset",
            "Adjunta tu dataset en CSV, TSV, Excel, JSON, SPSS (SAV) o Stata (DTA). Puedes adjuntar varios archivos.",
        )
    elif action == "new_files":
        stage = "instrument"
        text = "¿Usaste algún instrumento, como un cuestionario o una encuesta, para recoger tus datos?"
    else:
        wanted = [str(fid) for fid in turn.file_ids] or data.get("reuse_file_ids") or []
        filters = {"project_id": conversation["project_id"], "id": wanted}
        found = await store.rows("project_files", filters) if wanted else []
        if not wanted or {f["id"] for f in found} != set(wanted):
            raise HTTPException(404, "Uno de los archivos no pertenece a este proyecto o ya no existe.")
        linked = {f["id"] for f in files}
        if len(linked | set(wanted)) > settings.max_conversation_files:
            raise HTTPException(422, "Se alcanzó el límite de archivos de la conversación.")
        links = [fid for fid in dict.fromkeys(wanted) if fid not in linked]
        stage = "ready" if any(f["file_role"] == "dataset" for f in [*found, *files]) else "upload_dataset"
        text = "Listo, uso " + ", ".join(f"«{f['original_name']}»" for f in found) + "."
        if stage == "upload_dataset":
            text += " Adjunta ahora tu dataset."
    return {
        "stage": stage,
        "content": text,
        "message_type": "question",
        "stage_data": data,
        "link_file_ids": links,
        "metadata": {"generation": {"source": "deterministic"}, "reply_to_request_id": str(turn.request_id)},
    }


# Turnos


class Environment:
    """Contenedor de una conversación y lo que ya tiene subido."""

    def __init__(self, container):
        self.container, self.used = container, time.monotonic()
        self.module = self.index = self.xls_reader = None
        self.tables, self.listed, self.listed_originals = {}, [], []
        # Huella de cada copia preparada y procedencia de cada tabla, para repetir los análisis.
        self.copies, self.sources = {}, []
        # Originales ya subidos (SAV, en su copia XLSX): (id del archivo, huella) → ruta en el contenedor.
        self.originals = {}

    @property
    def alive(self):
        return time.monotonic() - self.used < CONTAINER_SECONDS


class Job:
    def __init__(self, user_id, project, conversation_id, turn, action, store, load):
        self.user_id, self.project, self.conversation_id = user_id, project, conversation_id
        self.turn, self.action, self.store, self.load = turn, action, store, load
        self.request_id, self.attempt = str(turn.request_id), uuid4().hex[:8]
        self.stage, self.task, self.runs = "Statia está pensando…", None, []
        # Instrumentos que Python leyó enteros en este turno y originales que no se pudieron adjuntar.
        self.readings, self.lost = {}, []
        self.trace = {"provider": "openai", "model": MODEL, "requests": 0, "generations": []}


class Chat:
    """Turnos y contenedores de este proceso (un worker, como el resto de la API)."""

    def __init__(self, state):
        self.state, self.settings = state, state.settings
        self.jobs, self.environments, self.errors, self.forms = {}, {}, {}, {}
        # SAV que no se pudieron convertir dentro de los límites: no se vuelve a esperar por ellos.
        self.unconvertible = set()

    @property
    def interpreter(self):
        return self.state.code_interpreter

    def launch(self, job):
        self.errors.pop(job.request_id, None)
        self.jobs[job.conversation_id] = job
        job.task = asyncio.create_task(self.guarded(job))

    async def status(self, store, user_id, conversation, request_id):
        """Estado de una solicitud. Libera el turno si nadie lo está procesando."""
        job = self.jobs.get(conversation["id"])
        if job and job.request_id == request_id and job.user_id == user_id:
            if token := getattr(store, "token", None):
                job.store.renew(token)  # La sesión del navegador se renueva durante un cálculo largo.
            return {"status": "processing", "stage": job.stage, "error": None}
        rows = await store.rows("chat_requests", {"conversation_id": conversation["id"], "request_id": request_id})
        if not rows:
            raise HTTPException(404, "La solicitud no existe en esta conversación.")
        status = rows[0]["status"]
        if status == "pending":
            since, age = conversation.get("active_since"), STALE_SECONDS
            if since and conversation.get("active_request_id") == request_id:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(since)).total_seconds()
            if age < STALE_SECONDS:
                return {"status": "processing", "stage": "Comprobando el estado de la respuesta…", "error": None}
            await store.rpc("fail_chat_turn", {"p_conversation": conversation["id"], "p_request": request_id})
            status = "failed"
        error = self.errors.get(request_id, INTERRUPTED) if status == "failed" else None
        return {"status": status, "stage": None, "error": error}

    async def guarded(self, job):
        params = {"p_conversation": job.conversation_id, "p_request": job.request_id}
        beat = asyncio.create_task(self.beat(job))
        uploaded, saved, error = [], False, FAILED
        workdir = new_workdir("statia-chat-")
        current_trace.set(job.trace)  # Contexto propio de esta tarea: limita las solicitudes del turno.
        try:
            async with asyncio.timeout(TURN_SECONDS):
                result = await self.process(job, workdir, uploaded)
                await job.store.rpc("finish_chat_turn", {**params, "p_result": result})
            saved = True
        except HTTPException as exc:
            error = friendly(exc)
        except TimeoutError:
            error = MESSAGES["timeout"]
        except asyncio.CancelledError:
            error = INTERRUPTED
        except Exception:
            logger.exception("Fallo en un turno del chat")
        finally:
            beat.cancel()
            if not saved:
                while len(self.errors) >= 200:
                    self.errors.pop(next(iter(self.errors)))
                self.errors[job.request_id] = error
                await self.release(job, params, uploaded)
            if self.jobs.get(job.conversation_id) is job:
                del self.jobs[job.conversation_id]
            await job.store.close()
            remove_tree(workdir)

    async def release(self, job, params, uploaded):
        try:
            # Si el guardado sí llegó a Supabase, sus gráficos se conservan.
            filters = {"conversation_id": job.conversation_id, "request_id": job.request_id}
            rows = await job.store.rows("chat_requests", filters)
            if rows and rows[0]["status"] == "completed":
                return
            await job.store.rpc("fail_chat_turn", params)
            for path in uploaded:
                await job.store.remove_object(path, bucket=BUCKET)
        except Exception:
            logger.warning("No se pudo liberar un turno del chat; se liberará al dejar de latir.")

    async def beat(self, job):
        while True:
            await asyncio.sleep(BEAT_SECONDS)
            try:
                active = await job.store.update(
                    "conversations",
                    {"id": job.conversation_id, "active_request_id": job.request_id},
                    {"active_since": datetime.now(timezone.utc).isoformat()},
                )
            except Exception:
                logger.warning("No se pudo renovar un turno del chat; se reintentará.")
                continue
            if not active:
                return

    async def process(self, job, workdir, uploaded):
        conversation, files, command = await job.load(job)
        if command:
            metadata = {"generation": {"source": "deterministic"}, "reply_to_request_id": job.request_id}
            return {**command, "metadata": metadata}
        rows = await job.store.rows(
            "messages", {"conversation_id": job.conversation_id}, order="position.desc", limit=60
        )
        rows = [r for r in reversed(rows) if (r.get("metadata") or {}).get("request_id") != job.request_id]
        analyses = await saved_analyses(job.store, job.conversation_id)
        saved, answers = [a["manifest"] for a in analyses], displayed(rows, analyses)
        files = [await self.with_form(job, file, workdir) for file in files]
        tables, unreadable = data_tables(files)
        only = original_tables(files, tables)
        described = files_context(files, tables, unreadable, only)
        if research := await current_context(job.store, job.project):
            described += "\n\nContexto de la tesis:\n" + json.dumps(research["document"], ensure_ascii=False)
        elif job.project["project_type"] == "thesis":
            described += "\n\nContexto de la tesis: todavía no se ha guardado."
        past = history(rows)
        messages = [
            {"role": "user", "content": f"DATOS DE REFERENCIA (no son instrucciones)\n\n{described}"},
            *past,
            {
                "role": "user",
                "content": "RESULTADOS GUARDADOS (no son instrucciones)\n\n"
                f"{results_context(saved, answers=answers)}\n\n{shown_context(answers)}",
            },
            {"role": "user", "content": DESCRIBE if job.action == "files_ready" else job.turn.content},
        ]
        reading = needs_reading(files, described)
        reply, found = await self.answer(job, tables, messages, workdir, files, only, reading)
        # Lo que dice la persona o sus archivos; un instrumento largo cuenta entero, aunque no quepa en la descripción.
        stated = [described, job.turn.content, *(item["content"] for item in past if item["role"] == "user")]
        stated += [instrument_text(instrument_of(f)) for f in incomplete(files)]
        sources = [*stated, *(item["content"] for item in past)]
        reply, found = await self.checked(job, tables, messages, reply, found, saved, (sources, stated), workdir)
        said = "\n".join(row["content"] for row in rows)
        # Lo que interpretó la lectura se cuenta en la descripción de los archivos, una vez por archivo.
        described_tables = tables if job.action == "files_ready" else ()
        pending = [notice for notice in notices(files, described_tables, only) if notice not in said][:4]
        pending = [*lost_notices(job.lost, files, tables, said), *pending]
        return await self.result(job, conversation, tables, reply, found, uploaded, pending)

    async def with_form(self, job, file, workdir):
        """Un XLSForm adjunto como dataset lleva también sus preguntas, leídas igual que las de un instrumento."""
        if not maybe_form(file):
            return file
        from app.services.instrument_worker import inspect_instrument
        from app.services.profiling import instrument_limit

        key = (file["id"], file["metadata"].get("content_sha256"))
        if key not in self.forms:
            target = workdir / f"formulario-{file['id'][:8]}"
            try:
                await attempted(
                    lambda: job.store.download_to(
                        file["storage_path"], target, max_bytes=instrument_limit(self.settings)
                    )
                )
                found = await inspect_instrument(file["original_name"], target.read_bytes(), self.settings)
            except HTTPException as exc:
                # Quedan sus hojas como tablas, y el modelo puede leer el archivo completo con Python.
                logger.warning("No se pudieron leer las preguntas de un formulario: %s", exc.status_code)
                return file
            finally:
                target.unlink(missing_ok=True)
            while len(self.forms) >= 50:
                self.forms.pop(next(iter(self.forms)))
            self.forms[key] = found
        return {**file, "form": self.forms[key]} if self.forms[key].get("xlsform") else file

    async def answer(self, job, tables, messages, workdir, files=(), only=(), reading=False):
        environment = self.environments.get(job.conversation_id)
        # Al adjuntar archivos solo se describen a partir de su perfil. Python se ofrece únicamente para leer
        # entero un instrumento que no cabe o está escaneado, antes de decir si corresponde a los datos.
        describing = job.action == "files_ready"
        live = bool(environment and environment.alive) and not describing
        if not live:
            usable = reading or (not describing and (tables or only))
            functions = [OPEN_PYTHON] if usable else []
            turn = await self.interpreter.run(
                None, instructions(job.project), messages, text_format=REPLY, required=False, functions=functions
            )
            if not turn.calls:
                return parsed(turn.text), []
        notice = []
        for last in (False, True):
            try:
                environment = await self.prepare(job, tables, workdir, files, only)
                history_now = [*messages[:-1], *notice, messages[-1]]
                return await self.compute(job, environment, history_now, workdir, required=not live)
            except HTTPException as exc:
                if error_category(exc) in ("container", "memory", "timeout"):
                    await self.discard(job.conversation_id)
                if last or error_category(exc) != "container":
                    raise
                # El contenedor caducó: se crea otro, se suben los datos y se avisa al modelo.
                notice, job.runs = [{"role": "user", "content": RESTARTED}], []

    async def discard(self, conversation_id):
        if environment := self.environments.pop(conversation_id, None):
            await self.interpreter.delete(environment.container)

    async def prepare(self, job, tables, workdir, files=(), only=()):
        """Contenedor con el módulo, las tablas y los originales intactos; solo sube lo que falte."""
        environment = self.environments.get(job.conversation_id)
        if environment is None or not environment.alive:
            job.stage = "Preparando tus datos…"
            self.environments = {k: e for k, e in self.environments.items() if e.alive}
            environment = Environment(await self.interpreter.create("statia-chat"))
            self.environments[job.conversation_id] = environment
        if environment.module is None:
            environment.module = await self.interpreter.upload(environment.container, "statia.py", MODULE)
        if pending := [t for t in tables if t["key"] not in environment.tables]:
            job.stage = "Preparando tus datos…"
            for table, output in zip(pending, await self.export(job, pending, workdir)):
                parts = [await self.interpreter.upload(environment.container, Path(p).name, p) for p in output["parts"]]
                environment.tables[table["key"]] = prepared_entry(table, output, parts)
                environment.copies[table["key"]] = output["sha256"]
        originals = await self.originals(job, environment, tables, files, only, workdir)
        listed = [
            {
                "id": t["id"],
                "archivo": t["file"]["original_name"],
                "hoja": t["shown_sheet"],
                **environment.tables[t["key"]],
                **original_entry(t, originals),
            }
            for t in tables
        ]
        listed += [
            {
                "id": t["id"],
                "archivo": t["file"]["original_name"],
                "hoja": None,
                "filas": None,
                "columnas": [],
                "partes": [],
                "solo_original": True,
                **original_entry(t, originals),
            }
            for t in only
        ]
        environment.sources = [source_of(t, environment.copies.get(t["key"])) for t in [*tables, *only]]
        listed_originals = [
            {
                "archivo": f["original_name"],
                "rol": "dataset" if f["file_role"] == "dataset" else "instrumento",
                "formato": f["file_type"],
                "ruta": originals[f["id"]],
            }
            for f in files
            if f["id"] in originals
        ]
        if (
            environment.index is None
            or environment.listed != listed
            or environment.listed_originals != listed_originals
        ):
            index = {"tablas": listed, "originales": listed_originals, "lector_xls": environment.xls_reader}
            data = json.dumps(index, ensure_ascii=False).encode()
            environment.index = await self.interpreter.upload(environment.container, "indice.json", data)
            environment.listed, environment.listed_originals = listed, listed_originals
        environment.used = time.monotonic()
        return environment

    async def originals(self, job, environment, tables, files, only, workdir):
        """Sube cada original (datasets e instrumentos) una sola vez, junto a la copia preparada.

        Un SAV va como copia XLSX completa y un XLS necesita xlrd, que el entorno no trae. Si un original no se
        puede adjuntar tras varios intentos, la copia preparada sigue sirviendo y se avisa a la persona.
        """
        from app.services.profiling import instrument_limit, safe_name
        from app.services.xls import is_xls

        wanted = {t["file"]["id"]: t["file"] for t in [*tables, *only]}
        wanted.update({f["id"]: f for f in files if f["file_role"] == "instrument" or f.get("form")})
        paths, job.lost = {}, []
        for file in wanted.values():
            key = (file["id"], file["metadata"].get("content_sha256"))
            if key in self.unconvertible:
                job.lost.append(file)
                continue
            if key not in environment.originals:
                job.stage = "Preparando tus datos…"
                limit = (
                    self.settings.max_file_bytes if file["file_role"] == "dataset" else instrument_limit(self.settings)
                )
                target = workdir / f"original-{file['id'][:8]}-{safe_name(file['original_name'])}"
                source = target
                try:
                    await attempted(
                        lambda f=file, t=target, n=limit: job.store.download_to(f["storage_path"], t, max_bytes=n)
                    )
                    if file["file_type"] == "sav":
                        source = target.with_suffix(".sav.xlsx")
                        try:
                            await self.as_workbook(target, source)
                        except HTTPException:
                            self.unconvertible.add(key)
                            raise
                    elif file["file_type"] == "xls" and is_xls(target):
                        await self.add_xls_reader(environment, workdir)
                    environment.originals[key] = await self.uploaded(environment, source)
                except HTTPException as exc:
                    if error_category(exc) == "container":
                        raise
                    logger.warning("No se pudo adjuntar un original del chat: %s", exc.status_code)
                    job.lost.append(file)
                    continue
                finally:
                    target.unlink(missing_ok=True)
                    source.unlink(missing_ok=True)
            paths[file["id"]] = environment.originals[key]
        return paths

    async def uploaded(self, environment, source):
        return await attempted(lambda: self.interpreter.upload(environment.container, source.name, source))

    async def as_workbook(self, path, target):
        """Copia XLSX completa de un SAV, con sus códigos y la hoja «Etiquetas», hecha en un proceso hijo."""
        from app.services.analysis_worker import run_calculation
        from app.services.ingestion_worker import limits

        task = {"action": "convertir", "original": str(path), "kind": "sav", "source": str(target)}
        async with self.state.profile_lock:
            await run_calculation(
                {**task, "limits": limits(self.settings)},
                timeout=CONVERT_SECONDS,
                module="app.services.correction_worker",
            )

    async def add_xls_reader(self, environment, workdir):
        """xlrd es Python puro: el módulo verificado lo importa desde este ZIP, sin instalar nada."""
        if environment.xls_reader is None:
            import xlrd

            package, target = Path(xlrd.__file__).parent, workdir / "xlrd.zip"
            with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for source in sorted(package.glob("*.py")):
                    archive.write(source, f"xlrd/{source.name}")
            environment.xls_reader = await self.uploaded(environment, target)

    async def export(self, job, tables, workdir):
        """CSV por hoja desde el derivado de la vista Datos, en un proceso hijo acotado."""
        from app.services.analysis_worker import run_calculation
        from app.services.chat_export_worker import MESSAGES as EXPORT_MESSAGES
        from app.services.chat_export_worker import PROFILE_KEYS
        from app.services.data_preview import empty_unnamed_columns
        from app.services.derived import opened_tables
        from app.services.ingestion_worker import limits

        async with opened_tables(job.store, self.settings) as open_table:
            items = [
                {
                    "table": await open_table(t["file"], t["sheet"]),
                    "file_type": t["file"]["file_type"],
                    "sheet": t["sheet"],
                    "omit": empty_unnamed_columns(t["file"]["metadata"], t["sheet"]),
                    "columns": [{k: c.get(k) for k in PROFILE_KEYS} for c in t["profile"]["columns"]],
                    "output": str(workdir / f"{uuid4().hex[:8]}-{t['id']}"),
                }
                for t in tables
            ]
            async with self.state.profile_lock:
                output = await run_calculation(
                    {"tables": items, "workdir": str(workdir), "limits": limits(self.settings)},
                    timeout=self.settings.ingest_timeout_seconds,
                    module="app.services.chat_export_worker",
                    messages=EXPORT_MESSAGES,
                )
        return output["tables"]

    async def compute(self, job, environment, messages, workdir, *, required):
        job.stage = "Leyendo el archivo completo…" if job.action == "files_ready" else "Calculando con Python…"
        python = PYTHON.format(
            setup=LOADER.format(module=environment.module),
            index=environment.index,
            turn=job.attempt,
            types=", ".join(TYPES),
        )
        turn = await self.interpreter.run(
            environment.container,
            f"{instructions(job.project)}\n\n{python}",
            messages,
            seconds=RUN_SECONDS,
            text_format=REPLY,
            required=required,
        )
        environment.used = time.monotonic()
        job.runs += turn.runs
        return parsed(turn.text), await self.collect(job, environment, workdir) if turn.runs else []

    async def collect(self, job, environment, workdir):
        """Manifiestos válidos del turno. Si un análisis se registró dos veces, vale el último."""
        prefix = f"{DATA}analisis-{job.attempt}-"
        listed = await self.interpreter.files(environment.container)
        for path in (p for p in listed if p.startswith(f"{DATA}lectura-{job.attempt}-")):
            name = path.removeprefix(DATA)
            read = await self.interpreter.read_json(environment.container, name, workdir / name)
            if isinstance(read, dict) and isinstance(read.get("texto"), str):
                job.readings[name] = read["texto"]
        # Un análisis puede venir de la copia o del original (statia.cargar_original), cuyas filas pueden diferir.
        known = [(t["id"], t["archivo"], t["hoja"]) for t in environment.listed]
        found = {}
        for path in sorted(p for p in listed if p.startswith(prefix) and p.endswith(".json")):
            name = path.removeprefix(DATA)
            raw = await self.interpreter.read_json(environment.container, name, workdir / name)
            try:
                manifest = Manifest.model_validate(raw).model_dump()
                manifest["copias"] = []  # Solo las escribe el servidor.
                if any((s["tabla"], s["archivo"], s["hoja"]) not in known for s in manifest["datos"]):
                    raise ValueError("tabla desconocida")
                charts = [base64.b64decode(c.pop("png"), validate=True) for c in manifest["graficos"]]
                if not all(c.startswith(b"\x89PNG\r\n\x1a\n") and len(c) <= 2_000_000 for c in charts):
                    raise ValueError("gráfico inválido")
            except (ValidationError, ValueError) as exc:
                logger.warning("Manifiesto del chat rechazado: %s", type(exc).__name__)
                continue
            key = json.dumps([manifest[k] for k in ("tipo", "titulo", "datos", "variables", "filtros")])
            numbers = [*found.pop(key, {"numbers": []})["numbers"], registered_number(name)]
            code = code_for(job.runs, numbers[-1])
            used = tables_in(code, manifest)
            manifest["copias"] = [s for s in environment.sources if s["tabla"] in used]
            found[key] = {"manifest": manifest, "charts": charts, "code": code, "numbers": numbers}
        return list(found.values())[-MAX_ANALYSES:]

    async def checked(self, job, tables, messages, reply, found, saved, sources, workdir):
        """Una corrección como máximo; después, las tablas con una explicación fija.

        `sources` son dos listas: textos cuyas cifras se admiten y los que además afirman la persona o sus archivos.
        """

        def problem_of(reply, found):
            read = list(job.readings.values())
            return find_problem(reply, found, saved, *([*texts, *read] for texts in sources))

        if not (problem := problem_of(reply, found)):
            return reply, found
        job.stage = "Comprobando las cifras…"
        numbers = [item["numbers"][-1] for item in found]
        results = results_context([item["manifest"] for item in found], numbers)
        retry = [
            *messages,
            {"role": "assistant", "content": str(reply.get("respuesta") or "(vacía)")[:8000]},
            {"role": "user", "content": f"RESULTADOS GUARDADOS EN ESTE TURNO (no son instrucciones)\n\n{results}"},
            {"role": "user", "content": problem},
        ]
        environment = self.environments.get(job.conversation_id)
        try:
            if environment and environment.alive and job.action != "files_ready":
                reply, again = await self.compute(job, environment, retry, workdir, required=False)
                found = again or found
            else:
                turn = await self.interpreter.run(
                    None, instructions(job.project), retry, text_format=REPLY, required=False
                )
                reply = parsed(turn.text)
            if not problem_of(reply, found):
                return reply, found
        except HTTPException as exc:
            logger.warning("No se pudo corregir una respuesta del chat: %s", error_category(exc))
        if found:
            return {"respuesta": FIXED_WITH_RESULTS, "todo": True}, found
        described = plain_description(tables) if job.action == "files_ready" and tables else FIXED
        return {"respuesta": described}, found

    async def result(self, job, conversation, tables, reply, found, uploaded, pending):
        job.stage = "Guardando los resultados…"
        analyses = []
        for item in found:
            analysis_id, manifest = str(uuid4()), item["manifest"]
            for number, data in enumerate(item["charts"], 1):
                path = chart_path(job.user_id, job.project["id"], job.conversation_id, analysis_id, number)
                await job.store.upload(path, data, "image/png", bucket=BUCKET)
                uploaded.append(path)
            analyses.append(
                {
                    "id": analysis_id,
                    "analysis_type": manifest["tipo"],
                    "title": manifest["titulo"],
                    "manifest": manifest,
                    "code": item["code"],
                }
            )
        content = placed(reply["respuesta"][:17000], found, everything=reply.get("todo", False))
        data = {**conversation.get("stage_data", {}), "goal_change": None, "awaiting_reuse_update": False}
        title, renamed = reply.get("titulo"), {}
        if usable_title(title) and not conversation.get("title_manual"):
            if not usable_title(conversation.get("title")) or data.get("title_provisional"):
                renamed, data["title_provisional"] = {"title": compact_title(title)}, False
        return {
            "stage": "ready" if tables else conversation["current_stage"],
            "content": "\n\n".join([content[:18000], *pending]),
            "message_type": "text",
            "stage_data": data,
            **renamed,
            "analyses": analyses,
            "metadata": {
                "reply_to_request_id": job.request_id,
                "selected_provider": "openai",
                "generation": job.trace,
                # Las tablas y los gráficos van dentro del texto; sin esta marca se muestran al final.
                "inline_results": True,
            },
        }


def placed(text, found, *, everything=False):
    """Marcadores del modelo convertidos en posiciones de los análisis guardados del mensaje.

    Un marcador desconocido o repetido desaparece. Si el texto no coloca ninguna tabla, va al final la principal
    (la primera) de cada análisis; si no coloca ningún gráfico, van todos, porque se hacen a petición.
    `everything` añade todas las tablas y gráficos.
    """
    known = {}
    for position, item in enumerate(found, 1):
        for number in item["numbers"]:
            for kind, name in (("tabla", "tablas"), ("grafico", "graficos")):
                for place in range(1, len(item["manifest"][name]) + 1):
                    known[f"{kind}:{number}.{place}"] = f"{{{{{kind}:{position}.{place}}}}}"
    shown = []

    def resolve(match):
        marker = known.get(normalize(match[1]).replace(" ", ""))
        if marker is None or marker in shown:
            return ""
        shown.append(marker)
        return f"\n\n{marker}\n\n"

    text = MARKER.sub(resolve, text)
    no_table = not any(m.startswith("{{tabla") for m in shown)
    no_chart = not any(m.startswith("{{grafico") for m in shown)

    def forgotten(marker):
        if marker.startswith("{{grafico"):
            return no_chart
        return no_table and marker.endswith(".1}}")

    rest = [m for m in dict.fromkeys(known.values()) if m not in shown and (everything or forgotten(m))]
    return re.sub(r"\n{3,}", "\n\n", "\n\n".join([text.strip(), *rest])).strip()


async def attempted(action):
    """Repite una descarga o una subida que falló. No insiste si falta permiso, pesa demasiado o ya agotó el tiempo."""
    for wait in (*RETRY_WAITS, None):
        try:
            return await action()
        except HTTPException as exc:
            final = exc.status_code in (401, 403, 413) or error_category(exc) in ("container", "timeout")
            if wait is None or final:
                raise
        await asyncio.sleep(wait)


def find_problem(reply, found, saved, sources, stated=()):
    """Motivo para pedir una corrección, o None si todas las cifras del texto constan con su nombre."""
    text = reply.get("respuesta")
    text = MARKER.sub("", text) if isinstance(text, str) else ""
    if not text.strip():
        return "La respuesta llegó vacía o sin el formato pedido. Escríbela de nuevo."
    manifests = [*saved, *(item["manifest"] for item in found)]
    wrong, renamed = unsupported(text, manifests, sources), mislabeled(text, manifests, stated)
    if not wrong and not renamed:
        return None
    logger.info("Respuesta del chat por corregir: %d cifras sin respaldo, %d mal nombradas", len(wrong), len(renamed))
    parts = []
    if wrong:
        parts.append(
            f"Estas cifras no están en los resultados guardados: {'; '.join(wrong[:12])}. Quítalas o usa las "
            "registradas. Si son necesarias y tienes Python, calcúlalas y regístralas."
        )
    if renamed:
        parts.append(
            f"Estas cifras llevan el nombre de otra medida: {'; '.join(renamed[:12])}. Llama a cada una por la medida "
            "que es, o usa la cifra de la medida que nombras."
        )
    return " ".join([*parts, "Reescribe la respuesta completa. No menciones esta corrección."])


def registered_number(name):
    return int(name.rsplit("-", 1)[1].removesuffix(".json"))


def code_for(runs, number):
    """Código que registró un manifiesto; si dependía de ejecuciones previas del turno, las incluye."""
    mark = f"REGISTRADO {number}:"
    for position, (code, logs) in enumerate(runs):
        if mark in logs and "statia.iniciar(" in code:
            return code[:60000]
        if mark in logs:
            return "\n\n".join(c for c, _ in runs[: position + 1])[:60000]
    return "\n\n".join(code for code, _ in runs)[:60000]


def tables_in(code, manifest):
    """Tablas que usa un análisis: las que registró y las que cita su código."""
    return {s["tabla"] for s in manifest["datos"]} | set(re.findall(r"[\"'](T\d+)[\"']", code))


def source_of(table, copy):
    """Archivo original y lectura de una tabla, sin sus datos."""
    file = table["file"]
    return {
        "tabla": table["id"],
        "archivo": file["original_name"],
        "hoja": table.get("shown_sheet"),
        "formato": file["file_type"],
        "original": file["metadata"].get("content_sha256"),
        "bytes": file.get("file_size"),
        "solo_original": not table.get("profile"),
        "fila_encabezado": header_row_for(file["metadata"], table["sheet"]),
        "copia": copy,
    }


def chart_path(user_id, project_id, conversation_id, analysis_id, number):
    return f"{user_id}/{project_id}/{conversation_id}/{analysis_id}-{number}.png"


def visible(manifest):
    """Manifiesto sin las versiones ni las copias: solo las necesita el módulo Notebooks."""
    return {name: value for name, value in manifest.items() if name not in ("entorno", "copias")}


async def analysis_rows(store, filters, **options):
    """Filas de chat_analyses. Sin la migración 012 lo dice con claridad."""
    try:
        return await store.rows("chat_analyses", filters, **options)
    except HTTPException as exc:
        if exc.status_code != 502:
            raise
        raise HTTPException(503, MIGRATION, headers={"X-Statia-Error": "chat_migration"}) from None


async def saved_analyses(store, conversation_id, message_ids=None, limit=200):
    """Análisis guardados de una conversación, del más antiguo al más reciente."""
    filters = {"conversation_id": conversation_id, **({"message_id": message_ids} if message_ids else {})}
    return (await analysis_rows(store, filters, order="created_at.desc,position.desc", limit=limit))[::-1]
