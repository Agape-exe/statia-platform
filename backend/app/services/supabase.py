import hashlib
import logging
import os
from contextlib import contextmanager
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.core.config import Settings

logger = logging.getLogger(__name__)
PRIVATE_OBJECT = "private, no-store, max-age=0"
REVALIDATE = {"Cache-Control": "no-cache, no-store"}


@contextmanager
def transport_errors(path):
    service = "el almacenamiento de archivos" if path.startswith("/storage/") else "el servicio de datos"
    try:
        yield
    except httpx.TimeoutException:
        raise HTTPException(504, f"{service.capitalize()} tardó demasiado en responder. Recarga la página y, si falta algo, inténtalo de nuevo.") from None
    except httpx.TransportError:
        raise HTTPException(502, f"Se interrumpió la conexión con {service}. Recarga la página y, si falta algo, inténtalo de nuevo.") from None


class SupabaseStore:
    """REST y Storage siempre con el JWT del usuario: RLS sigue siendo la barrera."""

    def __init__(self, settings: Settings, token: str):
        self.settings, self.token = settings, token
        self.client = httpx.AsyncClient(
            base_url=settings.supabase_url.rstrip("/"), timeout=25,
            headers={"apikey": settings.supabase_publishable_key, "Authorization": f"Bearer {token}"},
        )

    async def close(self):
        await self.client.aclose()

    def fork(self):
        """Cliente independiente con el mismo JWT, para tareas que sobreviven a la petición."""
        return SupabaseStore(self.settings, self.token)

    def renew(self, token):
        """Sesión renovada por el navegador mientras una tarea larga sigue en marcha."""
        self.token = token
        self.client.headers["Authorization"] = f"Bearer {token}"

    async def request(self, method, path, **kwargs):
        with transport_errors(path):
            response = await self.client.request(method, path, **kwargs)
        if response.status_code in (401, 403):
            raise HTTPException(401 if response.status_code == 401 else 403,
                                "Tu sesión venció. Vuelve a iniciar sesión." if response.status_code == 401 else "No tienes permiso para esta operación.")
        if response.is_error and path.startswith("/storage/"):
            storage_error(response)
        if response.is_error:
            code = response.json().get("code", "") if "application/json" in response.headers.get("content-type", "") else ""
            if code in ("23505", "23503", "23514", "P0001"):
                raise HTTPException(409, "La operación entró en conflicto. Recarga la conversación y vuelve a intentarlo.")
            logger.warning("Supabase respondió %s (código %s) en %s.", response.status_code, code or "sin código", path)
            raise HTTPException(502, "No se pudo completar la operación. Inténtalo de nuevo; si continúa, avisa a quien administra Statia.")
        return response

    async def user(self):
        return (await self.request("GET", "/auth/v1/user")).json()

    async def rows(self, table, filters=None, *, order=None, limit=None, offset=None, select='*'):
        params = {k: f"in.({','.join(v)})" if isinstance(v, list) else f"{v[0]}.{v[1]}" if isinstance(v, tuple) else f"eq.{v}"
                  for k, v in (filters or {}).items()}
        params["select"] = select
        if order:
            params["order"] = order
        if limit:
            params["limit"] = str(limit)
        if offset:
            params['offset'] = str(offset)
        return (await self.request("GET", f"/rest/v1/{table}", params=params)).json()

    async def one(self, table, filters):
        rows = await self.rows(table, filters, limit=1)
        if not rows:
            raise HTTPException(404, "El recurso no existe o no tienes acceso.")
        return rows[0]

    async def insert(self, table, data):
        return (await self.request("POST", f"/rest/v1/{table}", json=data, headers={"Prefer": "return=representation"})).json()

    async def update(self, table, filters, data):
        # Una tupla (operador, valor) permite actualizaciones condicionales, p. ej. ("is", "null").
        params = {k: f"{v[0]}.{v[1]}" if isinstance(v, tuple) else f"eq.{v}" for k, v in filters.items()}
        return (await self.request("PATCH", f"/rest/v1/{table}", params=params,
                                   json=data, headers={"Prefer": "return=representation"})).json()

    async def delete(self, table, filters):
        await self.request("DELETE", f"/rest/v1/{table}", params={k: f"eq.{v}" for k, v in filters.items()})

    async def rpc(self, name, data):
        response = await self.request("POST", f"/rest/v1/rpc/{name}", json=data)
        return response.json() if response.content else None

    async def upload(self, path, data, mime, *, bucket='project-files'):
        await self.request("POST", f"/storage/v1/object/{bucket}/{quote(path, safe='/')}",
                           content=data, headers={"Content-Type": mime, "x-upsert": "false", "Cache-Control": PRIVATE_OBJECT})

    async def upload_file(self, path, source, mime, *, bucket='project-files'):
        """Sube un archivo local por bloques, sin cargarlo completo en memoria."""
        size = os.path.getsize(source)

        async def chunks():
            with open(source, 'rb') as handle:
                while chunk := handle.read(1024 * 1024):
                    yield chunk

        await self.request("POST", f"/storage/v1/object/{bucket}/{quote(path, safe='/')}", content=chunks(),
                           headers={"Content-Type": mime, "Content-Length": str(size), "x-upsert": "false",
                                    "Cache-Control": PRIVATE_OBJECT},
                           timeout=httpx.Timeout(25, write=300))

    async def download_to(self, path, target, *, bucket='project-files', max_bytes):
        """Descarga por bloques a disco con SHA-256; devuelve (bytes, huella)."""
        url = f"/storage/v1/object/authenticated/{bucket}/{quote(path, safe='/')}"
        digest, size = hashlib.sha256(), 0
        with transport_errors(url):
            async with self.client.stream('GET', url, headers=REVALIDATE, timeout=httpx.Timeout(25, read=120)) as response:
                if response.is_error:
                    raise HTTPException(response.status_code if response.status_code in (401, 403) else 422,
                                        'El archivo privado no está disponible. Revisa tu acceso y su existencia en Storage.')
                with open(target, 'wb') as output:
                    async for chunk in response.aiter_bytes(1024 * 1024):
                        size += len(chunk)
                        if size > max_bytes:
                            raise HTTPException(413, 'El archivo supera el límite de descarga permitido.')
                        digest.update(chunk)
                        output.write(chunk)
        return size, digest.hexdigest()

    async def remove_object(self, path, *, bucket='project-files'):
        await self.request("DELETE", f"/storage/v1/object/{bucket}", json={"prefixes": [path]})

    async def remove_objects(self, paths, *, bucket='project-files'):
        await self.request("DELETE", f"/storage/v1/object/{bucket}", json={"prefixes": paths})

    async def list_objects(self, folder, *, bucket='project-files', limit=1000, offset=0):
        """Un nivel de la carpeta; las subcarpetas llegan sin ``id``."""
        body = {"prefix": folder, "limit": limit, "offset": offset, "sortBy": {"column": "name", "order": "asc"}}
        return (await self.request("POST", f"/storage/v1/object/list/{bucket}", json=body)).json()

    async def download(self, path, *, bucket='project-files', max_bytes=None):
        url = f"/storage/v1/object/authenticated/{bucket}/{quote(path, safe='/')}"
        if max_bytes is None:
            return (await self.request("GET", url, headers=REVALIDATE)).content
        with transport_errors(url):
            async with self.client.stream('GET', url, headers=REVALIDATE) as response:
                if response.is_error:
                    raise HTTPException(response.status_code if response.status_code in (401, 403) else 422,
                                        'El archivo privado no está disponible. Revisa tu acceso y su existencia en Storage.')
                output = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(output) + len(chunk) > max_bytes:
                        raise HTTPException(413, 'El archivo supera el límite de descarga para esta ejecución.')
                    output.extend(chunk)
                return bytes(output)


def storage_error(response):
    """Errores de Storage con causa accionable: tamaño del plan o tipo no admitido por el bucket."""
    try:
        body = response.json()
    except ValueError:
        body = {}
    status = str(body.get("statusCode") or response.status_code)
    text = f"{body.get('error', '')} {body.get('message', '')}".lower()
    if status == "404" or body.get("code") == "NoSuchKey":
        raise HTTPException(404, "El archivo privado no está disponible. Revisa tu acceso y su existencia en Storage.")
    if status == "413" or response.status_code == 413 or "too large" in text or "maximum allowed size" in text:
        raise HTTPException(413, "El almacenamiento rechazó el archivo por su tamaño: el espacio de archivos del proyecto "
                                 "admite todavía un máximo menor. Sube un archivo más pequeño o pide a quien administra "
                                 "la instalación que aplique la migración 202612040011_derived_tables.sql.",
                            headers={"X-Statia-Error": "storage_size"})
    if status == "415" or "mime" in text:
        # Falta aplicar 202612040011_derived_tables.sql (Parquet) o 202612080013_file_formats.sql (TSV, XLS, SAV y DTA).
        raise HTTPException(502, "El almacenamiento todavía no admite este tipo de archivo. Avisa a quien administra Statia.",
                            headers={"X-Statia-Error": "storage_mime"})
