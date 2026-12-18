"""Entrada común de los casos: ejecuta, registra y devuelve 0 PASE, 1 FALLA, 2 OBSERVADO o 3 NO EJECUTADO.

Un caso con resultado en la campaña actual no se vuelve a ejecutar: se conserva la primera observación.
Los casos manuales o de navegador reciben por la entrada estándar un JSON con lo observado:
{"criterios": [["texto", true]], "obtenido": "...", "consola": "..."}
"""

import json
import sys
from time import monotonic

from soporte.casos import CASOS
from soporte.registro import SALIDAS, ahora, guardar, indice, leer, pendiente


def main(caso):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ficha = CASOS[caso]
    if ficha.get("autorizacion_openai") and "--autorizo-openai" not in sys.argv:
        print(f"{caso} NO EJECUTADO: requiere permiso explícito y --autorizo-openai.")
        raise SystemExit(SALIDAS["NO EJECUTADO"])
    if not pendiente(caso):
        anterior = leer(caso)
        print(f"{caso} ya tiene resultado en esta campaña: {anterior['estado']} · {anterior['resultado_obtenido']}")
        raise SystemExit(anterior["salida"])
    inicio, reloj = ahora(), monotonic()
    if ficha["entorno"] == "local/CI":
        from soporte.local import LOCAL_METODOS
        hecho = LOCAL_METODOS(caso)
    else:
        hecho = despliegue(caso, ficha)
    if hecho is None:
        print(f"{caso} NO EJECUTADO: falta un prerrequisito.\n{ficha['precondiciones']}\n{ficha['procedimiento']}")
        raise SystemExit(SALIDAS["NO EJECUTADO"])
    registro = guardar(caso, hecho["estado"], hecho["obtenido"], criterios=hecho["criterios"],
                       consola=hecho.get("consola", ""), metricas=hecho.get("metricas"),
                       evidencia=hecho.get("evidencia", ()), limpieza=hecho.get("limpieza"), inicio=inicio,
                       duracion_ms=round((monotonic() - reloj) * 1000))
    indice()
    print(f"{caso} {registro['estado']} · {registro['resultado_obtenido']}")
    raise SystemExit(registro["salida"])


def despliegue(caso, ficha):
    if ficha["modo"] == "carga":
        from soporte.carga import CARGA

        return CARGA[caso](caso)
    if ficha["modo"] == "api":
        from soporte.despliegue import API

        return API[caso](caso) if caso in API else None
    if ficha["modo"] == "navegador" and ficha.get("selenium"):
        from soporte.recorridos import ejecutar

        return ejecutar(caso)
    print(f"Procedimiento ({ficha['modo']}): {ficha['procedimiento']}\nResultado esperado: {ficha['esperado']}")
    texto = "" if sys.stdin.isatty() else sys.stdin.buffer.read().decode("utf-8-sig").strip()
    if not texto:
        return None
    from soporte.local import resultado

    observado = json.loads(texto)
    return resultado([tuple(c) for c in observado["criterios"]], observado["obtenido"], observado.get("consola", ""),
                     metricas=observado.get("metricas"), limpieza=observado.get("limpieza"))
