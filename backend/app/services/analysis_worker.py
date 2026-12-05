"""Un proceso numérico por API, cancelable de verdad y sin persistencia local."""

import asyncio
import json
import os
import sys
import threading

import psutil
from fastapi import HTTPException


def kill_process_tree(pid):
    """Incluye el intérprete hijo del lanzador de venv en Windows."""
    try:
        root = psutil.Process(pid)
        root.suspend()
        children = root.children(recursive=True)
        for child in reversed(children):
            try:
                child.kill()
            except psutil.NoSuchProcess:
                pass
        root.kill()
    except psutil.NoSuchProcess:
        pass


# Barrera conjunta (API + hijo) para no agotar los 512 MB de Render Free.
COMBINED_MEMORY_MB = 450

ANALYSIS_MESSAGES = {
    "memory": "El análisis supera el límite de memoria. Reduce filas, columnas o componentes.",
    "timeout": "El cálculo superó los 45 segundos y se detuvo. Reduce el trabajo y vuelve a intentar.",
    "failed": "La ejecución no pudo finalizar dentro de sus límites.",
}


async def run_calculation(
    job,
    *,
    timeout=45,
    memory_mb=320,
    module="app.services.statistics.worker",
    messages=None,
    on_tick=None,
    output_limit=24 * 1024 * 1024,
):
    """Proceso hijo acotado. on_tick (asíncrono) se llama cada ~5 s mientras calcula."""
    options = {
        "module": module,
        "messages": {**ANALYSIS_MESSAGES, **(messages or {})},
        "on_tick": on_tick,
        "output_limit": output_limit,
    }
    if sys.platform == "win32" and isinstance(asyncio.get_running_loop(), asyncio.SelectorEventLoop):
        # Uvicorn con --reload usa Selector en Windows, sin transporte para pipes.
        stopped = threading.Event()
        if on_tick is not None:
            main = asyncio.get_running_loop()

            async def tick_in_main():
                await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(on_tick(), main))

            options["on_tick"] = tick_in_main

        def run_with_pipes():
            with asyncio.Runner(loop_factory=asyncio.ProactorEventLoop) as runner:
                return runner.run(_run(job, timeout, memory_mb, stopped, **options))

        task = asyncio.create_task(asyncio.to_thread(run_with_pipes))
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            stopped.set()
            await asyncio.gather(task, return_exceptions=True)
            raise
    return await _run(job, timeout, memory_mb, **options)


async def _run(job, timeout, memory_mb, stopped=None, *, module, messages, on_tick, output_limit):
    payload = json.dumps(job, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(payload) > 32 * 1024 * 1024:
        raise HTTPException(413, "Los originales exceden el límite de ejecución conjunta de 20 MB.")
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        module,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={
            **os.environ,
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "MPLBACKEND": "Agg",
        },
    )
    communication = asyncio.create_task(process.communicate(payload))
    loop = asyncio.get_running_loop()
    next_tick = loop.time() + 5
    try:
        async with asyncio.timeout(timeout):
            while not communication.done():
                if on_tick is not None and loop.time() >= next_tick:
                    next_tick = loop.time() + 5
                    await on_tick()
                if stopped is not None and stopped.is_set():
                    raise asyncio.CancelledError
                try:
                    child = psutil.Process(process.pid)
                    rss = child.memory_info().rss + sum(p.memory_info().rss for p in child.children(recursive=True))
                    total_rss = rss + psutil.Process().memory_info().rss
                    if rss > memory_mb * 1024 * 1024 or total_rss > COMBINED_MEMORY_MB * 1024 * 1024:
                        raise HTTPException(413, messages["memory"])
                except psutil.NoSuchProcess:
                    pass
                await asyncio.wait({communication}, timeout=0.1)
            stdout, _ = await communication
        if process.returncode or len(stdout) > output_limit:
            raise HTTPException(422, messages["failed"])
        output = json.loads(stdout)
        if output.get("error"):
            raise HTTPException(output.get("status", 422), output["error"])
        return output
    except TimeoutError:
        raise HTTPException(504, messages["timeout"]) from None
    finally:
        if process.returncode is None:
            kill_process_tree(process.pid)
            await process.wait()
        if not communication.done():
            communication.cancel()
        await asyncio.gather(communication, return_exceptions=True)
