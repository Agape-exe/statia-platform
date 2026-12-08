"""Terra con Code Interpreter: contenedor temporal, ejecución con streaming y archivos.

Cliente sin estado de conversación, pensado para «Corregir dataset» y para el chat. Los archivos se
suben directamente al contenedor, nunca a la Files API, y las respuestas no se conservan (`store: false`).
"""

import asyncio
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from fastapi import HTTPException

from app.services.openai_provider import (
    MODEL,
    diagnostic,
    http_diagnostic,
    without_balance,
)
from app.services.provider_runtime import record_generation

API = "https://api.openai.com/v1"
DATA = "/mnt/data/"
MEMORY_LIMIT = "1g"
# Sin memoria, la API responde un error genérico después de ejecutar un rato; antes es otro fallo.
MEMORY_SUSPECT_SECONDS = 20


@dataclass
class Execution:
    """Salida de un turno: código ejecutado, consola, texto final y elementos para reenviar el historial."""

    text: str = ""
    code: list[str] = field(default_factory=list)
    # Nombres de las funciones propias que pidió el modelo y pares (código, consola) de cada ejecución.
    calls: list[str] = field(default_factory=list)
    runs: list[tuple[str, str]] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)
    output: list[dict] = field(default_factory=list)
    usage: dict = field(default_factory=dict)


def error_category(exc):
    """Categoría de un diagnóstico de OpenAI («memory», «container», «quota»…) o None."""
    return ((exc.headers or {}).get("X-Statia-Error") or "").removeprefix("openai_") or None


class CodeInterpreter:
    def __init__(self, provider, *, transport=None):
        # Comparte configuración, disponibilidad y presupuesto de solicitudes con el proveedor del chat.
        self.provider, self.settings = provider, provider.settings
        self.transport = transport

    def check_available(self):
        self.provider.check_available()

    def client(self, seconds):
        return httpx.AsyncClient(
            headers={"Authorization": "Bearer " + self.settings.openai_api_key.get_secret_value()},
            timeout=httpx.Timeout(seconds, connect=20),
            follow_redirects=False,
            transport=self.transport or self.provider.transport,
        )

    async def request(self, method, path, *, seconds=60, **options):
        try:
            async with self.client(seconds) as client:
                response = await client.request(method, API + path, **options)
        except httpx.TimeoutException:
            raise diagnostic("timeout", 504) from None
        except httpx.HTTPError:
            raise diagnostic("connectivity") from None
        if response.is_error:
            raise container_diagnostic(response)
        return response

    async def create(self, name="statia"):
        self.check_available()
        body = {"name": name, "memory_limit": MEMORY_LIMIT}
        return (await self.request("POST", "/containers", json=body)).json()["id"]

    async def upload(self, container, name, source):
        """Sube un archivo local (o bytes) y devuelve su ruta real: la API antepone un prefijo al nombre."""
        path = f"/containers/{container}/files"
        if isinstance(source, bytes):
            return (await self.request("POST", path, files={"file": (name, source)})).json()["path"]
        with open(source, "rb") as handle:
            return (await self.request("POST", path, seconds=300, files={"file": (name, handle)})).json()["path"]

    async def files(self, container, name=None):
        """Archivos del contenedor {ruta: id}; con `name` deja de paginar al encontrarlo."""
        files, after = {}, None
        while True:
            params = {"limit": 100, **({"after": after} if after else {})}
            page = (await self.request("GET", f"/containers/{container}/files", params=params)).json()
            files.update({item["path"]: item["id"] for item in page["data"]})
            if (name and DATA + name in files) or not page.get("has_more") or not page["data"]:
                return files
            after = page["data"][-1]["id"]

    async def download(self, container, name, target, max_bytes):
        """Descarga /mnt/data/<name> a disco por bloques. Devuelve False si el archivo no existe."""
        files = await self.files(container, name)
        if DATA + name not in files:
            return False
        size, url = 0, f"{API}/containers/{container}/files/{files[DATA + name]}/content"
        try:
            async with self.client(300) as client, client.stream("GET", url) as response:
                if response.is_error:
                    await response.aread()
                    raise container_diagnostic(response)
                with open(target, "wb") as output:
                    async for chunk in response.aiter_bytes(1024 * 1024):
                        size += len(chunk)
                        if size > max_bytes:
                            raise HTTPException(413, "El archivo generado supera el tamaño permitido.")
                        output.write(chunk)
        except httpx.TimeoutException:
            raise diagnostic("timeout", 504) from None
        except httpx.HTTPError:
            raise diagnostic("connectivity") from None
        return True

    async def read_json(self, container, name, target, max_bytes=32 * 1024 * 1024):
        if not await self.download(container, name, target, max_bytes):
            return None
        try:
            return json.loads(await asyncio.to_thread(Path(target).read_text, encoding="utf-8"))
        except ValueError:
            return None

    async def delete(self, container):
        """Borrado sin fallar: un contenedor abandonado caduca solo a los 20 minutos de inactividad."""
        try:
            await self.request("DELETE", f"/containers/{container}", seconds=20)
        except HTTPException:
            pass

    async def run(
        self, container, instructions, history, *, seconds=600, text_format=None, required=True, functions=()
    ):
        """Un turno con Python. `history` es la lista `input` de Responses API.

        Con `required=False` el modelo decide si ejecuta; sin contenedor solo dispone de `functions`.
        """
        self.check_available()
        self.provider.budget.reserve()
        tools = [{"type": "code_interpreter", "container": container}] if container else list(functions)
        body = {
            "model": MODEL,
            "instructions": instructions,
            "input": history,
            **({"tools": tools, "tool_choice": "required" if required else "auto"} if tools else {}),
            "include": ["code_interpreter_call.outputs", "reasoning.encrypted_content"],
            "reasoning": {"effort": "low"},
            "max_output_tokens": self.settings.openai_max_output_tokens,
            "store": False,
            "stream": True,
            **({"text": {"format": text_format}} if text_format else {}),
        }
        execution, final, started = Execution(), {}, time.monotonic()
        category, request_id = "cancelled", None
        try:
            async with asyncio.timeout(seconds), self.client(seconds) as client:
                async with client.stream("POST", API + "/responses", json=body) as response:
                    request_id = response.headers.get("x-request-id")
                    if response.is_error:
                        await response.aread()
                        raise container_diagnostic(response, time.monotonic() - started)
                    async for event in events(response):
                        if event.get("type") == "response.output_item.done":
                            collect(execution, event["item"])
                        elif event.get("type") in ("response.completed", "response.incomplete", "response.failed"):
                            final = event["response"]
                            break
                        elif event.get("type") == "error":
                            final = {"status": "failed", "error": event.get("error") or event}
                            break
            if final.get("status") == "failed":
                raise failure(final.get("error") or {}, time.monotonic() - started)
            if final.get("status") != "completed":
                raise diagnostic("incomplete")
            raw = final.get("usage") or {}
            execution.usage = {
                "input_tokens": raw.get("input_tokens"),
                "output_tokens": raw.get("output_tokens"),
                "cached_input_tokens": (raw.get("input_tokens_details") or {}).get("cached_tokens"),
            }
            category = "completed"
            return execution
        except (TimeoutError, httpx.TimeoutException):
            category = "timeout"
            raise diagnostic(category, 504) from None
        except httpx.HTTPError:
            category = "connectivity"
            raise diagnostic(category) from None
        except (ValueError, KeyError, TypeError, AttributeError):
            category = "invalid_response"
            raise diagnostic(category) from None
        except HTTPException as exc:
            category = error_category(exc) or "provider"
            raise
        finally:
            record_generation(
                "openai",
                MODEL,
                category=category,
                usage=execution.usage,
                request_id=request_id,
                response_id=final.get("id"),
                response_model=final.get("model"),
            )


async def events(response):
    """Eventos SSE de Responses API: cada uno es una línea `data:` con un objeto JSON."""
    async for line in response.aiter_lines():
        if line.startswith("data:") and line[5:].strip() != "[DONE]":
            yield json.loads(line[5:])


def collect(execution, item):
    execution.output.append(item)
    if item["type"] == "code_interpreter_call":
        logs = [part["logs"] for part in item.get("outputs") or [] if part.get("type") == "logs"]
        execution.code.append(item.get("code") or "")
        execution.logs += logs
        execution.runs.append((item.get("code") or "", "\n".join(logs)))
    elif item["type"] == "function_call":
        execution.calls.append(item["name"])
    elif item["type"] == "message":
        if any(part["type"] == "refusal" for part in item["content"]):
            raise diagnostic("refusal")
        # Entre ejecuciones puede haber mensajes intermedios: la respuesta es el último.
        execution.text = "".join(part.get("text", "") for part in item["content"])


def container_diagnostic(response, elapsed=0.0):
    """Diagnóstico común más los dos casos propios del contenedor: caducado y sin memoria."""
    status = response.status_code
    if status == 404 and "/containers" in response.request.url.path:
        return diagnostic("container", 410, status)
    try:
        error = response.json().get("error") or {}
    except (ValueError, AttributeError):
        error = {}
    if status in (400, 404) and is_container_error(error):
        return diagnostic("container", 410, status)
    if status == 400 and elapsed >= MEMORY_SUSPECT_SECONDS:
        return diagnostic("memory", 413, status)
    return http_diagnostic(response)


def is_container_error(error):
    # El mensaje solo se clasifica; nunca se muestra ni se registra.
    message = str(error.get("message") or "").lower()
    return "container" in message and ("not found" in message or "expired" in message)


def failure(error, elapsed):
    """Fallo informado dentro del streaming, cuando la respuesta HTTP ya era 200."""
    if is_container_error(error):
        return diagnostic("container", 410)
    if without_balance(error):
        return diagnostic("balance", 503)
    if "rate_limit" in str(error.get("code")) or "quota" in str(error.get("code")):
        return diagnostic("quota", 429)
    if elapsed >= MEMORY_SUSPECT_SECONDS:
        return diagnostic("memory", 413)
    return diagnostic("provider")
