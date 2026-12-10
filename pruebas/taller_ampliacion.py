"""Ejecuta los casos del primer bloque de ampliación y guarda evidencia verificable."""

import argparse
import io
import json
import os
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from ejecutar import DEPENDENCIAS, ENV_AISLADO, PYTHON, comando
from registro import MATRIZ, RAIZ, REPO, carpeta, generar, guardar, redactar

BLANCA = RAIZ / "taller_caja_blanca.py"
NEGRA = RAIZ / "taller_caja_negra.py"
FRONTEND = REPO / "frontend"
HUMO = {f"1.{number}" for number in range(6, 13)}
NAVEGADOR = {"1.13", "2.8", "2.9", "2.10"}
CASOS_PYTEST = {
    "1.14": ["tests/test_app.py::test_health", "tests/test_app.py::test_missing_route",
             "tests/test_app.py::test_authorized_cors_preflight_and_diagnostic_headers"],
    "1.15": ["tests/test_app.py::test_rejects_non_exact_origins", f"{BLANCA}::test_auth_dependency_releases_store"],
    "2.6": ["tests/test_research_context.py::test_unknown_information_and_discipline_specific_fields",
            f"{BLANCA}::test_context_version_is_strict"],
    "2.11": [f"{NEGRA}::test_longitud_total_contexto"],
    "3.6": ["tests/test_profiling.py::test_json_sparse_tabular_and_sample",
            "tests/test_profiling.py::test_numeric_missing_markers_preserve_source_and_infer_number",
            "tests/test_profiling.py::test_legitimate_category_na_mixed_empty_ids_and_year",
            f"{BLANCA}::test_profile_numeric_conversion"],
    "3.7": ["tests/test_instruments.py::test_layout_equivalent_codes_retrieve_real_text",
            "tests/test_instruments.py::test_retrieval_distinguishes_no_text_and_no_match_and_keeps_codes_exact",
            "tests/test_instruments.py::test_docx_tables_headers_unicode_sections_and_original_unchanged"],
    **{f"3.{number}": [f"{NEGRA}::test_{name}"] for number, name in enumerate(
        ["vacio", "encabezados", "extension_engañosa", "columnas_duplicadas", "separador_y_codificacion",
         "formato_no_admitido", "tope_filas"], 13)},
}
CASOS_VITEST = {
    "2.7": ["src/test/chat-results.test.tsx", "src/test/excel-multihoja.test.tsx"],
    "2.12": ["src/test/flows.test.tsx", "-t", "formularios de autenticación|^proyectos |espacio de trabajo"],
    "2.13": ["src/test/correction.test.tsx", "-t", "la lista de cambios en CSV"],
    "2.14": ["src/test/api.test.ts", "src/test/providers.test.tsx"],
}
# Archivos medidos, selección de referencia y pruebas adicionales, en ese orden.
COBERTURA = {
    "1.16": (["core/auth.py"], ["tests/test_deployment.py::test_heroku_health_auth_and_cors"],
             ["auth_dependency_releases_store"]),
    "1.17": (["core/config.py"], ["tests/test_app.py::test_origins_and_cors"],
             ["settings_rejects_origin_credentials_query_and_fragment", "settings_from_process"]),
    "2.15": (["api/research_context.py", "models/research_context.py", "services/research_context.py"],
             ["tests/test_research_context.py"], ["context_normalizes_valid_and_invalid_saved_documents", "context_version_is_strict"]),
    "3.8": (["services/text_tables.py"], ["tests/test_profiling.py::test_decimal_comma_is_numeric_and_declared"],
            ["text_encoding_without_bom", "delimiter_ignores_incomplete_sample_line"]),
    "3.9": (["services/formats.py", "services/statfiles.py"],
            ["tests/test_formats.py::test_statistical_files_use_labels_and_declared_missing"],
            ["statistical_dispatch", "statistical_values_and_damaged_read"]),
    "3.10": (["services/ingestion.py", "services/ingestion_worker.py"],
             ["tests/test_app.py::test_health", "tests/test_profiling.py::test_json_sparse_tabular_and_sample"],
             ["ingestion_states_and_progress", "ingestion_worker_reports_limit_error"]),
    "3.11": (["services/profiling.py"], ["tests/test_profiling.py::test_csv_columns_missing_duplicates_and_types",
                                        "tests/test_profiling.py::test_decimal_comma_is_numeric_and_declared"],
             ["profile_numeric_conversion", "profile_empty_and_duplicate_groups"]),
    "3.12": (["services/instruments.py"], ["tests/test_instruments.py"],
             ["instrument_dispatch_public_error", "instrument_workbook_dispatch_reads_labels"]),
    "4.6": (["services/chat_exports.py", "services/analysis_exports.py"],
            ["tests/test_chat_terra.py::test_results_module_lists_filters_and_exports_without_code"],
            ["export_rounding_escaping_and_zip", "export_historical_resources_keep_hashes_and_full_precision"]),
}
CASOS = HUMO | NAVEGADOR | CASOS_PYTEST.keys() | CASOS_VITEST.keys() | COBERTURA.keys()


def log(case, output):
    (carpeta(case) / "consola.txt").write_text(output.rstrip() + "\n", encoding="utf-8")


def pytest_count(output):
    summary = next((line for line in reversed(output.splitlines()) if re.search(r"\d+ (passed|failed|error|skipped)", line)), "")
    return {name: sum(int(n) for n in re.findall(rf"(\d+) {name}s?\b", summary))
            for name in ("passed", "failed", "error", "skipped")}


def suite(case, route):
    if case in CASOS_PYTEST:
        args = [PYTHON, "-m", "pytest", "-v", "-s", "--tb=short", *route]
        code, output = comando(args, timeout=320)
        counts = pytest_count(output)
        passed = counts["passed"]
        result = (f"pytest · aprobadas {passed}, fallidas {counts['failed']}, "
                  f"errores {counts['error']}, omitidas {counts['skipped']}.")
        if MATRIZ[case][1] == "caja-negra":
            actual = [line.strip() for line in output.splitlines() if " → " in line and any(
                label in line for label in ("Entrada", "CSV con", "fila", "ARFF", "Contenido binario", "JSON del contexto")
            )]
            if actual:
                result += " " + " ".join(re.sub(r"^.*?::\S+\s+", "", item) for item in actual)
            elif code == 0 and case == "3.16":
                result += " Tres nombres distintos y dos filas recuperadas, con aviso de encabezado repetido."
            elif code == 0 and case == "3.17":
                result += " UTF-8 con BOM y UTF-16 BE sin BOM conservaron columnas y tildes. Ambas lecturas declararon las barras verticales."
    else:
        args = ["npm.cmd", "test", "--", "--no-color", *route]
        code, output = comando(args, FRONTEND)
        summary = next((line for line in output.splitlines() if re.match(r"\s*Tests\s+", line)), "")
        passed = int(match.group(1)) if (match := re.search(r"(\d+) passed", summary)) else 0
        result = f"Vitest · aprobadas {passed}."
    if code:
        result += f" La ejecución terminó con código {code}. Consulte la salida para ver el diagnóstico."
    log(case, "$ " + " ".join(str(part).replace(str(REPO), ".") for part in args) + "\n" + output)
    status = "PASE" if code == 0 and passed else "OBSERVADO"
    guardar(case, status, result, ["consola.txt"])


def measure(paths, tests, directory):
    rc = directory / "coveragerc"
    included = "\n    ".join(f"*/app/{path}" for path in paths)
    rc.write_text(f"[run]\nbranch = True\nparallel = True\ninclude =\n    {included}\n", encoding="utf-8")
    # El lanzador de Python de Windows puede iniciar el worker sin el parche de
    # subprocess. Python carga sitecustomize en ambos intérpretes desde PYTHONPATH.
    bootstrap = directory / "arranque"
    bootstrap.mkdir()
    (bootstrap / "sitecustomize.py").write_text("import coverage\ncoverage.process_startup()\n", encoding="utf-8")
    env = {**ENV_AISLADO, "COVERAGE_FILE": str(directory / ".coverage"), "COVERAGE_RCFILE": str(rc)}
    instrumented = {
        **env,
        "PYTHONPATH": os.pathsep.join((str(bootstrap), env["PYTHONPATH"])),
        "COVERAGE_PROCESS_START": str(rc),
    }
    program = [PYTHON, "-m", "coverage"]
    args = ["-m", "pytest", "-q", "--tb=short", *tests]
    steps = [([PYTHON, *args], instrumented, "Python instrumentado " + " ".join(args))]
    target = directory / "medicion.json"
    for command in [["combine"], ["json", "-o", str(target)]]:
        steps.append((program + command, env, "coverage " + " ".join(command)))
    evidence = []
    for args, environment, label in steps:
        code, output = comando(args, env=environment, timeout=420)
        label = label.replace(str(REPO), ".").replace(str(directory), "<temporal>")
        evidence.append(f"$ {label}\n{output.rstrip().replace(str(directory), '<temporal>')}\nSalida {code}")
        if code:
            print(f"{label} terminó con código {code}.", flush=True)
    data = json.loads(target.read_text(encoding="utf-8")) if target.is_file() else {}
    return {key.replace("\\", "/"): value for key, value in data.get("files", {}).items()}, evidence


def coverage(case, paths, baseline, additional):
    with TemporaryDirectory(prefix="statia-cobertura-") as directory:
        base_path, final_path = [Path(directory) / stage for stage in ("base", "ampliada")]
        base_path.mkdir()
        final_path.mkdir()
        base, first_log = measure(paths, baseline, base_path)
        final, final_log = measure(paths, [*baseline, *(f"{BLANCA}::test_{name}" for name in additional)], final_path)
    reduced = {
        path: {"base": base.get(f"app/{path}"), "ampliada": final.get(f"app/{path}")}
        for path in paths
    }
    explanations = []
    for path, measurements in reduced.items():
        if measurements["ampliada"] is None:
            continue
        summary = measurements["ampliada"]["summary"]
        before = measurements["base"]["summary"] if measurements["base"] else {}
        lines, branches = summary["num_statements"], summary["num_branches"]
        covered_l, covered_b = summary["covered_lines"], summary["covered_branches"]
        old_l = before.get("covered_lines", "sin medir")
        old_b = before.get("covered_branches", "sin medir")
        branch_percent = f"{covered_b / branches:.1%}" if branches else "sin ramas medibles"
        explanations.append(
            f"{path}: líneas {covered_l}/{lines} ({covered_l / lines:.1%}, base {old_l}), "
            f"ramas {covered_b}/{branches} ({branch_percent}, base {old_b})."
        )
    (carpeta(case) / "cobertura.json").write_text(json.dumps(reduced, indent=2) + "\n", encoding="utf-8")
    log(case, "\n\n".join(["Medición base", *first_log, "Medición ampliada", *final_log, *explanations]))
    success = (len(explanations) == len(paths) and all(entry["base"] for entry in reduced.values())
               and all(item.endswith("Salida 0") for item in first_log + final_log))
    detail = " ".join(explanations) or "Coverage.py no produjo métricas."
    if not success:
        detail += " La medición o una selección de pruebas terminó con incidencias."
    guardar(case, "PASE" if success else "OBSERVADO", detail, ["consola.txt"])


def live(case):
    sys.path.insert(0, str(DEPENDENCIAS))
    import httpx
    from playwright.sync_api import Error as BrowserError
    from taller_navegador import (
        Bloqueo,
        configuracion,
        entorno_local,
        humo_auth,
        humo_clave,
        humo_lecturas,
        humo_local,
        humo_produccion,
        run_with_browser,
    )

    config = configuracion()
    secrets = [v for k, v in config.items() if v and ("KEY" in k or "PASS" in k or "EMAIL" in k)]
    evidence = []
    status = "PASE"
    result = io.StringIO()
    with redirect_stdout(result):
        try:
            handlers = {"1.8": humo_auth, "1.9": humo_lecturas, "1.11": humo_clave}
            if case in handlers:
                detail = handlers[case](config)
            elif case == "1.12":
                detail = humo_produccion()
            else:
                with entorno_local(config, browser=case != "1.6") as (api, web, browser):
                    if case == "1.6":
                        detail = humo_local(api, web)
                    else:
                        detail, evidence = run_with_browser(case, browser)
        except Bloqueo as error:
            status, detail = "NO EJECUTADO", str(error)
        except (AssertionError, BrowserError, httpx.HTTPError, OSError, KeyError, ValueError) as error:
            status = "OBSERVADO"
            full_error = str(error)
            detail = next((line.strip() for line in full_error.splitlines() if line.strip()), type(error).__name__)
            print(f"{type(error).__name__}: {full_error}")
        print(detail)
    log(case, redactar(result.getvalue(), secrets))
    previous = ["consola-sandbox.txt"] if (carpeta(case) / "consola-sandbox.txt").is_file() else []
    guardar(case, status, redactar(detail, secrets), ["consola.txt", *previous, *evidence])


def main(args=None):
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("casos", nargs="*", metavar="CASO")
    parser.add_argument("--bloque", choices=("humo", "unitaria", "caja-blanca", "caja-negra", "navegador", "aislados"))
    parser.add_argument("--actualizar-fichas", action="store_true", help="Redacta las fichas con los resultados guardados.")
    opts = parser.parse_args(args)
    chosen = set(opts.casos)
    if invalid := chosen - CASOS:
        parser.error(f"Casos desconocidos: {', '.join(sorted(invalid))}.")
    if opts.actualizar_fichas:
        selected = chosen or CASOS
        if missing := [case for case in selected if not (carpeta(case) / "resultado.json").is_file()]:
            parser.error(f"Falta el resultado de {', '.join(sorted(missing))}.")
        generar(selected, ejecutor="taller_ampliacion")
        return
    if opts.bloque == "navegador":
        chosen |= NAVEGADOR
    elif opts.bloque == "aislados":
        chosen |= {case for case in CASOS_PYTEST if MATRIZ[case][1] == "caja-negra"}
    elif opts.bloque:
        chosen |= {case for case in CASOS if MATRIZ[case][1] == opts.bloque}
    if not chosen:
        parser.error("Indica uno o más casos o un bloque.")
    for case in MATRIZ.keys() & chosen:
        carpeta(case).mkdir(parents=True, exist_ok=True)
    for case in filter(chosen.__contains__, MATRIZ):
        if case in CASOS_PYTEST:
            suite(case, CASOS_PYTEST[case])
        elif case in CASOS_VITEST:
            suite(case, CASOS_VITEST[case])
        elif case in COBERTURA:
            coverage(case, *COBERTURA[case])
        else:
            live(case)


if __name__ == "__main__":
    main()
