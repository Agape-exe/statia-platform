import logging
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.services.supabase import SupabaseStore

logger = logging.getLogger(__name__)
bearer = HTTPBearer(auto_error=False)


@dataclass
class Identity:
    user_id: str
    store: SupabaseStore


async def authenticated(request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Inicia sesión para utilizar el asistente.")
    settings = request.app.state.settings
    if not settings.supabase_url or not settings.supabase_publishable_key:
        logger.error("Falta configurar Supabase en el backend.")
        raise HTTPException(503, "Statia no está disponible por un problema de configuración. Avisa a quien administra Statia.")
    store = SupabaseStore(settings, credentials.credentials)
    try:
        try:
            user = await store.user()
        except HTTPException as exc:
            if exc.status_code in (401, 403):
                raise HTTPException(401, "Tu sesión venció. Vuelve a iniciar sesión.") from None
            raise
        yield Identity(user["id"], store)
    except httpx.HTTPError:
        raise HTTPException(503, "No se pudo conectar con el servicio de Statia. Inténtalo de nuevo.") from None
    finally:
        await store.close()


CurrentUser = Annotated[Identity, Depends(authenticated)]
