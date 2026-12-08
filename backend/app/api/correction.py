"""«Corregir dataset»: herramienta independiente que no guarda archivos ni resultados."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse

from app.api.chat import project_for
from app.core.auth import CurrentUser
from app.models.correction import CorrectionOrder

router = APIRouter(prefix="/projects/{project_id}/dataset-correction", tags=["Corregir dataset"])


async def job_for(project_id, job_id, user, request):
    await project_for(user, project_id)
    return request.app.state.corrections.get(str(job_id), user.user_id, str(project_id))


@router.get("", summary="Consultar la disponibilidad y la revisión en curso del usuario")
async def availability(project_id: UUID, user: CurrentUser, request: Request, response: Response):
    await project_for(user, project_id)
    response.headers["Cache-Control"] = "no-store"
    return request.app.state.corrections.overview(user.user_id, str(project_id))


@router.post("", status_code=202, summary="Subir un CSV o XLSX y empezar su diagnóstico en segundo plano")
async def start(project_id: UUID, user: CurrentUser, request: Request, file: Annotated[UploadFile, File()]):
    await project_for(user, project_id)
    job = await request.app.state.corrections.start(file, user.user_id, str(project_id))
    return job.view()


@router.get("/{job_id}", summary="Consultar el estado, el diagnóstico y los cambios")
async def state(project_id: UUID, job_id: UUID, user: CurrentUser, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return (await job_for(project_id, job_id, user, request)).view()


@router.post("/{job_id}/retry", status_code=202, summary="Repetir un diagnóstico fallido")
async def retry(project_id: UUID, job_id: UUID, user: CurrentUser, request: Request):
    job = await job_for(project_id, job_id, user, request)
    request.app.state.corrections.diagnose(job)
    return job.view()


@router.post("/{job_id}/corrections", status_code=202, summary="Aplicar solo las correcciones elegidas")
async def correct(project_id: UUID, job_id: UUID, body: CorrectionOrder, user: CurrentUser, request: Request):
    job = await job_for(project_id, job_id, user, request)
    request.app.state.corrections.correct(job, body.selected, body.instruction.strip())
    return job.view()


@router.get("/{job_id}/file", summary="Descargar el archivo corregido y verificado")
async def download(project_id: UUID, job_id: UUID, user: CurrentUser, request: Request):
    job = await job_for(project_id, job_id, user, request)
    if job.status != "corregido":
        raise HTTPException(409, "El archivo corregido todavía no está listo.")
    return FileResponse(job.corrected, filename=job.corrected_name, headers={"Cache-Control": "no-store"})


@router.delete("/{job_id}", status_code=204, summary="Descartar la revisión y sus archivos temporales")
async def discard(project_id: UUID, job_id: UUID, user: CurrentUser, request: Request):
    await request.app.state.corrections.close(await job_for(project_id, job_id, user, request))
