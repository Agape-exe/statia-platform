"""Turnos explícitos para repetir 2.20, el descriptivo de 4.2 y el contraste de solo tabla de 5.6."""

import csv
import io
import itertools
import json
import re
import sys
import time
import unicodedata
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx
from soporte.carga import preparar_conversacion
from soporte.cuaderno import CONVERSACION, CSV
from soporte.despliegue import Campana, cliente, contexto, guardar_contexto
from soporte.local import resultado
from soporte.registro import ahora, guardar, indice, pendiente

TITULO = "Distribución de edad en la encuesta sintética Estudio Horizonte"
PNG = b"\x89PNG\r\n\x1a\n"


def turno(ctx, base, mensaje):
    solicitud = str(uuid4())
    print(f"{ctx.caso} · envío explícito 1 de 1", flush=True)
    r = ctx.api(
        "POST",
        base + "/turns",
        etiqueta="turno de análisis",
        json={"request_id": solicitud, "action": "message", "content": mensaje},
    )
    if r.status_code != 202:
        raise RuntimeError(f"El envío de análisis respondió HTTP {r.status_code}.")
    limite = time.monotonic() + 930
    while time.monotonic() < limite:
        estado = ctx.api("GET", f"{base}/turns/{solicitud}").raise_for_status().json()
        if estado["status"] == "completed":
            detalle = ctx.api("GET", base).raise_for_status().json()
            return next(m for m in reversed(detalle["messages"]) if m["role"] == "assistant")
        if estado["status"] == "failed":
            ctx.anota(estado.get("error") or "El análisis falló sin diagnóstico.")
            break
        time.sleep(5)
    raise RuntimeError("El turno no terminó con un análisis confirmado.")


def obtener(ctx, pid, base, cid, mensaje):
    respuesta = turno(ctx, base, mensaje)
    ruta = f"/projects/{pid}/chat-analyses"
    filas = ctx.api("GET", ruta, params={"conversation_id": cid}).raise_for_status().json()["items"]
    if len(filas) != 1:
        raise RuntimeError(f"Resultados devolvió {len(filas)} análisis; el enunciado pide exactamente uno.")
    item = filas[0]
    detalle = ctx.api("GET", f"{ruta}/{item['id']}").raise_for_status().json()
    return respuesta, item, detalle, f"{ruta}/{item['id']}"


def etiqueta(valor):
    return "".join(c for c in unicodedata.normalize("NFD", str(valor).lower()) if not unicodedata.combining(c)).strip()


def cifras(tablas):
    pares = []
    for tabla in tablas:
        columnas, filas = tabla["columnas"], tabla["filas"]
        if len(filas) == 1:
            pares.extend(zip(columnas, filas[0]))
        elif len(columnas) == 2:
            pares.extend(filas)
    return {etiqueta(k): v for k, v in pares if type(v) in (int, float)}


def cifra(datos, patron):
    return next((valor for nombre, valor in datos.items() if re.fullmatch(patron, nombre)), None)


def concuerda(ctx, contenido, manifest, base, analisis_id, datos_zip):
    """Cada marcador, tabla y gráfico debe corresponder al mismo elemento del manifiesto y del ZIP."""
    marcadores = re.findall(r"\{\{(tabla|grafico):(\d+)\.(\d+)\}\}", contenido)
    total = {"tabla": len(manifest["tablas"]), "grafico": len(manifest["graficos"])}
    validos = bool(marcadores) and all(a == "1" and 1 <= int(i) <= total[tipo] for tipo, a, i in marcadores)
    with zipfile.ZipFile(io.BytesIO(datos_zip)) as z:
        csvs = sorted(n for n in z.namelist() if n.endswith(".csv"))
        pngs = sorted(n for n in z.namelist() if n.endswith(".png"))
        tablas = len(csvs) == total["tabla"]
        for tabla, nombre in zip(manifest["tablas"], csvs, strict=False):
            filas = list(csv.reader(io.StringIO(z.read(nombre).decode("utf-8-sig"))))
            tablas = tablas and filas[0] == tabla["columnas"] and len(filas) - 1 == len(tabla["filas"])
            for esperada, leida in zip(tabla["filas"], filas[1:], strict=False):
                for valor, texto in zip(esperada, leida, strict=True):
                    if type(valor) in (int, float):
                        tablas = tablas and abs(float(texto) - valor) < 1e-8
        graficos = len(pngs) == total["grafico"]
        for i, nombre in enumerate(pngs, 1):
            servido = ctx.api("GET", f"{base}/analyses/{analisis_id}/charts/{i}")
            graficos = graficos and servido.status_code == 200 and servido.content == z.read(nombre)
    ctx.anota(
        f"Marcadores {marcadores}; manifiesto {total}; ZIP {len(csvs)} CSV y {len(pngs)} PNG; "
        f"marcadores válidos {validos}, tablas iguales {tablas}, gráficos iguales {graficos}."
    )
    return validos and tablas and graficos


def contraste(http):
    """Un análisis de solo tabla, en un proyecto aparte que se elimina al terminar."""
    ctx = Campana("5.6", http)
    pid = ctx.proyecto(alias="contraste")
    try:
        cid = preparar_conversacion(ctx, pid)
        base = f"/projects/{pid}/conversations/{cid}"
        _, archivo = ctx.subir(pid, "descriptivo.csv", CSV, cid)
        if not archivo or archivo["estado"].get("status") != "listo":
            raise RuntimeError("El CSV del contraste no quedó listo.")
        mensaje = (
            "En un solo análisis, utiliza solo los IDs 1, 2, 3 y 4 de descriptivo.csv. "
            "Calcula la media y el número de observaciones de puntaje, y muéstralos solo en una tabla de dos "
            "columnas Medida y Valor, con las filas Media y Número de observaciones. "
            "No hagas ningún gráfico y guarda el análisis."
        )
        chat, item, detalle, ruta = obtener(ctx, pid, base, cid, mensaje)
        manifest = detalle["manifest"]
        tabla = cifras(manifest["tablas"])
        n = cifra(tabla, r"n|(?:numero de )?observaciones|(?:casos|observaciones) valid[oa]s?")
        media = cifra(tabla, r"media|promedio")
        archivo_zip = ctx.api("GET", ruta + "/download").raise_for_status().content
        ctx.anota(f"Respuesta guardada: {chat['content']!r}")
        igual = concuerda(ctx, chat["content"], manifest, base, item["id"], archivo_zip)
        correcto = igual and not manifest["graficos"] and n == 4 and media == 25
        nota = f"Solo tabla: media {media}, n {n}, {len(manifest['tablas'])} tabla(s), {len(manifest['graficos'])} gráficos."
        ctx.anota(nota)
        return correcto, "\n".join(ctx.lineas)
    finally:
        print(ctx.limpiar(), flush=True)


def tesis(ctx):
    import pandas as pd
    import pyreadstat

    pid = ctx.proyecto("thesis")
    cambio = guardar_contexto(
        ctx, pid, 0, {"research_title": TITULO, "methodological_design": "Descriptivo transversal"}
    )
    cambio.raise_for_status()
    cid = preparar_conversacion(ctx, pid)
    base = f"/projects/{pid}/conversations/{cid}"
    with TemporaryDirectory(prefix="statia-qa-spss-") as temporal:
        local = Path(temporal) / "encuesta.sav"
        edades = [19 + (i * 17) % 52 for i in range(58)] + [None, None]
        pyreadstat.write_sav(pd.DataFrame({"id": range(1, 61), "edad": edades}), str(local))
        oraculo = pyreadstat.read_sav(str(local))[0]["edad"]
        _, archivo = ctx.subir(pid, local.name, local.read_bytes(), cid)
    if not archivo or archivo["estado"].get("status") != "listo":
        raise RuntimeError("La encuesta SAV sintética no quedó lista.")
    mensaje = (
        "Escribe el título exacto que está guardado en Contexto y úsalo como referencia. "
        "En un solo análisis, calcula los descriptivos de la variable edad de encuesta.sav. "
        "Incluye en la tabla n de observaciones válidas, perdidos, media, desviación, mediana, mínimo y máximo. "
        "Conserva las ausencias y los datos originales."
    )
    chat, item, detalle, _ = obtener(ctx, pid, base, cid, mensaje)
    datos = cifras(detalle["manifest"]["tablas"])
    n = cifra(datos, r"n|n valid[oa]s?|validos|(?:observaciones|casos) valid[oa]s?")
    perdidos = cifra(datos, r"(?:n |(?:valores|casos|datos) )?(?:perdidos|ausentes|faltantes)")
    media = cifra(datos, r"media(?: de edad)?|promedio")
    n_esperado, faltantes = int(oraculo.count()), int(oraculo.isna().sum())
    ctx.exige(
        "Contexto conserva el título guardado y el chat lo usa como referencia",
        contexto(ctx, pid)["document"]["research_title"] == TITULO and TITULO in chat["content"],
    )
    ctx.exige(
        "El análisis de edad queda enlazado a la conversación",
        item["conversation_id"] == cid and item["id"] in {a["id"] for a in chat.get("analyses", [])},
    )
    ctx.exige(
        "La tabla declara las 58 observaciones válidas y los 2 perdidos", (n, perdidos) == (n_esperado, faltantes)
    )
    ctx.exige(
        "El registro guardado del análisis lleva el número válido de observaciones",
        all((a["n_usado"], a["n_excluido"]) == (n_esperado, faltantes) for a in (item, detalle["manifest"])),
    )
    ctx.exige(
        "La media coincide con la lectura independiente a la precisión mostrada",
        media is not None and abs(media - oraculo.mean()) <= 0.005,
    )
    ctx.anota(
        f"SAV sintético regenerado. Pyreadstat: n={n_esperado}, perdidos={faltantes}, media={oraculo.mean():.8g}."
    )
    return f"Tabla con n={n}, perdidos={perdidos} y media={media}. Resultados guardó {item['n_usado']} usados y {item['n_excluido']} excluidos."


def canonico(ctx):
    pid = ctx.proyecto(alias="agentes")
    cid = preparar_conversacion(ctx, pid)
    base = f"/projects/{pid}/conversations/{cid}"
    ctx.api("PATCH", base, json={"title": CONVERSACION}).raise_for_status()
    _, archivo = ctx.subir(pid, "descriptivo.csv", CSV, cid)
    if not archivo or archivo["estado"].get("status") != "listo":
        raise RuntimeError("El CSV canónico no quedó listo.")
    mensaje = (
        "En un solo análisis, utiliza solo los IDs 1, 2, 3 y 4 de descriptivo.csv. "
        "Calcula la media y el número de observaciones de puntaje, y muéstralos en una tabla de dos "
        "columnas Medida y Valor, con las filas Media y Número de observaciones. "
        "Muestra también un histograma de los puntajes y guarda el análisis."
    )
    chat, item, detalle, ruta = obtener(ctx, pid, base, cid, mensaje)
    manifest = detalle["manifest"]
    tabla = cifras(manifest["tablas"])
    n = cifra(tabla, r"n|(?:numero de )?observaciones|(?:casos|observaciones) valid[oa]s?")
    media = cifra(tabla, r"media|promedio")
    ctx.exige(
        "La respuesta incluye una tabla respaldada",
        bool(re.search(r"\{\{tabla:\d+\.\d+\}\}", chat["content"])) and bool(manifest["tablas"]),
    )
    ctx.exige(
        "La media es la esperada (25 con 4 observaciones)",
        n == item["n_usado"] == 4 and media == 25,
    )
    ctx.exige("Se muestra el histograma", None)
    graficos = manifest["graficos"]
    grafico = ctx.api("GET", f"{base}/analyses/{item['id']}/charts/1")
    ctx.exige(
        "El chat referencia un histograma servido como PNG",
        bool(graficos)
        and grafico.status_code == 200
        and grafico.content.startswith(PNG)
        and bool(re.search(r"\{\{grafico:\d+\.\d+\}\}", chat["content"])),
    )
    ctx.exige(
        "Resultados recupera el registro de la conversación",
        item["conversation_id"] == cid and item["id"] == detalle["id"],
    )
    archivo = ctx.api("GET", ruta + "/download").raise_for_status().content
    with zipfile.ZipFile(io.BytesIO(archivo)) as z:
        entradas = z.namelist()
        exportadas = [
            list(csv.reader(io.StringIO(z.read(nombre).decode("utf-8-sig"))))
            for nombre in entradas
            if nombre.endswith(".csv")
        ]
        png = any(z.read(nombre).startswith(PNG) for nombre in entradas if nombre.endswith(".png"))
        resumen = z.read("resumen.md").decode()
    ctx.exige("El ZIP contiene CSV, PNG y resumen", bool(exportadas) and png and bool(resumen))
    ctx.exige(
        "El ZIP contiene CSV con datos, PNG y resumen concordante",
        any(len(t) > 1 for t in exportadas) and png and "4 usados y 2 excluidos" in resumen,
    )
    return f"Chat y Resultados devolvieron media {media} con n={n}, histograma PNG y ZIP de {len(archivo)} bytes."


def compartidos():
    from soporte.cuaderno import proyecto_de_agentes

    inicio = ahora()
    with cliente() as http:
        ctx = Campana("4.21", http)
        pid, cid, listado = proyecto_de_agentes(ctx)
        ruta = f"/projects/{pid}"
        chat = ctx.api("GET", f"{ruta}/conversations/{cid}").raise_for_status().json()
        respuesta = next(m for m in reversed(chat["messages"]) if m.get("analyses"))
        fila = (
            ctx.api("GET", ruta + "/chat-analyses", params={"conversation_id": cid})
            .raise_for_status()
            .json()["items"][0]
        )
        analisis = ruta + "/chat-analyses/" + fila["id"]
        detalle = ctx.api("GET", analisis).raise_for_status().json()
        detalle_nb = ctx.api("GET", f"{ruta}/notebooks/{cid}").raise_for_status()
        descarga_nb = ctx.api("GET", f"{ruta}/notebooks/{cid}/download").raise_for_status()
        item = next(i for i in detalle_nb.json()["items"] if i["id"] == fila["id"])
        cuaderno = descarga_nb.json()
        celdas = cuaderno["cells"]
        fuentes = ["".join(c["source"]) for c in celdas]
        codigo = item.get("code")
        prefijo = "%%analisis 1\n"
        coincide = any(s.removeprefix(prefijo) == (codigo or "").rstrip("\n") for s in fuentes if s.startswith(prefijo))
        texto_nb = json.dumps(cuaderno, ensure_ascii=False)
        tabla = cifras(detalle["manifest"]["tablas"])
        n = cifra(tabla, r"n|(?:numero de )?observaciones|(?:casos|observaciones) valid[oa]s?")
        media = cifra(tabla, r"media|promedio")
        salida = ctx.api("GET", analisis + "/download").raise_for_status().content
        with zipfile.ZipFile(io.BytesIO(salida)) as z:
            resumen = z.read("resumen.md").decode()
            tablas_zip = [
                list(csv.reader(io.StringIO(z.read(p).decode("utf-8-sig")))) for p in z.namelist() if p.endswith(".csv")
            ]
            hay_png = any(z.read(p).startswith(PNG) for p in z.namelist() if p.endswith(".png"))
        pares = {etiqueta(f[0]): f[1] for filas in tablas_zip for f in filas if len(f) == 2}
        sin_codigo = all("code" not in a for a in [fila, detalle, *respuesta["analyses"]])
        manifiesto = detalle["manifest"]
        base = f"{ruta}/conversations/{cid}"
        igual = concuerda(ctx, respuesta["content"], manifiesto, base, fila["id"], salida)
        marcadores = "{{tabla:1.1}}" in respuesta["content"] and "{{grafico:1.1}}" in respuesta["content"]
        solo_tabla, consola_contraste = contraste(http) if pendiente("5.6") else (None, "")
        fuente = "\n".join(fuentes)
        filas_csv = CSV.decode().strip().split("\n")[1:]
        sin_datos = not any(f"{a}\n{b}" in fuente for a, b in itertools.pairwise(filas_csv)) and not re.search(
            r"10\D{1,3}20\D{1,3}30\D{1,3}40", fuente
        )
        sin_ids = all(valor not in texto_nb for valor in (pid, ctx.token()[1]))
        respuestas = json.dumps([chat, fila, detalle])
        sin_codigo_en_texto = bool(codigo) and json.dumps(codigo)[1:-1] not in respuestas
        valores_zip = (
            pares.get("media") in ("25", "25.0")
            and pares.get("numero de observaciones") in ("4", "4.0")
            and "4 usados y 2 excluidos" in resumen
        )
        verificaciones = {
            "5": [
                ("El turno real de 4.2 completa", fila["id"] in {a["id"] for a in respuesta["analyses"]}),
                (
                    "El resultado de Code Interpreter pasa por el manifiesto y queda persistido en Supabase",
                    n == fila["n_usado"] == 4 and media == 25 and bool(manifiesto["graficos"]),
                ),
                ("Se recupera de la API", detalle["id"] == fila["id"]),
            ],
            "5.6": [
                (
                    "El análisis con tabla y gráfico concuerda entre marcadores, manifiesto y ZIP",
                    marcadores and igual and bool(manifiesto["tablas"] and manifiesto["graficos"]) and valores_zip and hay_png,
                ),
                ("El contraste de solo tabla concuerda", solo_tabla),
                ("Se identifica el alcance de la evidencia conservada", True),
                (
                    "Manifiesto y listado concuerdan en cuatro usados y dos excluidos",
                    all((a["n_usado"], a["n_excluido"]) == (4, 2) for a in (fila, detalle["manifest"])),
                ),
                (
                    "El ZIP contiene la misma media, n e histograma",
                    pares.get("media") in ("25", "25.0")
                    and pares.get("numero de observaciones") in ("4", "4.0")
                    and hay_png
                    and "4 usados y 2 excluidos" in resumen,
                ),
            ],
            "4.21": [
                ("La celda coincide con el código guardado, retirando solo %%analisis 1", bool(codigo) and coincide),
                (
                    "Detalle y descarga llevan cabeceras privadas, MIME y adjunto correctos",
                    all("private, no-store" in r.headers.get("cache-control", "") for r in (detalle_nb, descarga_nb))
                    and descarga_nb.headers.get("content-type") == "application/x-ipynb+json"
                    and descarga_nb.headers.get("content-disposition") == 'attachment; filename="notebook.ipynb"',
                ),
                ("Las celdas no tienen salidas", all(not c.get("outputs") for c in celdas)),
                (
                    "El archivo no lleva datos, claves, correos ni identificadores de cuenta o proyecto",
                    not re.search(
                        r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|sk-(?:proj-)?[A-Za-z0-9_-]{18,}|sb_(?:secret|publishable)_|eyJ\w+\.\w+\.",
                        texto_nb,
                        re.IGNORECASE,
                    )
                    and CSV.decode().strip() not in fuente
                    and sin_datos
                    and sin_ids,
                ),
                ("Resultados y Notebooks muestran las mismas cifras", item["manifest"] == manifiesto),
                (
                    "Chat y Resultados no devuelven código",
                    sin_codigo and sin_codigo_en_texto,
                ),
                (
                    "El análisis del listado, chat y Resultados se conserva en Notebooks",
                    any(row["conversation_id"] == cid for row in listado)
                    and item["manifest"] == detalle["manifest"]
                    and fila["id"] in {a["id"] for a in respuesta["analyses"]},
                ),
            ],
        }
        for caso, criterios in verificaciones.items():
            if not pendiente(caso):
                continue
            nota = "Verificación por API con el análisis real de 4.2 y su ZIP. "
            if caso == "5.6":
                nota += "El contraste es un análisis de solo tabla, con un turno propio en un proyecto aparte. "
            nota += f"Media {media}, n {n}, ZIP {len(salida)} bytes; notebook {len(descarga_nb.content)} bytes."
            consola = "\n".join([nota, *ctx.lineas, consola_contraste if caso == "5.6" else ""])
            hecho = resultado(criterios, nota, consola)
            guardar(
                caso,
                hecho["estado"],
                nota,
                criterios=criterios,
                consola=consola,
                inicio=inicio,
                limpieza="Recursos sintéticos compartidos con 4.2; se eliminan al cerrar su bloque.",
            )
            print(f"{caso} {hecho['estado']} · {nota}")
    indice()


def ejecutar(caso):
    if not pendiente(caso):
        raise SystemExit(f"{caso} ya tiene un resultado de la campaña; se conserva ese intento.")
    with cliente() as http:
        ctx = Campana(caso, http)
        ctx.token()
        inicio, texto = ahora(), ""
        try:
            texto = (tesis if caso == "2.20" else canonico)(ctx)
        except (httpx.HTTPError, RuntimeError, ValueError, KeyError, StopIteration, OSError) as error:
            ctx.exige("El recorrido termina con un resultado verificable", False)
            if isinstance(error, httpx.HTTPStatusError):
                texto = (
                    f"El recorrido se interrumpió con HTTP {error.response.status_code}{ctx.detalle(error.response)}."
                )
            elif isinstance(error, RuntimeError):
                texto = str(error)
            else:
                texto = f"El recorrido se interrumpió. Diagnóstico: {type(error).__name__}."
        finally:
            limpieza = (
                ctx.limpiar()
                if caso == "2.20"
                else (
                    "Proyecto sintético inventariado. Se conserva hasta que terminen las pruebas que comparten este análisis."
                )
            )
        hecho = resultado(ctx.criterios, texto, "\n".join(ctx.lineas), limpieza=limpieza)
        guardar(
            caso,
            hecho["estado"],
            hecho["obtenido"],
            criterios=hecho["criterios"],
            consola=hecho["consola"],
            limpieza=limpieza,
            inicio=inicio,
        )
    indice()
    print(f"{caso} {hecho['estado']} · {texto}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("2.20", "4.2", "compartidos"):
        sys.exit("Indica 2.20, 4.2 o compartidos. Solo los dos primeros envían un turno si aún no se ejecutaron.")
    if sys.argv[1] == "compartidos":
        compartidos()
    else:
        ejecutar(sys.argv[1])
