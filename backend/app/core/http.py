import asyncio

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class ResponseDeadline:
    """Acota la espera hasta el primer byte, incluidas las consultas y esperas de cerrojos."""

    def __init__(self, app: ASGIApp, seconds: float):
        self.app = app
        self.seconds = seconds

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        deadline = asyncio.timeout(self.seconds)

        async def send_response(message: Message) -> None:
            if message["type"] == "http.response.start":
                deadline.reschedule(None)
            await send(message)

        try:
            async with deadline:
                await self.app(scope, receive, send_response)
        except TimeoutError:
            if not deadline.expired():
                raise
            response = JSONResponse(
                status_code=504,
                content={"detail": "La operación tardó demasiado. Vuelve a intentarlo en unos momentos."},
                headers={"Cache-Control": "no-store"},
            )
            await response(scope, receive, send)


class HttpsOnly:
    """Redirige HTTP a HTTPS y añade HSTS cuando un proxy (Heroku) indica el protocolo original.

    Sin la cabecera X-Forwarded-Proto (desarrollo local, pruebas) no cambia nada.
    """

    HSTS = "max-age=31536000"

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        forwarded = dict(scope["headers"]).get(b"x-forwarded-proto", b"").decode("latin-1")
        proto = forwarded.split(",")[0].strip().lower()
        if proto == "http":
            target = Request(scope).url.replace(scheme="https")
            await RedirectResponse(str(target), status_code=308)(scope, receive, send)
            return
        if proto != "https":
            await self.app(scope, receive, send)
            return

        async def send_with_hsts(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).setdefault("Strict-Transport-Security", self.HSTS)
            await send(message)

        await self.app(scope, receive, send_with_hsts)
