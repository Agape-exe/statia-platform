"""Módulo Notebooks: el código que ejecutó el chat, para leerlo y repetirlo fuera. El servidor nunca lo ejecuta."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response

from app.api.chat import conversation_for, project_for, with_workbook
from app.core.auth import CurrentUser
from app.services.chat import BUCKET, analysis_rows, chart_path, visible
from app.services.conversation import linked_files
from app.services.notebooks import build, reviewed

router = APIRouter(prefix="/projects/{project_id}/notebooks", tags=["Notebooks"])
PAGE = 500
PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


async def every(fetch):
    """Todas las filas de una consulta, página a página."""
    found = []
    while True:
        rows = await fetch(limit=PAGE, offset=len(found))
        found += rows
        if len(rows) < PAGE:
            return found


async def saved(user, project_id, conversation_id=None, select="*"):
    filters = {"project_id": str(project_id), **({"conversation_id": str(conversation_id)} if conversation_id else {})}
    return await every(
        lambda **page: analysis_rows(
            user.store, filters, order="created_at.asc,position.asc,id.asc", select=select, **page
        )
    )


async def legacy(user, project_id, conversation_id=None):
    """Análisis del motor anterior: Statia no guardó código Python de ninguno."""
    filters = {"project_id": str(project_id), **({"conversation_id": str(conversation_id)} if conversation_id else {})}
    select = "id,conversation_id,title,created_at"
    return await every(
        lambda **page: user.store.rows("analysis_runs", filters, order="created_at.asc,id.asc", select=select, **page)
    )


@router.get("", summary="Listar las conversaciones con análisis, de la más reciente a la más antigua")
async def list_notebooks(project_id: UUID, user: CurrentUser):
    await project_for(user, project_id)
    chats = await user.store.rows("conversations", {"project_id": str(project_id)}, order="updated_at.desc")
    analyses = await saved(user, project_id, select="id,conversation_id,analysis_type,created_at")
    older = await legacy(user, project_id)
    found = []
    for chat in chats:
        own = [a for a in analyses if a["conversation_id"] == chat["id"]]
        previous = sum(r["conversation_id"] == chat["id"] for r in older)
        if own or previous:
            found.append(
                {
                    "conversation_id": chat["id"],
                    "title": chat["title"],
                    "types": list(dict.fromkeys(a["analysis_type"] for a in own)),
                    "count": len(own),
                    "legacy_count": previous,
                    "last_analysis": own[-1]["created_at"] if own else None,
                }
            )
    return {"items": found}


async def content(project_id, conversation_id, user, request):
    """Conversación, sus análisis con el código y sus archivos, siempre con el acceso de quien pregunta."""
    conversation = await conversation_for(user, project_id, conversation_id)
    analyses = await saved(user, project_id, conversation_id)
    files = await linked_files(user.store, conversation)
    # Los análisis nuevos llevan su propia ficha; solo los antiguos necesitan la estructura actual del libro.
    if any(not a["manifest"].get("copias") for a in analyses):
        files = [await with_workbook(f, request, user) if f["file_role"] == "dataset" else f for f in files]
    return conversation, analyses, files


@router.get("/{conversation_id}", summary="Consultar el código y los resultados guardados de una conversación")
async def get_notebook(
    project_id: UUID, conversation_id: UUID, user: CurrentUser, request: Request, response: Response
):
    conversation, analyses, files = await content(project_id, conversation_id, user, request)
    older = await legacy(user, project_id, conversation_id)
    response.headers.update(PRIVATE)
    items, needed = [], []
    for item in reviewed(analyses, files):
        analysis = item["analisis"]
        needed += [t["archivo"] for t in item["tablas"]] + [f["original_name"] for f in item["instrumentos"]]
        items.append(
            {
                **{k: analysis[k] for k in ("id", "conversation_id", "analysis_type", "title", "created_at", "code")},
                "manifest": visible(analysis["manifest"]),
                "number": item["numero"],
                "status": item["estado"],
                "notes": item["notas"],
                "same_code_as": item["comparte"],
            }
        )
    previous = [{k: r[k] for k in ("id", "title", "created_at")} for r in older]
    return {
        "conversation_id": conversation["id"],
        "title": conversation["title"],
        "items": items,
        "legacy": previous,
        "files": list(dict.fromkeys(needed)),
        "downloadable": any(i["status"] != "no" for i in items),
    }


@router.get("/{conversation_id}/download", summary="Descargar el cuaderno .ipynb de una conversación")
async def download(project_id: UUID, conversation_id: UUID, user: CurrentUser, request: Request):
    conversation, analyses, files = await content(project_id, conversation_id, user, request)
    if not analyses:
        raise HTTPException(404, "Esta conversación no tiene análisis con código Python guardado.")
    charts = {}
    for analysis in analyses:
        for number in range(1, len(analysis["manifest"]["graficos"]) + 1):
            path = chart_path(user.user_id, project_id, conversation["id"], analysis["id"], number)
            data = await user.store.download(path, bucket=BUCKET, max_bytes=4 * 1024 * 1024)
            charts[(analysis["id"], number)] = data
    notebook = build(conversation["title"], analyses, files, charts, request.app.state.settings)
    headers = {**PRIVATE, "Content-Disposition": 'attachment; filename="notebook.ipynb"'}
    return Response(notebook, media_type="application/x-ipynb+json", headers=headers)
