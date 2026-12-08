"""Turnos del chat con Terra: inicio en segundo plano, consulta de estado y gráficos guardados."""

import asyncio
import logging
from types import SimpleNamespace
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Path, Request, Response
from fastapi.responses import JSONResponse

from app.api.chat import (
    auto_select_sheet,
    conversation_for,
    project_for,
    ready_files,
    with_workbook,
    workbook_command,
)
from app.core.auth import CurrentUser, Identity
from app.services.chat import (
    BUCKET,
    SETUP,
    Job,
    chart_path,
    check_available,
    interpreted,
    saved_analyses,
    setup_result,
)
from app.services.conversation import ACTION_LABELS, linked_files
from app.services.ingestion import status
from app.services.openai_provider import MODEL
from app.services.providers import require_rollback_safety

router = APIRouter(prefix="/projects/{project_id}/conversations/{conversation_id}", tags=["Asistente"])
ACTIONS = ("message", "files_ready", *SETUP)
INACTIVE = "Los planes anteriores se conservan como historial. Pide el análisis en un mensaje y Statia lo ejecuta."


def require_legacy(request):
    """El motor de planes y Gemini quedan como registro histórico: se consultan, no se usan."""
    if not request.app.state.settings.legacy_chat:
        raise HTTPException(410, INACTIVE)


async def start_turn(project_id, conversation, body, user, request):
    """Guarda el mensaje y responde enseguida; el navegador consulta después el estado."""
    chat, settings, registry = request.app.state.chat, request.app.state.settings, request.app.state.ingestions
    if body.action not in ACTIONS:
        raise HTTPException(410, INACTIVE)
    conversation_id, request_id = conversation["id"], str(body.request_id)
    running = chat.jobs.get(conversation_id)
    if running and running.request_id == request_id:
        return JSONResponse({"status": "processing"}, 202)
    files = await linked_files(user.store, conversation)
    processing = [
        f for f in files if f["file_role"] == "dataset" and status(f, registry) in ("pendiente", "procesando")
    ]
    if processing:
        name = processing[0]["original_name"]
        raise HTTPException(409, f"Todavía se está procesando «{name}». Espera a que termine para continuar.")
    action = interpreted(conversation, body)
    if action not in SETUP:
        check_available(request.app.state)
    await require_rollback_safety(user.store, "openai")
    await saved_analyses(user.store, conversation_id, limit=1)  # Sin la migración 012 se informa antes de empezar.
    selected = conversation.get("assistant_provider", "gemini")
    if selected != "openai":
        change = {"p_conversation": conversation_id, "p_provider": "openai", "p_expected": selected}
        await user.store.rpc("select_conversation_provider", change)
    payload = body.model_dump(mode="json", exclude={"request_id"}, exclude_none=True)
    payload["display"] = body.content or ACTION_LABELS[body.action]
    params = {"p_conversation": conversation_id, "p_request": request_id}
    started = await user.store.rpc(
        "begin_provider_chat_turn", {**params, "p_payload": payload, "p_provider": "openai", "p_model": MODEL}
    )
    if started == "completed":
        return {"status": "completed", "replayed": True}
    if started != "started":
        busy = "Ya hay una respuesta en curso. Espera a que termine."
        raise HTTPException(
            409, busy if started == "busy" else "Ese reintento ya no es válido. Envía un mensaje nuevo."
        )
    try:
        if action in SETUP:
            ready = ready_files(files, registry)
            result = await setup_result(user.store, conversation, body, action, ready, settings)
            await user.store.rpc("finish_chat_turn", {**params, "p_result": result})
            return {"status": "completed", "replayed": False}
        project = await project_for(user, project_id)
        store = user.store.fork()
        chat.launch(Job(user.user_id, project, conversation_id, body, action, store, loader(request.app)))
    except BaseException:
        try:
            await asyncio.shield(user.store.rpc("fail_chat_turn", params))
        except Exception:
            logging.getLogger(__name__).warning("No se pudo liberar el turno; expirará su concesión.")
        raise
    return JSONResponse({"status": "processing"}, 202)


def loader(app):
    """Lectura de la conversación y sus archivos dentro del turno, con el cliente propio de la tarea."""
    request = SimpleNamespace(app=app)

    async def load(job):
        user, project_id = Identity(job.user_id, job.store), job.project["id"]
        conversation = await conversation_for(user, project_id, job.conversation_id)
        files = []
        for file in ready_files(await linked_files(job.store, conversation), app.state.ingestions):
            file = await with_workbook(file, request, user)
            files.append(await auto_select_sheet(file, request, user, project_id))
        return conversation, files, await workbook_command(conversation, job.turn, files, request, user, project_id)

    return load


@router.get("/turns/{request_id}", summary="Consultar el estado de una respuesta en curso")
async def turn_status(
    project_id: UUID, conversation_id: UUID, request_id: UUID, user: CurrentUser, request: Request, response: Response
):
    conversation = await conversation_for(user, project_id, conversation_id)
    response.headers["Cache-Control"] = "no-store"
    return await request.app.state.chat.status(user.store, user.user_id, conversation, str(request_id))


@router.get("/analyses/{analysis_id}/charts/{number}", summary="Descargar un gráfico guardado")
async def chart(
    project_id: UUID,
    conversation_id: UUID,
    analysis_id: UUID,
    number: Annotated[int, Path(ge=1, le=20)],
    user: CurrentUser,
):
    await project_for(user, project_id)
    filters = {"id": str(analysis_id), "conversation_id": str(conversation_id), "project_id": str(project_id)}
    analysis = await user.store.one("chat_analyses", filters)
    if number > len(analysis["manifest"]["graficos"]):
        raise HTTPException(404, "El gráfico no existe.")
    path = chart_path(user.user_id, project_id, conversation_id, analysis_id, number)
    data = await user.store.download(path, bucket=BUCKET, max_bytes=4 * 1024 * 1024)
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    return Response(data, media_type="image/png", headers=headers)
