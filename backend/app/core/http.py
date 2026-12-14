import asyncio
import logging
import re
from contextlib import suppress

import psutil
from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class QAMemoryLogs:
    """Mide RSS durante una solicitud de la campaña sin devolverlo al cliente."""

    def __init__(self, app: ASGIApp):
        self.app = app
        self.process = psutil.Process()

    def memory(self, include_children):
        rss = self.process.memory_info().rss
        tree = rss
        if include_children:
            for child in self.process.children(recursive=True):
                with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
                    tree += child.memory_info().rss
        return rss, tree

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        include_children = path.endswith("/exploration")
        if scope.get("method") != "GET" or not (path == "/health" or path.endswith("/files") or include_children):
            await self.app(scope, receive, send)
            return
        marker = Headers(scope=scope).get("x-statia-qa-memory", "")
        if not re.fullmatch(r"[0-9a-f]{32}", marker):
            await self.app(scope, receive, send)
            return
        peak_rss, peak_tree = self.memory(include_children)

        async def sample():
            nonlocal peak_rss, peak_tree
            while True:
                rss, tree = self.memory(include_children)
                peak_rss, peak_tree = max(peak_rss, rss), max(peak_tree, tree)
                await asyncio.sleep(0.05)

        task = asyncio.create_task(sample()) if include_children else None
        try:
            await self.app(scope, receive, send)
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            rss, tree = self.memory(include_children)
            logging.getLogger("uvicorn.error").info(
                "statia_qa_memory id=%s rss_bytes=%d tree_rss_bytes=%d",
                marker,
                max(peak_rss, rss),
                max(peak_tree, tree),
            )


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
