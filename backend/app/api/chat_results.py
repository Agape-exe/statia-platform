"""Módulo Resultados: análisis guardados por el chat, con su descarga en ZIP. El código nunca se devuelve."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response

from app.api.chat import conversation_for, project_for
from app.core.auth import CurrentUser
from app.services.chat import BUCKET, analysis_rows, chart_path, visible
from app.services.chat_exports import build_zip
from app.services.chat_functions import TYPES

router = APIRouter(prefix="/projects/{project_id}/chat-analyses", tags=["Resultados"])
# El listado no trae las tablas: se piden al abrir cada resultado.
LISTED = (
    "id,conversation_id,analysis_type,title,created_at,"
    "datos:manifest->datos,filtros:manifest->filtros,n_usado:manifest->n_usado,n_excluido:manifest->n_excluido"
)
DETAIL = "id,conversation_id,analysis_type,title,created_at,manifest"


@router.get("", summary="Listar los análisis del chat, del más reciente al más antiguo")
async def list_analyses(
    project_id: UUID,
    user: CurrentUser,
    analysis_type: Literal[TYPES] | None = None,
    conversation_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    await project_for(user, project_id)
    filters = {"project_id": str(project_id)}
    if analysis_type:
        filters["analysis_type"] = analysis_type
    if conversation_id:
        filters["conversation_id"] = str(conversation_id)
    order = "created_at.desc,position.desc,id.desc"
    # Una fila de más indica si quedan resultados.
    rows = await analysis_rows(user.store, filters, order=order, limit=limit + 1, offset=offset, select=LISTED)
    return {"items": rows[:limit], "has_more": len(rows) > limit}


async def analysis_for(user, project_id, analysis_id):
    await project_for(user, project_id)
    filters = {"id": str(analysis_id), "project_id": str(project_id)}
    rows = await analysis_rows(user.store, filters, limit=1, select=DETAIL)
    if not rows:
        raise HTTPException(404, "El resultado no existe o no tienes acceso.")
    return {name: rows[0][name] for name in DETAIL.split(",")} | {"manifest": visible(rows[0]["manifest"])}


@router.get("/{analysis_id}", summary="Consultar un análisis con sus tablas")
async def get_analysis(project_id: UUID, analysis_id: UUID, user: CurrentUser):
    return await analysis_for(user, project_id, analysis_id)


@router.get("/{analysis_id}/download", summary="Descargar un ZIP con tablas, gráficos y resumen")
async def download(project_id: UUID, analysis_id: UUID, user: CurrentUser):
    analysis = await analysis_for(user, project_id, analysis_id)
    conversation = await conversation_for(user, project_id, analysis["conversation_id"])
    charts = []
    for number in range(1, len(analysis["manifest"]["graficos"]) + 1):
        path = chart_path(user.user_id, project_id, conversation["id"], analysis_id, number)
        charts.append(await user.store.download(path, bucket=BUCKET, max_bytes=4 * 1024 * 1024))
    headers = {
        "Content-Disposition": 'attachment; filename="resultado.zip"',
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    }
    return Response(build_zip(analysis, conversation["title"], charts), media_type="application/zip", headers=headers)
