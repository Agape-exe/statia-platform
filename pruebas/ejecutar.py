"""Ejecuta las comprobaciones aisladas o inicia el grupo de pruebas en el navegador."""

import argparse
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tempfile import TemporaryDirectory

import psutil
from registro import MATRIZ, RAIZ, REPO, carpeta, generar, guardar, redactar

BACKEND = REPO / "backend"
PYTHON = sys.executable
DEPENDENCIAS = BACKEND / ".venv" / "taller-deps"
ENV_AISLADO = {
    **os.environ,
    "PYTHONIOENCODING": "utf-8",
    "PYTHONPATH": os.pathsep.join((str(DEPENDENCIAS), str(BACKEND), str(BACKEND / "tests"))),
    "SUPABASE_URL": "",
    "SUPABASE_PUBLISHABLE_KEY": "",
    "OPENAI_API_KEY": "",
    "OPENAI_TERRA_ENABLED": "false",
    "GEMINI_API_KEY": "",
    "LEGACY_CHAT": "true",
}
VIVOS = {"1", "1.1", "1.2", "1.3", "1.4", "1.5", "2.1", "2.3", "2.4",
         "3.4", "4", "4.1", "4.2", "4.4", "5", "5.1", "5.2", "5.3", "5.4", "5.5"}


def comando(args, cwd=BACKEND, env=ENV_AISLADO, timeout=300):
    with subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, encoding="utf-8", errors="replace") as proceso:
        try:
            salida, _ = proceso.communicate(timeout=timeout)
            return proceso.returncode, redactar(salida)
        except subprocess.TimeoutExpired:
            # En Windows el lanzador del entorno virtual tiene un Python hijo.
            # Terminar el árbol propio evita que sobreviva con el pipe abierto.
            try:
                hijos = psutil.Process(proceso.pid).children(recursive=True)
            except psutil.NoSuchProcess:
                hijos = []
            for hijo in reversed(hijos):
                try:
                    hijo.kill()
                except psutil.NoSuchProcess:
                    continue
            proceso.kill()
            salida, _ = proceso.communicate(timeout=15)
            return 124, redactar(salida) + f"\nTiempo agotado a los {timeout} s.\n"


def evidencia_comando(caso, args, cwd, detalle, timeout=300):
    estado, salida = comando(args, cwd, timeout=timeout)
    (carpeta(caso) / "consola.txt").write_text(salida.rstrip() + "\n", encoding="utf-8")
    resumen = [linea.strip() for linea in salida.splitlines()
               if re.search(r"\b(passed|failed|WARNING|error|ERROR|✗)\b|^\s*ℹ (tests|pass|fail)", linea)]
    descripcion = detalle + (f" {' · '.join(resumen[-6:])}" if resumen else "")
    omitidas = re.findall(r"(\d+) skipped", salida)
    if estado:
        calidad = "OBSERVADO"
    elif omitidas and int(omitidas[-1]):
        calidad = "OBSERVADO" if re.search(r"\d+ passed", salida) else "NO EJECUTADO"
        descripcion += f" Casos omitidos: {omitidas[-1]}."
    else:
        calidad = "PASE"
    guardar(caso, calidad, descripcion, ["consola.txt"])


def backend(reanudar=False):
    rutas = [f"tests/{p.name}" for p in sorted((BACKEND / "tests").glob("test_*.py"))]
    archivo = carpeta("3") / "consola.txt"
    anteriores = archivo.read_text(encoding="utf-8") if reanudar and archivo.exists() else ""
    bloques = re.findall(
        r"\$ python -m pytest -q (tests/\S+\.py)\n(.*?)\nSalida (\d+)\n", anteriores, flags=re.DOTALL,
    )
    resultados = {ruta: (int(codigo), salida) for ruta, salida, codigo in bloques if int(codigo) != 124}
    pendientes = [ruta for ruta in rutas if ruta not in resultados]
    with archivo.open("w", encoding="utf-8") as log, ThreadPoolExecutor(max_workers=3) as grupo:
        def imprimir(ruta, codigo, resultado):
            log.write(f"\n$ python -m pytest -q {ruta}\n{resultado.rstrip()}\nSalida {codigo}\n")
            log.flush()
            print(f"{ruta} · salida {codigo}", flush=True)
        for ruta, (codigo, resultado) in resultados.items():
            imprimir(ruta, codigo, resultado)
        tareas = {grupo.submit(comando, [PYTHON, "-m", "pytest", "-q", ruta], timeout=480): ruta for ruta in pendientes}
        for tarea in as_completed(tareas):
            ruta = tareas[tarea]
            resultados[ruta] = codigo, resultado = tarea.result()
            imprimir(ruta, codigo, resultado)
    aprobadas = sum(int(c[-1]) for _, texto in resultados.values() if (c := re.findall(r"(\d+) passed", texto)))
    fallidas = [Path(ruta).name for ruta, (codigo, _) in resultados.items() if codigo]
    detalle = f"{len(rutas)} módulos de pytest ejecutados en procesos separados, {aprobadas} pruebas aprobadas."
    if fallidas:
        detalle += f" Salida fallida en {len(fallidas)} módulos: {', '.join(fallidas)}."
    repeticiones = ["repeticiones.txt"] if (carpeta("3") / "repeticiones.txt").exists() else []
    guardar("3", "OBSERVADO" if fallidas else "PASE", detalle, ["consola.txt", *repeticiones])


def cobertura():
    pruebas = {
        "test_profiling.py": ["tests/test_profiling.py"],
        "test_formats.py": [
            "tests/test_formats.py::test_statistical_files_use_labels_and_declared_missing",
            "tests/test_formats.py::test_unsupported_formats_say_what_to_convert_to",
            "tests/test_formats.py::test_xlsform_keeps_questions_codes_and_languages",
        ],
        "test_instruments.py": ["tests/test_instruments.py"],
        "test_research_context.py": ["tests/test_research_context.py"],
    }
    modulos = [
        "app/services/profiling.py", "app/services/text_tables.py", "app/services/formats.py",
        "app/services/instruments.py", "app/services/research_context.py",
        "app/models/research_context.py", "app/api/research_context.py",
    ]
    with TemporaryDirectory(prefix="statia-cobertura-") as temporal:
        configuracion = Path(temporal) / "coveragerc"
        incluidos = "\n    ".join(f"*/{modulo}" for modulo in modulos)
        configuracion.write_text(
            f"[run]\nbranch = True\nparallel = True\npatch = subprocess\ninclude =\n    {incluidos}\n",
            encoding="utf-8",
        )
        entorno = {**ENV_AISLADO, "COVERAGE_FILE": str(Path(temporal) / ".coverage"),
                   "COVERAGE_RCFILE": str(configuracion)}
        ejecuciones = [
            comando([PYTHON, "-m", "coverage", "run", "-m", "pytest", "-q", *seleccion],
                    env=entorno, timeout=600)
            for seleccion in pruebas.values()
        ]
        combinado, salida_combinar = comando([PYTHON, "-m", "coverage", "combine"], env=entorno)
        codigo, reporte = comando([PYTHON, "-m", "coverage", "report", "-m", *modulos], env=entorno)
    texto = "\n".join(f"{nombre}\n{salida.rstrip()}" for nombre, (_, salida) in zip(pruebas, ejecuciones))
    (carpeta("3.1") / "consola.txt").write_text(f"{texto}\n\n{salida_combinar.rstrip()}\n\n{reporte.rstrip()}\n", encoding="utf-8")
    total = next((linea.split()[-1] for linea in reporte.splitlines() if linea.startswith("TOTAL")), None)
    lector = carpeta("3.1") / "lectores.py"
    codigo_lector, reporte_lector = comando([PYTHON, str(lector)], timeout=200)
    (carpeta("3.1") / "cobertura-lectores.txt").write_text(reporte_lector.rstrip() + "\n", encoding="utf-8")
    total_lector = next((linea.split()[-1] for linea in reporte_lector.splitlines() if linea.startswith("TOTAL")), None)
    previa = ["consola-inicial.txt"] if (carpeta("3.1") / "consola-inicial.txt").exists() else []
    estado = "OBSERVADO" if combinado or codigo or codigo_lector or any(c for c, _ in ejecuciones) else "PASE"
    guardar("3.1", estado,
            f"Cobertura de líneas y ramas {total or 'sin consolidar'} con la selección de pytest. "
            f"Medición directa del proceso de ingesta: {total_lector or 'sin consolidar'} en perfilado y lectura.",
            ["consola.txt", "cobertura-lectores.txt", *previa])


def carga():
    args = [PYTHON, "scripts/measure_large_datasets.py", "tesis-1700", "tesis-6300", "25m", "1000col"]
    codigo, salida = comando(args, timeout=600)
    (carpeta("4.3") / "consola.txt").write_text(salida.rstrip() + "\n", encoding="utf-8")
    resultados = [json.loads(linea) for linea in salida.splitlines() if linea.startswith('{"escenario"')]
    hallazgos = []
    for metrica in resultados:
        nombre = metrica["escenario"]
        if "error" in metrica:
            hallazgos.append(f"{nombre}: {metrica['error']}")
        else:
            hallazgos.append(
                f"{nombre}: {metrica['ingesta_s']} s y {metrica['ingesta_pico_total_mib']} MiB "
                f"de RSS combinado; última página {metrica['ver_datos_filas']} filas, "
                f"exploración {'correcta' if metrica['exploracion_ok'] else 'fallida'}"
            )
    esperado = len(resultados) == 4 and all(
        r.get("exploracion_ok") and r.get("ver_datos_filas") == 50 for r in resultados
    )
    guardar("4.3", "PASE" if esperado and codigo == 0 else "OBSERVADO",
            ". ".join(hallazgos) + ("." if hallazgos else "El medidor no emitió resultados."), ["consola.txt"])


def aislado(caso):
    if caso == "3":
        backend()
    elif caso == "3.1":
        cobertura()
    elif caso == "4.3":
        carga()
    elif caso == "2":
        evidencia_comando(caso, ["npm.cmd", "test", "--", "--no-color"], REPO / "frontend", "Vitest.")
    elif caso == "2.5":
        evidencia_comando(caso, ["npm.cmd", "test"], REPO / "supabase", "PostgreSQL local con PGlite.")
    elif caso == "4.5":
        prueba = "tests/test_chat_terra.py::test_results_module_lists_filters_and_exports_without_code"
        evidencia_comando(caso, [PYTHON, "-m", "pytest", "-q", prueba], BACKEND, "Contrato aislado de resultados.")
    else:
        evidencia_comando(caso, [PYTHON, "-m", "pytest", "-v", "--tb=short",
                                 str(RAIZ / "bordes.py"), "-k", "caso_" + caso.replace(".", "_")],
                          BACKEND, "Comprobación de bordes local sin red.")


def main(args=None):
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("casos", nargs="*", metavar="CASO")
    parser.add_argument("--vivo", action="store_true")
    parser.add_argument("--reanudar-3", action="store_true", help="Recupera los módulos completos de la salida del caso 3.")
    opciones = parser.parse_args(args)
    elegidos = opciones.casos
    if faltan := set(elegidos) - MATRIZ.keys():
        parser.error(f"Casos desconocidos: {', '.join(sorted(faltan))}")
    from taller_ampliacion import CASOS as CASOS_AMPLIADOS
    from taller_ampliacion import main as ejecutar_ampliados

    if nuevos := [caso for caso in elegidos if caso in CASOS_AMPLIADOS]:
        ejecutar_ampliados(nuevos)
        generar(nuevos, ejecutor="taller_ampliacion")
        elegidos = [caso for caso in elegidos if caso not in CASOS_AMPLIADOS]
        if not elegidos:
            return
    if opciones.vivo or set(elegidos) & VIVOS:
        sys.path.insert(0, str(DEPENDENCIAS))
        from vivo import ejecutar_vivo
        ejecutar_vivo(set(elegidos) & VIVOS if elegidos else VIVOS)
    for caso in elegidos:
        if caso == "3" and opciones.reanudar_3:
            backend(reanudar=True)
        elif caso not in VIVOS:
            aislado(caso)
    generar(elegidos or (VIVOS if opciones.vivo else ()))


if __name__ == "__main__":
    main()
