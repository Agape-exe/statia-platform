"""Matriz, fichas y evidencia por caso de la campaña en curso."""

import json
import re
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

SOPORTE = Path(__file__).resolve().parent
PRUEBAS = SOPORTE.parent
REPO = PRUEBAS.parent
MATRIZ = {f[0]: f for f in json.loads((PRUEBAS / "matriz.json").read_text(encoding="utf-8"))}
CAMPANA = json.loads((PRUEBAS / "campana.json").read_text(encoding="utf-8"))
HISTORICA = "https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas"
ANTERIOR = f"https://github.com/Agape-exe/statia-platform/tree/{CAMPANA['revision_evidencia_anterior']}/pruebas"
SALIDAS = {"PASE": 0, "FALLA": 1, "OBSERVADO": 2, "NO EJECUTADO": 3}


def carpeta(caso):
    return PRUEBAS / MATRIZ[caso][1] / caso


def ahora():
    return datetime.now(UTC).isoformat(timespec="seconds")


def revision():
    def git(*args):
        return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()

    # La evidencia cambia con cada caso: solo interesa si el código de las pruebas o de la aplicación difiere.
    cambios = git("status", "--porcelain", "--", "pruebas/soporte", "backend", "frontend", "supabase")
    return git("rev-parse", "--short", "HEAD") + (" + cambios sin commit" if cambios else "")


def redactar(texto, secretos=()):
    for secreto in sorted({s for s in secretos if len(s) >= 3}, key=len, reverse=True):
        texto = texto.replace(secreto, "[oculto]")
    texto = re.sub(r"(?i)[\w.+-]+@[\w.-]+\.[a-z]{2,}", "[correo oculto]", texto)
    texto = re.sub(r"(?i)\b(?:sk-(?:proj-)?|sb_(?:secret|publishable)_)[A-Za-z0-9_-]{16,}", "[clave oculta]", texto)
    texto = re.sub(r"\beyJ[\w-]+\.[\w-]+\.[\w-]+\b", "[token oculto]", texto)
    # Las rutas del equipo llevan el nombre de usuario.
    for ruta, alias in ((str(REPO), "."), (str(Path.home()), "~")):
        for variante in (ruta, ruta.replace("\\", "/"), ruta.replace("\\", "\\\\")):
            texto = texto.replace(variante, alias)
    return texto


def leer(caso):
    archivo = carpeta(caso) / "resultado.json"
    return json.loads(archivo.read_text(encoding="utf-8")) if archivo.is_file() else None


def pendiente(caso):
    actual = leer(caso)
    return not actual or actual.get("campaña") != CAMPANA["id"] or actual["estado"] == "NO EJECUTADO"


def guardar(caso, estado, obtenido, *, criterios=(), consola="", metricas=None, limpieza=None,
            evidencia=(), inicio=None, duracion_ms=None, entorno=None):
    from soporte.casos import CASOS

    ficha = CASOS[caso]
    registro = {
        "id": caso,
        "campaña": CAMPANA["id"],
        "entorno": entorno or ficha["entorno"],
        "revisión_pruebas": revision(),
        "revisión_despliegue": CAMPANA["revision_despliegue"] if ficha["entorno"] == "despliegue" else None,
        "inicio_utc": inicio,
        "duración_ms": duracion_ms,
        "salida": SALIDAS[estado],
        "estado": estado,
        "criterios": [{"criterio": nombre, "cumple": cumple} for nombre, cumple in criterios],
        "resultado_obtenido": redactar(obtenido),
        "métricas": metricas or {},
        "limpieza": limpieza or ficha["limpieza"],
        "evidencia": ["consola.txt", *evidencia],
    }
    destino = carpeta(caso)
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "resultado.json").write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8", newline="\n")
    encabezado = [
        f"Caso {caso} · campaña {CAMPANA['id']} · {registro['entorno']}",
        f"Revisión de pruebas: {registro['revisión_pruebas']}",
        f"Inicio UTC: {inicio or 'sin ejecución'}",
        f"Precondiciones: {ficha['precondiciones']}",
    ]
    cierre = [f"Estado: {estado} (salida {SALIDAS[estado]})", f"Limpieza: {registro['limpieza']}"]
    cuerpo = redactar(consola).rstrip() or registro["resultado_obtenido"]
    (destino / "consola.txt").write_text("\n".join([*encabezado, "", cuerpo, "", *cierre]) + "\n",
                                         encoding="utf-8", newline="\n")
    escribir_ficha(caso)
    return registro


def escribir_ficha(caso):
    from soporte.casos import CASOS

    ficha = CASOS[caso]
    _, tipo, area, titulo, severidad, *_ = MATRIZ[caso]
    resultado = leer(caso)
    enlaces = " · ".join(f"[{n}]({n})" for n in ["resultado.json", *resultado["evidencia"]])
    def lista(criterios):
        return "".join(
            f"\n- {'✔' if c['cumple'] else '✘' if c['cumple'] is False else '—'} {c['criterio']}"
            for c in criterios
        )

    criterios = lista(c for c in resultado["criterios"] if not c.get("extra"))
    extras = lista(c for c in resultado["criterios"] if c.get("extra"))
    if extras:
        criterios += "\n\nComprobaciones adicionales\n" + extras
    nota = resultado.get("nota_criterios")
    anterior = (f"\n\n[Resultado de {CAMPANA['campana_anterior']}]({ANTERIOR}/{tipo}/{caso}/resultado.json)."
                if resultado["campaña"] == CAMPANA["id"] else "")
    secciones = [
        ("Objetivo y trazabilidad",
         f"Tipo {tipo} · área {area} · severidad {severidad}.\n\n{ficha['requisito']}\n\n"
         f"Ejecuciones anteriores de este ID: [revisión histórica]({HISTORICA}/{tipo}/{caso})."
         if ficha["historico"] else
         f"Tipo {tipo} · área {area} · severidad {severidad}.\n\n{ficha['requisito']}\n\nCaso nuevo de esta campaña."),
        ("Entorno y precondiciones", f"**{ficha['entorno']}.** {ficha['precondiciones']}"),
        ("Escenario y entradas", ficha["escenario"]),
        ("Procedimiento y comando",
         (f"{ficha['procedimiento']}\n\nDesde la raíz:\n\n```powershell\n"
         f"backend/.venv/Scripts/python.exe pruebas/{tipo}/{caso}/ejecutar.py\n```")),
        ("Resultado esperado", ficha["esperado"] + (f"\n\n{nota}" if nota else "")),
        ("Riesgo y limpieza", f"Riesgo de ejecución {ficha['riesgo']}. {ficha['limpieza']}"),
        ("Resultado obtenido y evidencia",
         f"**{resultado['estado']}** · {resultado['resultado_obtenido']}\n{criterios}\n\n{enlaces}{anterior}"),
    ]
    texto = f"# {caso} {titulo}\n\n" + "\n\n".join(f"## {nombre}\n\n{cuerpo}" for nombre, cuerpo in secciones) + "\n"
    (carpeta(caso) / "README.md").write_text(texto, encoding="utf-8", newline="\n")


def indice():
    from soporte.casos import CASOS

    filas, cuenta, repeticiones = [], Counter(), Counter()
    estados = ("PASE", "FALLA", "OBSERVADO", "NO EJECUTADO")
    for caso in sorted(MATRIZ, key=lambda c: [int(p) for p in c.split(".")]):
        _, tipo, area, titulo, severidad, *_ = MATRIZ[caso]
        resultado = leer(caso)
        cuenta[tipo, resultado["estado"]] += 1
        detalle = resultado["resultado_obtenido"].replace("|", "\\|").replace("\n", " ")
        if resultado["campaña"] == CAMPANA["id"]:
            repeticiones[resultado["estado"]] += 1
        else:
            detalle = f"`{resultado['campaña']}` · {detalle}"
        filas.append(f"| [{caso}]({tipo}/{caso}/README.md) | {titulo} | {area} | {tipo} | "
                     f"{CASOS[caso]['entorno']} | {resultado['estado']} | {severidad} | {detalle} |")
    tipos = list(dict.fromkeys(fila[1] for fila in MATRIZ.values()))
    resumen = [f"| {t} | " + " | ".join(str(cuenta[t, e]) for e in estados)
               + f" | {sum(cuenta[t, e] for e in estados)} |" for t in tipos]
    totales = ", ".join(f"{sum(cuenta[t, e] for t in tipos)} {e}" for e in estados)
    (PRUEBAS / "README.md").write_text(
        "# Matriz de pruebas de Statia Platform\n\n"
        f"Campaña `{CAMPANA['id']}` · despliegue `{CAMPANA['revision_despliegue'][:7]}` de `develop` · "
        f"[plan](PLAN.md) · [estado y continuación](CONTINUAR.md) · [ejecuciones anteriores]({HISTORICA}).\n\n"
        f"**{len(MATRIZ)} casos** · {totales}.\n\n"
        f"En esta campaña se registraron **{sum(repeticiones.values())} resultados** "
        f"({', '.join(f'{repeticiones[e]} {e}' for e in estados)}). "
        f"Las demás filas conservan su evidencia de [la campaña anterior]({ANTERIOR}).\n\n"
        "| Tipo | PASE | FALLA | OBSERVADO | NO EJECUTADO | Total |\n| --- | ---: | ---: | ---: | ---: | ---: |\n"
        + "\n".join(resumen)
        + "\n\nPASE cumple todos los criterios. FALLA incumple al menos uno. OBSERVADO es evidencia parcial. "
        "NO EJECUTADO todavía no tiene ejecución en esta campaña. La severidad va de 1 (crítica) a 2 (acotada).\n\n"
        "| Caso | Caso de uso | Área | Tipo | Entorno | Estado | Severidad | Resultado |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n" + "\n".join(filas) + "\n",
        encoding="utf-8", newline="\n",
    )
