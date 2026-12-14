import asyncio
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.analysis import router as analysis_router
from app.api.chat import router as chat_router
from app.api.chat_results import router as chat_results_router
from app.api.chat_turns import router as chat_turns_router
from app.api.correction import router as correction_router
from app.api.health import router
from app.api.notebooks import router as notebooks_router
from app.api.projects import router as projects_router
from app.api.research_context import router as context_router
from app.core.config import Settings
from app.core.http import HttpsOnly, QAMemoryLogs, ResponseDeadline
from app.services.chat import Chat
from app.services.code_interpreter import CodeInterpreter
from app.services.correction import Corrections
from app.services.gemini import GeminiProvider
from app.services.openai_provider import OpenAIProvider
from app.services.row_pages import RowPages


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(
        title="Statia Platform API",
        version="0.3.0",
        openapi_url="/openapi.json" if settings.api_docs_enabled else None,
    )
    app.state.settings = settings
    app.state.provider = GeminiProvider(settings)
    app.state.openai_provider = OpenAIProvider(settings)
    app.state.file_upload_lock = asyncio.Lock()
    app.state.analysis_lock = asyncio.Semaphore(1)
    app.state.profile_lock = app.state.analysis_lock
    app.state.row_pages = RowPages()
    app.state.code_interpreter = CodeInterpreter(app.state.openai_provider)
    # Revisiones temporales de «Corregir dataset»: nada se guarda en Supabase.
    app.state.corrections = Corrections(app.state)
    # Turnos del chat y contenedores vivos de este proceso (un worker).
    app.state.chat = Chat(app.state)
    # Ingestas en segundo plano de este proceso (un worker; sin cola durable).
    app.state.ingestions = {}
    # Ejecuciones cuya explicación se está redactando en este proceso (un worker).
    app.state.narrating = set()

    @app.middleware("http")
    async def upload_size(request: Request, call_next):
        # Rechazar antes de leer el cuerpo: la subida no debe ocupar disco más allá del límite.
        path = request.url.path
        is_upload = path.endswith("/dataset-correction") or (path.endswith("/files") and "/conversations/" in path)
        if request.method == "POST" and is_upload:
            from app.services.derivation import size_error

            length = request.headers.get("content-length")
            if length is None or not length.isdigit():
                return JSONResponse(
                    status_code=411, content={"detail": "La subida debe indicar su tamaño (Content-Length)."}
                )
            if int(length) > settings.max_file_bytes + 1024 * 1024:
                return JSONResponse(status_code=413, content={"detail": size_error(settings).detail})
        return await call_next(request)

    if settings.http_response_timeout_seconds:
        app.add_middleware(ResponseDeadline, seconds=settings.http_response_timeout_seconds)
    if settings.qa_memory_logs:
        app.add_middleware(QAMemoryLogs)
    # CORS queda por fuera para añadir sus cabeceras también en respuestas de error.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=[
            "Content-Disposition",
            "X-Statia-Error",
            "X-Gemini-Status",
            "X-OpenAI-Status",
            "X-Statia-Validation",
            "Retry-After",
        ],
    )
    # Más externo que CORS: HTTP nunca se atiende y todas las respuestas HTTPS llevan HSTS.
    app.add_middleware(HttpsOnly)
    app.include_router(router)
    app.include_router(projects_router)
    app.include_router(chat_router)
    app.include_router(chat_turns_router)
    app.include_router(chat_results_router)
    app.include_router(notebooks_router)
    app.include_router(analysis_router)
    app.include_router(context_router)
    app.include_router(correction_router)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logging.getLogger(__name__).exception("Error inesperado en %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Ocurrió un error interno."})

    return app


app = create_app()
