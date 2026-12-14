"""Lleva al Informe Capstone los resultados finales de las pruebas sin regenerar el resto del documento.

    python pruebas/documentos/capstone.py <informe anterior.docx> <salida.docx> <gráfico.png> --capturas <carpeta>

El informe de entrada es la versión de la campaña C1 (respaldada en «anteriores»): no se puede aplicar dos veces.
El gráfico lo dibuja antes `grafico.py` con el mismo recuento. Los índices se actualizan después en Word.
"""

import argparse
import copy
import re
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from fuentes import (
    FECHA,
    INFORMES,
    REPO,
    RESPONSABLE,
    TIPOS,
    cargar_casos,
    contar,
    privado,
    ruta_captura,
)
from informes import coma, mib, p95_maximo
from PIL import Image, ImageDraw, ImageFont
from textos import CORREGIDOS, SALVEDADES

NOMBRE_ANTERIOR = "Andrea Melissa Yengle Morillas"
EFECTOS = {
    "2.20": "Resultados y la tabla coinciden: 58 usados y 2 excluidos",
    "3.14": "La subida responde 422 y no queda ningún archivo",
    "3.15": "La subida responde 422 y no queda ningún archivo",
    "4.16": "Con 50 usuarios virtuales, p95 de las páginas de registros de 437 ms",
    "5.6": "La respuesta, el resultado guardado y el ZIP coinciden",
    "4.4": "93,6 MiB de máximo muestreado",
    "4.17": "198,0 MiB de máximo muestreado",
}

# Rutas que el informe anterior contaba y módulos de la API que todavía no existían.
RUTAS_ANTES = 42
MODULOS_NUEVOS = (("notebooks", "Notebooks con el código de los análisis y su descarga"),
                  ("projects", "Eliminación de los archivos privados antes de borrar el proyecto"))


def rutas_api():
    """Rutas declaradas en cada módulo de backend/app/api."""
    decorador = re.compile(r"^@router\.(?:get|post|put|patch|delete)\(", re.M)
    return {ruta.stem: n for ruta in sorted((REPO / "backend/app/api").glob("*.py"))
            if (n := len(decorador.findall(ruta.read_text(encoding="utf-8"))))}


def figura_backend(datos, lineas):
    """Reescribe la lista de módulos de api/ en la Figura 5; el resto del dibujo queda igual."""
    fuente = ImageFont.truetype(next((REPO / "backend/.venv").rglob("DejaVuSans.ttf")), 20.8)
    with Image.open(BytesIO(datos)) as original:
        imagen = original.convert("RGB")
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rectangle((60, 80, 1126, 145), fill="white")
    for i, linea in enumerate(lineas):
        dibujo.text((imagen.width / 2, 95 + 32 * i), linea, font=fuente, fill="#1f1f1f", anchor="mm")
    salida = BytesIO()
    imagen.save(salida, "PNG")
    return salida.getvalue()


def sustituir(parrafo, antes, despues):
    """Cambia una frase repartida en varios tramos sin perder el formato de los demás."""
    tramos = parrafo.runs
    completo = "".join(t.text for t in tramos)
    inicio = completo.index(antes)
    fin, posicion, puesto = inicio + len(antes), 0, False
    for tramo in tramos:
        desde, hasta = posicion, posicion + len(tramo.text)
        posicion = hasta
        if hasta <= inicio or desde >= fin:
            continue
        izquierda = tramo.text[: max(0, inicio - desde)]
        derecha = tramo.text[max(0, fin - desde):] if fin < hasta else ""
        tramo.text = izquierda + ("" if puesto else despues) + derecha
        puesto = True


def reescribir(parrafo, texto):
    privado(texto, "Capstone")
    primero, *resto = parrafo.runs
    primero.text = texto
    for tramo in resto:
        tramo.text = ""


def frase(parrafo, texto):
    """Reescribe una viñeta: conserva su marca y deja el texto en un solo tramo."""
    sustituir(parrafo, parrafo.text.split("\t", 1)[1], privado(texto, "Capstone"))


def celda(c, texto):
    privado(texto, "Capstone")
    p, *resto = c.paragraphs
    for sobrante in resto:
        sobrante._p.getparent().remove(sobrante._p)
    if p.runs:
        reescribir(p, texto)
    else:
        p.add_run(texto)


def filas(tabla, datos):
    """Deja la tabla con su encabezado y exactamente estas filas, con el formato de la última."""
    while len(tabla.rows) - 1 < len(datos):
        tabla._tbl.append(copy.deepcopy(tabla.rows[-1]._tr))
    while len(tabla.rows) - 1 > len(datos):
        tabla._tbl.remove(tabla.rows[-1]._tr)
    for fila, valores in zip(tabla.rows[1:], datos):
        for c, valor in zip(fila.cells, valores):
            celda(c, str(valor))


def cambiar_imagen(doc, parrafo, datos, alto_maximo=None):
    """Sustituye la imagen conservando su ancho, o su alto máximo si se indica, y la proporción de la nueva."""
    blip = next(parrafo._p.iter(qn("a:blip")))
    doc.part.related_parts[blip.get(qn("r:embed"))]._blob = datos
    with Image.open(BytesIO(datos)) as imagen:
        razon = imagen.width / imagen.height
    medidas = list(parrafo._p.iter(qn("wp:extent"), qn("a:ext")))
    ancho = int(medidas[0].get("cx"))
    alto = round(ancho / razon)
    if alto_maximo and alto > alto_maximo:
        ancho, alto = round(alto_maximo * razon), alto_maximo
    for medida in medidas:
        medida.set("cx", str(ancho))
        medida.set("cy", str(alto))


def en_png(ruta):
    salida = BytesIO()
    with Image.open(ruta) as imagen:
        imagen.convert("RGB").save(salida, "PNG")
    return salida.getvalue()


def actualizar(doc, casos, grafico, capturas):
    pase, observado, falla, no_ejecutado, total = contar(casos)
    if pase != total:
        raise ValueError("La redacción del Capstone supone todos los casos en PASE.")
    por_id = {c["id"]: c for c in casos}
    m = {c["id"]: c["resultado"]["métricas"] for c in casos}
    backend, frontend = m["3"], m["2"]
    escalon = {e["usuarios"]: e for e in m["4.16"]["escalones"]}
    repetidos = sum(c["resultado"]["campaña"].startswith("C2") for c in casos)
    bloques = list(doc.iter_inner_content())

    def texto(i, inicio):
        bloque = bloques[i]
        if not isinstance(bloque, Paragraph) or not bloque.text.strip().startswith(inicio):
            raise ValueError(f"El bloque {i} no es el esperado: {getattr(bloque, 'text', 'tabla')[:80]}")
        return bloque

    def tabla(i, encabezado):
        bloque = bloques[i]
        if not isinstance(bloque, Table) or bloque.rows[0].cells[0].text != encabezado:
            raise ValueError(f"El bloque {i} no es la tabla esperada.")
        return bloque

    # Autora, en el orden de apellidos de la portada y en las dos tablas del equipo.
    sustituir(texto(10, "Yengle"), "Yengle Morillas, Andrea Melissa", "Yengle, Andrea")
    for i, encabezado in ((119, "Concepto"), (151, "Elemento")):
        for fila in tabla(i, encabezado).rows:
            for parrafo in fila.cells[1].paragraphs:
                if NOMBRE_ANTERIOR in parrafo.text:
                    sustituir(parrafo, NOMBRE_ANTERIOR, RESPONSABLE)
    doc.core_properties.author = doc.core_properties.author.replace(NOMBRE_ANTERIOR, RESPONSABLE)

    # Resumen, abstract, alcance y riesgos.
    sustituir(texto(21, "Resultados."), "ejecutados en su mayoría sobre el despliegue, 96 cumplen, 5 fallan, 2 quedan observados "
              "y 1 no se ejecutó.", f"ejecutados en su mayoría sobre el despliegue, los {total} cumplen sus criterios, después de "
              "corregir y repetir los que habían fallado.")
    sustituir(texto(23, "Abstract."), "and, in a test campaign mostly run on the deployed system, passed 96 of 104 test cases (5 "
              "failed, 2 were inconclusive and 1 was not run).", f"and, in tests mostly run on the deployed system, passed {pase} of "
              f"{total} test cases after the defects found were fixed and retested.")
    sustituir(texto(140, "Las exclusiones"), "sin telemetría del servidor", "sin métricas de CPU del servidor")
    celda(tabla(178, "Id.").rows[6].cells[5], f"Matriz ampliada a {total} casos y reejecutada: {pase} cumplen")

    # Rutas de la API: el total, la Tabla 12 y la Figura 5 incluyen los módulos añadidos después.
    rutas = rutas_api()
    todas = sum(rutas.values())
    privadas, antes = todas - rutas["health"], RUTAS_ANTES - 1
    sustituir(texto(21, "Resultados."), f"{antes} de las {RUTAS_ANTES} rutas", f"{privadas} de las {todas} rutas")
    sustituir(texto(23, "Abstract."), f"{antes} of {RUTAS_ANTES} API routes", f"{privadas} of {todas} API routes")
    sustituir(texto(205, "El backend"), f"{RUTAS_ANTES} rutas", f"{todas} rutas")
    sustituir(texto(221, "El inicio"), f"{antes} de las {RUTAS_ANTES} rutas", f"{privadas} de las {todas} rutas")
    sustituir(texto(304, "1."), f"{antes} de sus {RUTAS_ANTES} rutas", f"{privadas} de sus {todas} rutas")
    modulos = tabla(210, "Módulo")
    salud = next(f for f in modulos.rows if f.cells[0].text == "health")._tr
    plantilla = salud.getprevious()
    for nombre, funcion in MODULOS_NUEVOS:
        salud.addprevious(copy.deepcopy(plantilla))
        fila = next(f for f in modulos.rows if f._tr is salud.getprevious())
        for c, valor in zip(fila.cells, (nombre, funcion, rutas[nombre], "Sesión obligatoria")):
            celda(c, str(valor))
    if {f.cells[0].text: f.cells[2].text for f in modulos.rows[1:-1]} != {k: str(v) for k, v in rutas.items()}:
        raise ValueError("La Tabla 12 no coincide con las rutas de backend/app/api.")
    celda(modulos.rows[-1].cells[2], str(todas))
    celda(modulos.rows[-1].cells[3], f"{privadas} privadas, {todas - privadas} pública")
    blip = next(bloques[207]._p.iter(qn("a:blip")))
    parte = doc.part.related_parts[blip.get(qn("r:embed"))]
    parte._blob = figura_backend(parte.blob, ("api/ — rutas HTTP: chat, chat_turns, chat_results, analysis, correction,",
                                              "research_context, notebooks, projects, health"))

    # 4.7 y 5.1
    sustituir(texto(255, "Se definió"), "La campaña vigente se ejecutó el 14 de diciembre de 2026 sobre el despliegue (revisión "
              "108606e de develop), salvo las pruebas que por su naturaleza son locales o de integración continua.",
              f"Las pruebas se ejecutaron el {FECHA} en dos campañas sobre el despliegue, salvo las que por su naturaleza son "
              "locales o de integración continua. La campaña C1 probó la revisión 108606e de develop. La C2 probó la 58a294f, con "
              f"las correcciones, y repitió {repetidos} casos; el 5.6 se cerró sobre la 48eb4d0. Los otros {total - repetidos} "
              "conservan la evidencia de C1.")
    sustituir(texto(258, "La Tabla 15"), "(sus resultados, con las fallas abiertas, se detallan en las secciones 5.2 y 5.6)",
              "(sus resultados y los hallazgos corregidos se detallan en las secciones 5.2 y 5.5)")
    metas = tabla(260, "Id.")
    sustituir(metas.rows[1].cells[2].paragraphs[0], f"{antes} de {antes} rutas", f"{privadas} de {privadas} rutas")
    celda(metas.rows[2].cells[2], "11 de 11 tablas con RLS y 24 políticas; 2 de 2 buckets privados; casos 2.4, 2.5, 2.21, 2.22, 2.23 "
          "y 3.21 aprobados. Salvedad de 3.21: tras eliminar el objeto, una URL ya consultada puede seguir en la caché del CDN")
    celda(metas.rows[2].cells[3], "Cumplido")

    # 5.2 Resultados
    reescribir(texto(264, "La campaña abarca"),
               f"Los {total} casos quedaron en PASE (Tabla 16 y Figura 12). {repetidos} resultados son de la campaña C2 y "
               f"{total - repetidos}, de C1. El alta con confirmación por correo (caso 1.4), que en C1 no se ejecutó, se completó a "
               f"mano en C2. En GitHub Actions (Linux), la suite del backend cerró con {backend['passed']} pruebas aprobadas, "
               f"{backend['failed']} fallos y {backend['skipped']} omitidas; la del frontend, con {frontend['aprobadas']} aprobadas. "
               "PASE significa que se cumplen todos los criterios del caso.")
    por_tipo = tabla(266, "Tipo")
    for fila, tipo in zip(por_tipo.rows[1:], [t for _, _, t in INFORMES]):
        propios = [c for c in casos if c["tipo"] == tipo]
        if not fila.cells[0].text.startswith(TIPOS[tipo]) or fila.cells[1].text != str(len(propios)):
            raise ValueError(f"La Tabla 16 no sigue el orden esperado en {tipo}.")
        celda(fila.cells[2], str(contar(propios)[0]))
    celda(por_tipo.rows[-1].cells[2], str(pase))
    cambiar_imagen(doc, bloques[269], grafico)

    # 5.3 Capturas nuevas
    reescribir(texto(272, "Las Figuras 13"), f"Las Figuras 13 a 15 muestran capturas de la aplicación publicada, tomadas el {FECHA} "
               "con datos sintéticos: la pantalla de acceso (caso 1), la segunda hoja de un libro de Excel en Datos después de "
               "recargar (caso 4.14) y un histograma calculado en el chat (caso 4.2).")
    for titulo, imagen, nota, antes, despues, archivo, pie in (
        (273, 274, 275, None, None, "1_acceso_desde_dashboard", "Pantalla a la que lleva /dashboard sin sesión."),
        (276, 277, 278, "Aviso de tabla demasiado ancha y descarga del original", ("Segunda hoja de un libro de Excel después de "
         "recargar"), "4.14_hoja2_despues_de_recargar", "Caso E2E 4.14, campaña C2."),
        (279, 280, 281, "Terra pide aclaración antes de analizar", "Histograma calculado en el chat", "4.2_histograma_chat",
         "Caso E2E 4.2, campaña C2."),
    ):
        if antes:
            sustituir(texto(titulo, "Figura"), antes, despues)
        cambiar_imagen(doc, bloques[imagen], en_png(ruta_captura(capturas, archivo)), alto_maximo=3_780_000)
        reescribir(texto(nota, "Nota."), f"Nota. Captura de https://app.statia.me, {FECHA}. {pie}")

    # 5.4 Rendimiento y carga
    e30, e50 = escalon[30], escalon[50]
    filas_carga = {f.cells[0].text: f.cells for f in tabla(284, "Caso").rows[1:]}
    celda(filas_carga["4.4"][2], f"PASE: 15 respuestas 200 y 15 respuestas 401; mediana {coma(m['4.4']['p50_ms'], 0)} ms y p95 "
          f"{coma(m['4.4']['p95_ms'], 0)} ms; RSS máximo muestreado de {mib(m['4.4']['rss_uvicorn_bytes'])}")
    celda(filas_carga["4.16"][1], "10, 25, 30 y 50 usuarios virtuales sobre el despliegue")
    celda(filas_carga["4.16"][2], "PASE en los cuatro escalones: p95 máximo por tipo de lectura de "
          + ", ".join(f"{p95_maximo(escalon[u]):.0f}" for u in (10, 25, 30)) + f" y {p95_maximo(e50):.0f} ms (máximo 2500); error 0 %")
    celda(filas_carga["4.17"][2], f"PASE: primera consulta {coma(m['4.17']['inicial_ms'], 0)} ms; mediana repetida "
          f"{coma(m['4.17']['repetida_p50_ms'], 0)} ms; RSS máximo muestreado de {mib(m['4.17']['rss_arbol_bytes'])}")
    sustituir(texto(285, "Nota."), "campaña del 14/12/2026; 4.3, 4.15 y 4.18 en local y 4.4, 4.16 y 4.17 sobre el despliegue.",
              "pruebas del 14/12/2026; 4.3, 4.15 y 4.18 en local (C1) y 4.4, 4.16 y 4.17 sobre el despliegue (C2).")
    reescribir(texto(286, "El objetivo"),
               "El objetivo de aceptación son 30 usuarios virtuales simultáneos, un aula de tesistas: 10 calibra el instrumento, 25 "
               f"aproxima el uso esperado, 30 decide y 50 mide el margen. El escalón de 30 cumple ({e30['lecturas_estables']} "
               f"lecturas estables, p50 {e30['p50_ms']:.0f} ms, sin errores) y el de 50 también ({e50['lecturas_estables']} lecturas, "
               f"p50 {e50['p50_ms']:.0f} ms, sin errores). Los usuarios virtuales comparten una sola cuenta, así que el resultado no "
               "mide la concurrencia de personas distintas. La memoria se muestreó en los casos 4.4 y 4.17, no durante 4.16.")

    # 5.5 Hallazgos corregidos: se añaden los de las campañas a los que ya estaban.
    hallazgos = tabla(289, "Hallazgo")
    sustituir(hallazgos.rows[2].cells[2].paragraphs[0], "En la campaña vigente", "En la campaña C1")
    for ident, h in CORREGIDOS.items():
        fila = copy.deepcopy(hallazgos.rows[-1]._tr)
        hallazgos._tbl.append(fila)
        correccion, _, detalle = h["correccion"].partition(": ")
        repetido = "C2, 48eb4d0" if ident == "5.6" else "C2, 58a294f"
        for c, valor in zip(hallazgos.rows[-1].cells, (
            f"{h['antes'].removesuffix('.')} (caso {ident})",
            f"{detalle[0].upper()}{detalle[1:].removesuffix('.')} ({correccion.replace('PR #', 'pull request n.º ')})",
            f"{EFECTOS[ident]} (repetido en {repetido})",
        )):
            celda(c, valor)
    # La tabla obligaba a mantenerse entera; con las filas nuevas ocupa más de una página.
    for fila in hallazgos.rows[1:]:
        for c in fila.cells:
            for p in c.paragraphs:
                p.paragraph_format.keep_with_next = False

    # Desaparece la sección de fallas abiertas y se corren las siguientes.
    texto(291, "5.6 Fallas abiertas")
    texto(292, "Tabla")
    tabla(293, "Caso y estado")
    texto(294, "Nota.")
    for bloque in bloques[291:295]:
        elemento = bloque._tbl if isinstance(bloque, Table) else bloque._p
        elemento.getparent().remove(elemento)
    sustituir(texto(295, "5.7"), "5.7", "5.6")
    sustituir(texto(297, "5.8"), "5.8", "5.7")

    # Limitaciones, conclusiones y recomendaciones.
    carga = texto(301, "•")
    frase(carga, "La carga se midió con una sola cuenta y hasta 50 usuarios virtuales, sin métricas de CPU; el servicio opera con un "
          "único worker.")
    ancla = carga._p
    for salvedad in (
        ("Un archivo eliminado deja de estar disponible en una petición nueva, pero la misma URL ya consultada puede seguir "
        "respondiendo durante un tiempo desde la caché del CDN de Storage (caso 3.21)."),
        ("El caso 4.21 compara la celda del notebook con el código guardado ignorando el salto de línea final, que el notebook quita "
        "a propósito."),
    ):
        nuevo = copy.deepcopy(carga._p)
        ancla.addnext(nuevo)
        frase(Paragraph(nuevo, carga._parent), salvedad)
        ancla = nuevo
    sustituir(texto(308, "5."), "La campaña final deja 96 de 104 casos aprobados, 5 fallas abiertas, 2 observados y 1 sin ejecutar, "
              "documentados con su causa e impacto.", f"Las campañas del {FECHA} encontraron cinco fallas más, que también se "
              f"corrigieron y se repitieron. Los {total} casos quedan aprobados, con dos salvedades declaradas en la sección 5.7.")
    recomendacion = texto(315, "5.")
    sustituir(recomendacion, recomendacion.text.split("\t", 1)[1].split(" más de un worker")[0], "Ampliar las pruebas de carga")
    sustituir(recomendacion, " más de un worker", " con cuentas distintas y más de 50 usuarios virtuales, limitar la caché de Storage "
              "tras un borrado (3.21) y valorar más de un worker")

    # Anexo D
    for fila in tabla(347, "Caso").rows[1:]:
        celda(fila.cells[4], por_id[fila.cells[0].text]["estado"])
    reescribir(texto(348, "Nota."), f"Nota. Fuente: pruebas/matriz.json y resultado.json de cada caso: {pase} PASE, {falla} FALLA, "
               f"{observado} OBSERVADO y {no_ejecutado} NO EJECUTADO.")
    assert set(SALVEDADES) == {"3.21", "4.21"} and set(EFECTOS) == set(CORREGIDOS)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("anterior", type=Path)
    cli.add_argument("salida", type=Path)
    cli.add_argument("grafico", type=Path)
    cli.add_argument("--capturas", type=Path, required=True)
    args = cli.parse_args()
    doc = Document(args.anterior)
    actualizar(doc, cargar_casos(), args.grafico.read_bytes(), args.capturas)
    doc.save(args.salida)


if __name__ == "__main__":
    main()
