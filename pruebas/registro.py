"""Materializa la matriz del taller y registra la evidencia por caso."""

import json
import re
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
REPO = RAIZ.parent
MATRIZ = {f[0]: f for f in json.loads((RAIZ / "matriz.json").read_text(encoding="utf-8"))}
FECHA = "9 de diciembre de 2026 (Lima)"
PENDIENTE = "Sin ejecución registrada."


def carpeta(caso):
    return RAIZ / MATRIZ[caso][1] / caso


def guardar(caso, estado, detalle, evidencia=None):
    fila = {"estado": estado, "detalle": detalle}
    if evidencia:
        fila["evidencia"] = evidencia
    archivo = carpeta(caso) / "resultado.json"
    archivo.write_text(json.dumps(fila, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{caso} {estado} · {detalle}", flush=True)


def leer(caso):
    archivo = carpeta(caso) / "resultado.json"
    if archivo.exists():
        return json.loads(archivo.read_text(encoding="utf-8"))
    return {"estado": "NO EJECUTADO", "detalle": PENDIENTE}


def redactar(texto, secretos=()):
    for secreto in sorted({s for s in secretos if len(s) >= 3}, key=len, reverse=True):
        texto = texto.replace(secreto, "[oculto]")
    texto = re.sub(r"(?i)[\w.+-]+@[\w.-]+\.[a-z]{2,}", "[correo oculto]", texto)
    texto = re.sub(r"(?i)\b(?:sk-(?:proj-)?|sb_(?:secret|publishable)_)[A-Za-z0-9_-]{16,}", "[clave oculta]", texto)
    return re.sub(r"\beyJ[\w-]+\.[\w-]+\.[\w-]+\b", "[token oculto]", texto)


def generar(actualizar=(), ejecutor="ejecutar"):
    filas = []
    distribucion = Counter()
    for caso, tipo, modulo, titulo, severidad, escenario, esperado in MATRIZ.values():
        destino = carpeta(caso)
        resultado = leer(caso)
        distribucion[tipo, resultado["estado"]] += 1
        detalle = resultado["detalle"].replace("|", "\\|")
        filas.append(
            f"| [{caso}]({tipo}/{caso}/README.md) | {titulo} | {modulo} | {tipo} | "
            f"{resultado['estado']} | {severidad} | {detalle} |"
        )
        if caso not in actualizar:
            continue
        destino.mkdir(parents=True, exist_ok=True)
        script = destino / "ejecutar.py"
        argumentos = ", *sys.argv[1:]" if ejecutor in {"taller_chat2", "taller_chat3"} else ""
        script.write_text(
            '"""Ejecuta este caso desde el taller."""\n\n'
            "import sys\nfrom pathlib import Path\n\n"
            "sys.path.insert(0, str(Path(__file__).resolve().parents[2]))\n"
            f"from {ejecutor} import main\n\n"
            f'if __name__ == "__main__":\n    main(["{caso}"{argumentos}])\n',
            encoding="utf-8",
            newline="\n",
        )
        enlaces = [f"[{nombre}]({nombre})" for nombre in resultado.get("evidencia", [])]
        if (destino / "cobertura.json").is_file():
            enlaces.append("[Líneas y ramas por archivo en JSON](cobertura.json)")
        enlace = " · ".join(enlaces) if enlaces else "Sin archivo de evidencia."
        (destino / "README.md").write_text(
            f"# {caso} {titulo}\n\n"
            f"- **Tipo** · {tipo}\n- **Área** · {modulo}\n- **Severidad** · {severidad}\n\n"
            f"## Escenario, datos de entrada y entorno\n\n{escenario}\n\n"
            f"## Salida esperada\n\n{esperado}\n\n"
            f"## Resultado y estado final\n\n**{resultado['estado']}** · {resultado['detalle']}\n\n"
            f"{enlace}\n\n"
            "## Procedimiento\n\nEjecutar `ejecutar.py` con el Python de `backend/.venv`. "
            "La [matriz](../../README.md) describe los requisitos de ejecución.\n",
            encoding="utf-8",
        )
    estados = ("PASE", "OBSERVADO", "FALLA", "NO EJECUTADO")
    tipos = list(dict.fromkeys(fila[1] for fila in MATRIZ.values()))
    resumen = [
        "| Tipo | PASE | OBSERVADO | FALLA | NO EJECUTADO | Total |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for tipo in tipos:
        cantidades = [distribucion[tipo, estado] for estado in estados]
        resumen.append(f"| {tipo} | " + " | ".join(map(str, [*cantidades, sum(cantidades)])) + " |")
    totales = ", ".join(f"{sum(distribucion[tipo, estado] for tipo in tipos)} {estado}"
                        for estado in estados)
    (RAIZ / "README.md").write_text(
        "# Matriz de pruebas de Statia Platform\n\n"
        f"- **Plan** · Taller integrador, sprint de validación\n- **Fecha** · {FECHA}\n"
        "- **Autoría del repositorio** · Melissa Yengle (Agape-exe)\n"
        "- **Base** · `55bc612` de `develop`\n- **Rama** · `test/taller-integrador`\n\n"
        f"**{len(MATRIZ)} casos** · {totales}.\n\n"
        + "\n".join(resumen) + "\n\n"
        "Los identificadores continúan la numeración de los cinco grupos de la plantilla. "
        "PASE indica que se observó lo esperado. OBSERVADO indica un resultado distinto o una "
        "ejecución parcial con hallazgos. FALLA indica un criterio incumplido. "
        "NO EJECUTADO identifica un prerrequisito faltante. "
        "La severidad representa el impacto de un posible fallo: 1 crítica para el flujo o el aislamiento, "
        "2 importante con alcance acotado. La plantilla muestra números del 1 al 4 sin definir el orden.\n\n"
        "| Caso | Caso de uso | Área | Tipo | Estado | Severidad | Comentarios |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n" + "\n".join(filas) +
        "\n\n## Alcance y repetición\n\n"
        "Las pruebas se ejecutan en Windows con Python 3.12, Node 24 y, para el navegador, Playwright con Edge. "
        "Los casos aislados usan componentes reales de Statia y dobles cuando corresponde. "
        "Los casos de integración remota usan solo las cuentas de pruebas desde la aplicación local. "
        "La carga se limita a datos locales y rutas sin IA. Véase [CONTINUAR.md](CONTINUAR.md) para el resultado del entorno, "
        "las comprobaciones de entrega, el consumo de Terra y los pendientes.\n\n"
        "Desde la raíz, ejecutar el `ejecutar.py` de la ficha con `backend/.venv/Scripts/python.exe`. "
        "La ampliación del primer bloque admite `pruebas/taller_ampliacion.py <caso>` y "
        "`pruebas/taller_ampliacion.py --actualizar-fichas` para trasladar sus resultados al índice. "
        "Para el segundo bloque usar `pruebas/taller_chat2.py <caso>` y `--actualizar-fichas`. "
        "El cierre se ejecuta con `pruebas/taller_chat3.py 5.7 5.8 5.9 4.12 4.13 --autorizar-turno`. "
        "Para repetir filtro y recarga de 4.12 sin IA, usar `pruebas/taller_chat3.py 4.12 --completar-filtro`. "
        "El ejecutor reutiliza el manifiesto verificado de 5.8 como dato de prueba en un proyecto temporal. "
        "Los recorridos de IA requieren `--autorizar-turno` y consultan el presupuesto antes de enviar. "
        "Si Playwright está en `backend/.venv/taller-deps`, definir "
        "`$env:PYTHONPATH = (Resolve-Path backend/.venv/taller-deps).Path` desde PowerShell. "
        "Los runners de Node requieren sus dependencias instaladas. Para 3.1 y los casos en navegador, "
        "instalar `coverage`, `playwright` y `python-docx` en el entorno de pruebas o en `backend/.venv/taller-deps`. "
        "La opción `--vivo` inicia una API y un frontend efímeros y ejecuta los recorridos en navegador como grupo. "
        "Usa `STATIA_TEST_EMAIL` en el entorno o en `backend/.env` y `STATIA_TEST_PASSWORD` en ese archivo ignorado. "
        "Para 2.4 usa además `STATIA_RLS_EMAIL` y `STATIA_RLS_PASSWORD` en el mismo archivo. "
        "El registro acumulado contiene los envíos autorizados. Las consolas de cada ficha registran los intentos "
        "interceptados antes de FastAPI.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    generar()
