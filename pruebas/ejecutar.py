"""Ejecuta las comprobaciones aisladas o inicia el grupo de pruebas en el navegador."""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from xml.etree import ElementTree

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
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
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
            if isinstance(error, KeyboardInterrupt):
                raise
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


def backend():
    modulos = sorted((BACKEND / "tests").rglob("test_*.py"))
    log = carpeta("3") / "suite-estabilizada.txt"
    totales = Counter()
    omisiones_admitidas = 0
    incompletos = []
    inicio = monotonic()
    entorno = {**ENV_AISLADO, "MPLBACKEND": "Agg", "PYTEST_ADDOPTS": ""}
    with TemporaryDirectory(prefix="statia-suite-") as temporal, log.open("w", encoding="utf-8") as evidencia:
        reporte = Path(temporal) / "reporte.xml"
        evidencia.write("$ backend/.venv/Scripts/python.exe pruebas/unitaria/3/ejecutar.py\n")
        for modulo in modulos:
            nombre = modulo.relative_to(BACKEND).as_posix()
            restante = 5_400 - (monotonic() - inicio)
            if restante <= 0:
                incompletos.append(f"{nombre} y los módulos siguientes (90 min agotados)")
                break
            print(f"pytest · {nombre}", flush=True)
            reporte.unlink(missing_ok=True)
            args = ["-m", "pytest", "-q", "--tb=short", "-rfEs", str(modulo), f"--junitxml={reporte}"]
            # El RSS de pytest entra en la barrera del ejecutor. Cada módulo empieza en un intérprete nuevo.
            # El directorio temporal también evita cargar el .env del backend.
            codigo, salida = comando([PYTHON, *args], cwd=temporal, env=entorno, timeout=restante)
            salida = salida.replace(str(BACKEND), "<backend>").replace(temporal, "<temporal>")
            evidencia.write(f"\n{nombre}\n{salida.rstrip()}\nSalida {codigo}\n")
            evidencia.flush()
            if codigo or not reporte.is_file():
                incompletos.append(nombre)
            if not reporte.is_file():
                continue
            for caso in ElementTree.parse(reporte).iter("testcase"):
                omision = caso.find("skipped")
                if omision is not None:
                    totales["omitidas"] += 1
                    if (
                        caso.get("name") == "test_original_csv_full_welch_flow"
                        and "STATIA_WELCH_CSV" in omision.get("message", "")
                    ):
                        omisiones_admitidas += 1
                elif caso.find("error") is not None:
                    totales["errores"] += 1
                elif caso.find("failure") is not None:
                    totales["fallos"] += 1
                else:
                    totales["aprobadas"] += 1
        total = totales.total()
        duracion = round(monotonic() - inicio)
        minutos, segundos = divmod(duracion, 60)
        detalle = (
            f"Una invocación de la suite con módulos en procesos secuenciales en {minutos} min {segundos} s. "
            f"{total} pruebas contabilizadas, {totales['aprobadas']} aprobadas, {totales['fallos']} fallos, "
            f"{totales['errores']} errores y {totales['omitidas']} omisiones."
        )
        if total < 1_048:
            detalle += " El total quedó por debajo de las 1.048 pruebas de referencia."
        if omisiones_admitidas:
            detalle += " La omisión declarada corresponde a STATIA_WELCH_CSV."
        if incompletos:
            detalle += f" Módulos con salida fallida o incompleta: {', '.join(incompletos)}."
        pase = (
            not incompletos
            and total >= 1_048
            and not totales["fallos"]
            and not totales["errores"]
            and totales["omitidas"] == omisiones_admitidas
        )
        evidencia.write(f"\n{detalle}\nSalida final {int(not pase)}\n")
    guardar("3", "PASE" if pase else "OBSERVADO", detalle,
            [log.name, "suite-completa.txt", "diagnostico-repeticion.txt", "consola.txt",
             "repeticiones.txt", "repeticion-datasets-grandes.txt"])
    return int(not pase)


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


def carga(reutilizar_medicion=False):
    escenarios = ("tesis-1700", "tesis-6300", "25m", "300col", "500col", "1000col")
    destino = carpeta("4.3")
    medicion = destino / "medicion-repetida.txt"
    if reutilizar_medicion:
        salida, codigo = medicion.read_text(encoding="utf-8"), 0
    else:
        args = [PYTHON, "scripts/measure_large_datasets.py", *escenarios]
        codigo, salida = comando(args, timeout=900)
        medicion.write_text(salida.rstrip() + "\n", encoding="utf-8")
    entorno = {**os.environ, "PYTHONPATH": str(DEPENDENCIAS), "PYTHONIOENCODING": "utf-8"}
    navegador, aviso = comando([PYTHON, str(destino / "ejecutar.py"), "--verificar-aviso"],
                               cwd=REPO, env=entorno, timeout=240)
    (destino / "aviso-y-descarga.txt").write_text(aviso.rstrip() + "\n", encoding="utf-8")
    resultados = [json.loads(linea) for linea in salida.splitlines() if linea.startswith('{"escenario"')]
    hallazgos = []
    for metrica in resultados:
        nombre = metrica["escenario"]
        if "error" in metrica:
            hallazgos.append(f"{nombre}: {metrica['error']}")
        elif "aviso" in metrica:
            hallazgos.append(f"{nombre}: {metrica['ingesta_s']} s y {metrica['ingesta_pico_total_mib']} MiB de RSS, sin vista previa")
        else:
            hallazgos.append(
                f"{nombre}: {metrica['ingesta_s']} s y {metrica['ingesta_pico_total_mib']} MiB "
                f"de RSS combinado; última página {metrica['ver_datos_filas']} filas, "
                f"exploración {'correcta' if metrica['exploracion_ok'] else 'fallida'}"
            )
    esperadas = {"300col": 300, "500col": 500}
    perfiles = all(r.get("exploracion_ok") and r.get("ver_datos_filas") == 50 and
                   (r["escenario"] not in esperadas or r["columnas"] == esperadas[r["escenario"]])
                   for r in resultados if r["escenario"] != "1000col")
    original = next((r.get("original_intacto") for r in resultados if r["escenario"] == "1000col"), False)
    esperado = [r["escenario"] for r in resultados] == list(escenarios) and perfiles and original
    hallazgos.append("Datos mostró el aviso y descargó el original byte a byte" if navegador == 0 else
                     "La verificación de aviso y descarga en Datos no completó")
    evidencia = ["medicion-repetida.txt", "aviso-y-descarga.txt", "diagnostico.txt", "consola.txt"]
    if navegador == 0:
        evidencia.append("tabla-ancha-en-datos.png")
    guardar("4.3", "PASE" if esperado and codigo == 0 and navegador == 0 else "OBSERVADO",
            ". ".join(hallazgos) + ".", evidencia)


def aislado(caso):
    if caso == "3":
        return backend()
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
    resultado_backend = 0
    for caso in elegidos:
        if caso not in VIVOS:
            resultado_backend = aislado(caso) or resultado_backend
    # 4.3 tiene un ejecutor propio que comprueba el aviso y la descarga en el navegador.
    fichas = [caso for caso in (elegidos or (VIVOS if opciones.vivo else ())) if caso not in {"3", "4.3"}]
    if fichas or "3" not in elegidos:
        generar(fichas)
    if resultado_backend:
        raise SystemExit(resultado_backend)


if __name__ == "__main__":
    main()
