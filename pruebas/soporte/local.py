"""Ejecuciones aisladas en este equipo o en CI. Ninguna usa credenciales ni proveedores."""

import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from soporte.registro import REPO, SOPORTE, carpeta, redactar

BACKEND, FRONTEND = REPO / "backend", REPO / "frontend"
PYTHON = sys.executable
BLANCA = SOPORTE / "caja_blanca.py"
ENTORNO = {
    **os.environ,
    "PYTHONIOENCODING": "utf-8",
    "PYTHONPATH": os.pathsep.join(map(str, (BACKEND / ".venv" / "taller-deps", BACKEND, BACKEND / "tests"))),
    "PYTEST_ADDOPTS": "",
    "MPLBACKEND": "Agg",
    "SUPABASE_URL": "",
    "SUPABASE_PUBLISHABLE_KEY": "",
    "OPENAI_API_KEY": "",
    "OPENAI_TERRA_ENABLED": "false",
    "GEMINI_API_KEY": "",
    "LEGACY_CHAT": "true",
}
NPM = "npm.cmd" if os.name == "nt" else "npm"


def comando(args, cwd=BACKEND, env=ENTORNO, timeout=900):
    try:
        proceso = subprocess.run(list(map(str, args)), cwd=cwd, env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", timeout=timeout, check=False)
    except subprocess.TimeoutExpired as error:
        return 124, redactar(str(error.output or "")) + f"\nTiempo agotado a los {timeout} s.\n"
    return proceso.returncode, redactar(re.sub(r"\x1b\[[0-9;]*m", "", proceso.stdout))


def linea(args):
    return "$ " + redactar(" ".join(map(str, args))).replace("\\", "/")


def resultado(criterios, obtenido, consola, **extra):
    estado = "FALLA" if any(c is False for _, c in criterios) else (
        "PASE" if criterios and all(c for _, c in criterios) else "OBSERVADO")
    return {"estado": estado, "obtenido": obtenido, "criterios": criterios, "consola": consola, **extra}


def recuento(salida):
    resumen = next((x for x in reversed(salida.splitlines()) if re.search(r"\d+ (passed|failed|error|skipped)", x)), "")
    return {n: sum(map(int, re.findall(rf"(\d+) {n}", resumen))) for n in ("passed", "failed", "error", "skipped")}


def pytest_(caso, seleccion):
    args = [PYTHON, "-m", "pytest", "-v", "--tb=short", "-rfEs", *seleccion]
    codigo, salida = comando(args)
    cuenta = recuento(salida)
    criterios = [("La selección termina sin fallos ni errores", codigo == 0),
                 ("Hay al menos una prueba aprobada y ninguna omitida", cuenta["passed"] > 0 and not cuenta["skipped"])]
    obtenido = (f"pytest: {cuenta['passed']} aprobadas, {cuenta['failed']} fallidas, {cuenta['error']} errores, "
                f"{cuenta['skipped']} omitidas.")
    return resultado(criterios, obtenido, f"{linea(args)}\n{salida}\nSalida {codigo}", metricas=cuenta)


def vitest_run(rutas):
    args = [NPM, "test", "--", "--no-color", *rutas]
    codigo, salida = comando(args, FRONTEND)
    archivos = next((x.strip() for x in salida.splitlines() if re.match(r"\s*Test Files\s", x)), "")
    pruebas = next((x.strip() for x in salida.splitlines() if re.match(r"\s*Tests\s", x)), "")
    aprobadas = int(m.group(1)) if (m := re.search(r"(\d+) passed", pruebas)) else 0
    fallidas = int(m.group(1)) if (m := re.search(r"(\d+) failed", pruebas)) else 0
    return codigo, aprobadas, fallidas, f"Vitest: {archivos} · {pruebas}", f"{linea(args)}\n{salida}\nSalida {codigo}"


def vitest_(caso, rutas):
    codigo, aprobadas, fallidas, obtenido, consola = vitest_run(rutas)
    criterios = [("Vitest termina sin fallos", codigo == 0 and not fallidas),
                 ("Hay al menos una prueba aprobada", aprobadas > 0)]
    return resultado(criterios, obtenido, consola, metricas={"aprobadas": aprobadas, "fallidas": fallidas})


def medir(rutas, pruebas, directorio):
    """Coverage.py con ramas en el proceso de pytest y en sus hijos."""
    rc = directorio / "coveragerc"
    incluidos = "\n    ".join(f"*/app/{r}" for r in rutas)
    rc.write_text(f"[run]\nbranch = True\nparallel = True\ninclude =\n    {incluidos}\n", encoding="utf-8")
    # El lanzador de Windows puede iniciar el hijo sin el parche de subprocess: sitecustomize lo cubre.
    arranque = directorio / "arranque"
    arranque.mkdir()
    (arranque / "sitecustomize.py").write_text("import coverage\ncoverage.process_startup()\n", encoding="utf-8")
    env = {**ENTORNO, "COVERAGE_FILE": str(directorio / ".coverage"), "COVERAGE_RCFILE": str(rc)}
    medido = {**env, "PYTHONPATH": os.pathsep.join((str(arranque), env["PYTHONPATH"])), "COVERAGE_PROCESS_START": str(rc)}
    salida_json = directorio / "medicion.json"
    pasos = [([PYTHON, "-m", "coverage", "run", "-m", "pytest", "-q", "--tb=short", *pruebas], medido),
             ([PYTHON, "-m", "coverage", "combine"], env),
             ([PYTHON, "-m", "coverage", "json", "-o", str(salida_json)], env)]
    evidencia, codigos = [], []
    for args, entorno in pasos:
        codigo, salida = comando(args, env=entorno)
        codigos.append(codigo)
        evidencia.append(f"{linea(args)}\n{salida.rstrip()}\nSalida {codigo}".replace(str(directorio), "<temporal>"))
    datos = json.loads(salida_json.read_text(encoding="utf-8")) if salida_json.is_file() else {}
    archivos = {k.replace("\\", "/"): v for k, v in datos.get("files", {}).items()}
    return archivos, evidencia, codigos


def cobertura_(caso, especificacion):
    rutas, base, adicionales = especificacion
    with TemporaryDirectory(prefix="statia-cobertura-") as temporal:
        primero, segundo = Path(temporal) / "base", Path(temporal) / "ampliada"
        primero.mkdir()
        segundo.mkdir()
        antes, log_base, codigos = medir(rutas, base, primero)
        if adicionales:
            despues, log_final, mas = medir(rutas, [*base, *(f"{BLANCA}::test_{n}" for n in adicionales)], segundo)
            codigos += mas
        else:
            despues, log_final = antes, []
    textos, detalle = [], {}
    for ruta in rutas:
        medida = next((v for k, v in despues.items() if k.endswith(f"app/{ruta}")), None)
        previa = next((v for k, v in antes.items() if k.endswith(f"app/{ruta}")), None)
        if not medida:
            continue
        r = medida["summary"]
        ramas = r["num_branches"]
        porcentaje = f"{r['covered_branches'] / ramas:.1%}" if ramas else "sin ramas"
        texto = (f"{ruta}: líneas {r['covered_lines']}/{r['num_statements']}, "
                 f"ramas {r['covered_branches']}/{ramas} ({porcentaje})")
        if adicionales and previa:
            b = previa["summary"]
            texto += f"; base {b['covered_lines']} líneas y {b['covered_branches']} ramas"
        textos.append(texto + ".")
        detalle[ruta] = {
            "líneas": [r["covered_lines"], r["num_statements"]],
            "ramas": [r["covered_branches"], ramas],
            "líneas_pendientes": medida["missing_lines"],
            "ramas_pendientes": medida.get("missing_branches", []),
        }
    evidencia = carpeta(caso) / "evidencia"
    evidencia.mkdir(parents=True, exist_ok=True)
    (evidencia / "cobertura.json").write_text(json.dumps(detalle, indent=1) + "\n", encoding="utf-8", newline="\n")
    criterios = [("Las pruebas seleccionadas y Coverage terminan con salida 0", not any(codigos)),
                 ("Todos los módulos tienen medición de líneas y ramas", len(detalle) == len(rutas))]
    consola = "\n\n".join([*log_base, *log_final, *textos,
                           *(f"{r}: ramas pendientes {d['ramas_pendientes']}" for r, d in detalle.items())])
    return resultado(criterios, " ".join(textos) or "Sin métricas.", consola, metricas=detalle,
                     evidencia=["evidencia/cobertura.json"])


def lectores_(caso, _):
    modulos = ["services/profiling.py", "services/text_tables.py", "services/formats.py", "services/instruments.py",
               "services/research_context.py", "models/research_context.py", "api/research_context.py"]
    suites = ["tests/test_profiling.py", "tests/test_formats.py", "tests/test_instruments.py",
              "tests/test_research_context.py"]
    principal = cobertura_(caso, (modulos, suites, []))
    codigo, salida = comando([PYTHON, SOPORTE / "lectores.py"], timeout=300)
    principal["consola"] += f"\n\n$ python pruebas/soporte/lectores.py\n{salida}\nSalida {codigo}"
    total = next((x.split()[-1] for x in salida.splitlines() if x.startswith("TOTAL")), "sin consolidar")
    principal["criterios"].append(("La medición directa del proceso de ingesta termina con salida 0", codigo == 0))
    principal["obtenido"] += f" Medición directa del proceso de ingesta: {total}."
    if codigo:
        principal["estado"] = "FALLA"
    return principal


def supabase_(caso, _):
    codigo, salida = comando([NPM, "test"], REPO / "supabase")
    cuenta = {n: int(m.group(1)) if (m := re.search(rf"^ℹ {n} (\d+)", salida, re.MULTILINE)) else None
              for n in ("tests", "pass", "fail", "skipped")}
    criterios = [("Las comprobaciones SQL terminan sin fallos", codigo == 0 and cuenta["fail"] == 0)]
    return resultado(criterios, f"PGlite: {cuenta['pass']} de {cuenta['tests']} aprobadas, {cuenta['fail']} fallos.",
                     f"$ npm test (supabase/)\n{salida}\nSalida {codigo}", metricas=cuenta)


def sql_(caso, modo):
    codigo, salida = comando(["node", SOPORTE / "sql.mjs", modo], REPO / "supabase", timeout=180)
    ultima = next((x for x in reversed(salida.strip().splitlines()) if x), "")
    return resultado([("Las aserciones SQL pasan", codigo == 0)], ultima if codigo == 0 else "Falló una aserción SQL.",
                     f"$ node pruebas/soporte/sql.mjs {modo}\n{salida}\nSalida {codigo}")


def clave_(caso, _):
    from dotenv import dotenv_values

    presente = bool((dotenv_values(BACKEND / ".env").get("OPENAI_API_KEY") or "").strip())
    texto = f"OPENAI_API_KEY configurada: {'sí' if presente else 'no'}. Solicitudes a OpenAI: 0."
    return resultado([("La variable tiene un valor", presente)], texto, texto)


def notebooks_(caso, _):
    primero = pytest_(caso, ["tests/test_notebooks.py"])
    segundo = vitest_(caso, ["src/test/notebooks.test.tsx"])
    criterios = [(f"Backend: {n}", c) for n, c in primero["criterios"]]
    criterios += [(f"Frontend: {n}", c) for n, c in segundo["criterios"]]
    return resultado(criterios, f"{primero['obtenido']} {segundo['obtenido']}",
                     f"{primero['consola']}\n\n{segundo['consola']}",
                     metricas={"backend": primero["metricas"], "frontend": segundo["metricas"]})


def ci_(caso, _):
    """Recuento del job de backend en la primera corrida de CI cuyo backend es el actual."""
    rama = comando(["git", "branch", "--show-current"], REPO)[1].strip()
    arbol = comando(["git", "rev-parse", "HEAD:backend"], REPO)[1].strip()
    codigo, salida = comando(["gh", "run", "list", "--workflow", "ci.yml", "--branch", rama, "--limit", "50",
                              "--json", "databaseId,status,url,headSha"], REPO, env=os.environ)
    corridas = json.loads(salida) if codigo == 0 else []
    # La más antigua primero: una repetición posterior no tapa un fallo.
    corrida = next((c for c in reversed(corridas) if c["status"] == "completed"
                    and comando(["git", "rev-parse", f"{c['headSha']}:backend"], REPO)[1].strip() == arbol), None)
    if not corrida:
        return None
    sha = corrida["headSha"]
    _, salida = comando(["gh", "run", "view", str(corrida["databaseId"]), "--json", "jobs"], REPO, env=os.environ)
    job = next(j for j in json.loads(salida)["jobs"] if j["name"] == "backend")
    codigo, log = comando(["gh", "run", "view", "--job", str(job["databaseId"]), "--log"], REPO, env=os.environ)
    lineas = [x.split("\t")[-1][29:].rstrip() for x in log.splitlines()]
    resumenes = [x for x in lineas if re.match(r"=*\s*\d+ (passed|failed)", x) or re.search(r"\d+ passed.* in [\d.]+s", x)]
    total = {n: sum(int(v) for x in resumenes for v in re.findall(rf"(\d+) {n}", x))
             for n in ("passed", "failed", "error", "skipped")}
    modulos = len(list((BACKEND / "tests").glob("test_*.py")))
    criterios = [("El job de backend termina con éxito", job["conclusion"] == "success"),
                 ("Cada módulo de backend/tests tiene su resumen", len(resumenes) == modulos),
                 ("Sin fallos ni errores", not total["failed"] and not total["error"]),
                 ("Se contabilizan al menos las 1.048 pruebas de referencia", sum(total.values()) >= 1_048)]
    obtenido = (f"GitHub Actions (Linux): {len(resumenes)} resúmenes para {modulos} módulos, {total['passed']} aprobadas, "
                f"{total['failed']} fallidas, {total['error']} errores, {total['skipped']} omitidas.")
    consola = "\n".join([f"Corrida {corrida['url']} · commit {sha}", f"Job backend: {job['conclusion']}", *resumenes,
                         *(x for x in lineas if x.startswith(("SKIPPED", "FAILED", "ERROR ")))])
    return resultado(criterios, obtenido, consola, metricas=total)


def carga_(caso, modo):
    sys.path.insert(0, str(BACKEND))
    if modo == "grandes":
        return grandes()
    from soporte.sinteticos import libro_xls, tabla_csv

    from app.core.config import Settings
    from app.services.ingestion_worker import limits
    from scripts.measure_large_datasets import run_child

    async def medicion():
        ajustes = limits(Settings(_env_file=None))
        lineas, filas, criterios = [], {}, []
        with TemporaryDirectory(prefix="statia-carga-") as temporal:
            raiz = Path(temporal)
            libro = libro_xls(raiz / "sintetico.xls", hojas=2, filas=3_000)
            fuentes = [libro] if modo == "hojas" else [
                tabla_csv(raiz / "pequeno.csv", 200), tabla_csv(raiz / "mediano.tsv", 20_000, "\t"), libro]
            for ruta in fuentes:
                antes = hashlib.sha256(ruta.read_bytes()).hexdigest()
                destino = raiz / f"salida-{ruta.suffix[1:]}"
                destino.mkdir()
                trabajo = {"name": ruta.name, "path": str(ruta), "workdir": str(destino), "limits": ajustes}
                salida, lapso, rss, total = await run_child("app.services.ingestion_worker", trabajo, 120)
                lineas.append(f"{ruta.name}: {ruta.stat().st_size} bytes, {lapso:.3f} s, RSS hijo {rss / 2**20:.1f} MiB, "
                              f"combinado {total / 2**20:.1f} MiB.")
                filas[ruta.name] = {"bytes": ruta.stat().st_size, "segundos": round(lapso, 3), "rss_mib": round(total / 2**20, 1)}
                criterios.append((f"{ruta.name} genera tablas derivadas", bool(salida.get("tables"))))
                criterios.append((f"{ruta.name} conserva sus bytes", hashlib.sha256(ruta.read_bytes()).hexdigest() == antes))
            if modo == "hojas":
                tablas = [t for t in salida.get("tables", []) if t.get("path")]
                criterios.append(("Hay al menos dos tablas", len(tablas) >= 2))
                conteos, picos, estable = {}, [], True
                for ronda in range(1, 4):
                    for tabla in tablas:
                        trabajo = {"table": {"path": tabla["path"]}, "file_type": "xls", "sheet": tabla["sheet"],
                                   "offset": 0, "limit": 50, "omit": [], "limits": ajustes}
                        datos, lapso, _, total = await run_child("app.services.table_worker", trabajo, 120)
                        conteo = len(datos.get("columns", [])), datos.get("total_rows")
                        estable = estable and "rows" in datos and conteo == conteos.setdefault(tabla["sheet"], conteo)
                        picos.append(total / 2**20)
                        lineas.append(f"Ronda {ronda}, hoja {tabla['sheet']}: {conteo[0]} columnas, {conteo[1]} filas, "
                                      f"{lapso:.3f} s, combinado {total / 2**20:.1f} MiB.")
                criterios.append(("Columnas y filas estables en tres rondas", estable))
                filas["rss_maximo_mib"] = round(max(picos, default=0), 1)
        resumen = " ".join(lineas[:len(fuentes)])
        if modo == "hojas":
            resumen += f" Tres rondas sobre {len(tablas)} hojas; RSS combinado máximo {filas['rss_maximo_mib']} MiB."
        return resultado(criterios, resumen, "\n".join(lineas), metricas=filas)

    anterior = Path.cwd()
    try:
        os.chdir(BACKEND)
        return asyncio.run(medicion())
    finally:
        os.chdir(anterior)


def grandes():
    escenarios = ("tesis-1700", "tesis-6300", "25m", "300col", "500col", "1000col")
    args = [PYTHON, "scripts/measure_large_datasets.py", *escenarios]
    codigo, salida = comando(args, timeout=1_500)
    medidas = [json.loads(x) for x in salida.splitlines() if x.startswith('{"escenario"')]
    por_nombre = {m["escenario"]: m for m in medidas}
    criterios = [("El script de medición termina con salida 0", codigo == 0),
                 ("Se miden los seis escenarios", set(por_nombre) == set(escenarios))]
    for nombre in escenarios[:-1]:
        m = por_nombre.get(nombre, {})
        criterios.append((f"{nombre}: perfil, última página de 50 y exploración",
                          m.get("ver_datos_filas") == 50 and bool(m.get("exploracion_ok"))))
    ancho = por_nombre.get("1000col", {})
    criterios.append(("1000col: conserva el original y avisa en lugar de perfilar",
                      bool(ancho.get("original_intacto")) and "aviso" in ancho))
    vcodigo, aprobadas, _, obtenido, consola = vitest_run(["src/test/large-datasets.test.tsx"])
    criterios.append(("La interfaz de Datos pasa sus pruebas de avisos", vcodigo == 0 and aprobadas > 0))
    resumen = " · ".join(f"{m['escenario']}: {m.get('ingesta_s')} s, {m.get('ingesta_pico_total_mib')} MiB"
                         for m in medidas)
    return resultado(criterios, f"{resumen}. {obtenido}", f"{linea(args)}\n{salida}\nSalida {codigo}\n\n{consola}",
                     metricas=por_nombre)


METODOS = {
    "pytest": pytest_, "vitest": vitest_, "cobertura": cobertura_, "lectores": lectores_, "supabase": supabase_,
    "sql": sql_, "clave": clave_, "notebooks": notebooks_, "ci": ci_, "carga": carga_,
}


def LOCAL_METODOS(caso):
    from soporte.casos import LOCAL

    metodo, argumentos = LOCAL[caso]
    return METODOS[metodo](caso, argumentos)
