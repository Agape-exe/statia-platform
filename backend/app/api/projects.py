"""Lo único del ciclo de vida del proyecto que no hace el navegador: vaciar sus archivos privados."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from app.api.chat import project_for
from app.core.auth import CurrentUser
from app.services.project_files import purge_project

router = APIRouter(prefix="/projects/{project_id}", tags=["Proyectos"])
BUSY = "Statia todavía está procesando este proyecto. Espera a que termine antes de eliminarlo."


@router.delete("/files", status_code=204, summary="Eliminar los archivos privados antes de borrar el proyecto")
async def delete_project_files(project_id: UUID, user: CurrentUser, request: Request):
    await project_for(user, project_id)
    # Un turno o una ingesta en curso podría subir un objeto después de la limpieza.
    state = request.app.state
    async with state.file_upload_lock:
        if any(job.project["id"] == str(project_id) for job in state.chat.jobs.values()):
            raise HTTPException(409, BUSY)
        files = {"project_id": str(project_id)}
        if state.ingestions:
            if any(
                file["id"] in state.ingestions for file in await user.store.rows("project_files", files, select="id")
            ):
                raise HTTPException(409, BUSY)
        await purge_project(user.store, user.user_id, str(project_id))
        # Tras confirmar el borrado, ninguna lectura autorizada puede volver a servir el derivado local.
        await user.store.delete("project_files", files)
