"""Archivos privados de un proyecto o de una conversación en Storage.

Se borran antes que la fila: las políticas RLS de lectura exigen que el proyecto, la conversación
o la ejecución existan y, sin lectura, Storage ya no permite eliminar el objeto con el JWT del usuario.
"""

import logging

from fastapi import HTTPException

from app.services.chat import BUCKET as RESULTS_BUCKET

logger = logging.getLogger(__name__)
BUCKETS = ("project-files", RESULTS_BUCKET)
BATCH = 1000
INCOMPLETE = (
    "No se pudieron borrar todos los archivos del proyecto, así que el proyecto se conserva. "
    "Vuelve a pulsar «Eliminar proyecto» para completar el borrado."
)
INCOMPLETE_CONVERSATION = (
    "No se pudieron borrar todos los archivos de la conversación, así que la conversación se conserva. "
    "Vuelve a eliminarla para completar el borrado."
)


async def object_paths(store, bucket, folder):
    """Rutas de todos los objetos visibles bajo una carpeta; Storage lista un nivel por llamada."""
    paths, offset = [], 0
    while page := await store.list_objects(folder, bucket=bucket, offset=offset, limit=BATCH):
        for entry in page:
            path = f"{folder}/{entry['name']}"
            if entry.get("id") is None:
                paths += await object_paths(store, bucket, path)
            else:
                paths.append(path)
        offset += len(page)
    return paths


async def purge(store, folders, incomplete):
    """Vacía cada ``(bucket, carpeta)`` o falla sin tocar la fila, para que el borrado pueda reintentarse."""
    try:
        for bucket, folder in folders:
            paths = await object_paths(store, bucket, folder)
            for start in range(0, len(paths), BATCH):
                await store.remove_objects(paths[start : start + BATCH], bucket=bucket)
            # Storage responde 200 aunque omita objetos: solo volver a listar lo confirma.
            if paths and await object_paths(store, bucket, folder):
                logger.warning("Quedaron objetos por borrar en el bucket %s.", bucket)
                raise HTTPException(502, incomplete)
    except HTTPException as exc:
        if exc.status_code == 401:
            raise
        raise HTTPException(502, incomplete) from None


async def purge_project(store, user_id, project_id):
    await purge(store, [(bucket, f"{user_id}/{project_id}") for bucket in BUCKETS], INCOMPLETE)


async def purge_conversation(store, user_id, project_id, conversation_id):
    """Gráficos del chat y recursos de las ejecuciones que la cascada eliminará; los datasets se conservan."""
    runs = await store.rows("analysis_runs", {"conversation_id": conversation_id}, select="id")
    names = [conversation_id, *(run["id"] for run in runs)]
    folders = [(RESULTS_BUCKET, f"{user_id}/{project_id}/{name}") for name in names]
    await purge(store, folders, INCOMPLETE_CONVERSATION)
