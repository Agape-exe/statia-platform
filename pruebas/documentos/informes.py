"""Genera los nueve informes de pruebas en Word y el resumen de resultados.

    python pruebas/documentos/informes.py <carpeta de trabajo> --capturas <carpeta> [--informes HU CN ...]

La carpeta debe estar fuera del repositorio. Las imágenes de consola se dibujan desde consola.txt; las capturas de
pantalla se leen de la carpeta indicada, con los nombres de `fuentes.FIGURAS`.
"""

import argparse
import math
import re
import subprocess
from collections import Counter
from io import BytesIO
from pathlib import Path

from consolas import panel
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph
from fuentes import (
    FECHA,
    INFORMES,
    PREFIJOS,
    PRUEBAS,
    RESPONSABLE,
    campana,
    cargar_casos,
    contar,
    privado,
    procedencia,
    procedencias,
    ruta_captura,
    total_texto,
)
from PIL import Image, ImageChops
from textos import (
    CIERRES,
    CORREGIDOS,
    ENTORNOS,
    FUENTES_TECNICAS,
    NEGRA,
    OBJETIVOS,
    OBSERVACIONES,
    PERFILES,
    SALVEDADES,
    TRAZAS,
)

AZUL, OSCURO, GRIS, TINTA = "2E74B5", "0B2545", "5B6573", "1F2937"
CELESTE, VERDE, AMARILLO = "E8EEF5", "E2F0D9", "FFF2CC"
VERSION = "4.0"
EQUIPO_ANTERIOR = "Diego Valverde"
# Informes cuyo prefijo de ID se usa también en otro tipo de prueba.
COMPARTIDOS = {"UN", "CB", "E2E", "FU", "IN", "AG"}


# ---------------------------------------------------------------- piezas de Word

def color(valor):
    return RGBColor.from_string(valor)


def sombrear(celda, fondo):
    sombra = OxmlElement("w:shd")
    sombra.set(qn("w:val"), "clear")
    sombra.set(qn("w:fill"), fondo)
    celda._tc.get_or_add_tcPr().append(sombra)


def ancho_util(doc):
    s = doc.sections[0]
    return s.page_width - s.left_margin - s.right_margin


def escribir(celda, valor, unir=False, puntos=9.5):
    p = celda.paragraphs[0]
    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_with_next = unir
    r = p.add_run(privado(str(valor), "informe"))
    r.font.size = Pt(puntos)
    return p, r


def nueva_tabla(doc, proporciones):
    t = doc.add_table(rows=0, cols=len(proporciones))
    t.style, t.autofit = "Table Grid", False
    anchos = [int(ancho_util(doc) * p) for p in proporciones]
    for columna, ancho in zip(t.columns, anchos):
        columna.width = ancho
    return t, anchos


def nueva_fila(t, anchos, cabecera=False):
    fila = t.add_row()
    propiedades = fila._tr.get_or_add_trPr()
    propiedades.append(OxmlElement("w:cantSplit"))
    if cabecera:
        propiedades.append(OxmlElement("w:tblHeader"))
    for celda, ancho in zip(fila.cells, anchos):
        celda.width = ancho
    return fila


def tabla(doc, cabecera, filas, proporciones, metricas=False, entera=False):
    """Encabezado azul (gris en las métricas de carga) y filas alternas sombreadas."""
    t, anchos = nueva_tabla(doc, proporciones)
    filas = list(filas)
    for i, valores in enumerate([cabecera, *filas]):
        fila = nueva_fila(t, anchos, cabecera=i == 0)
        for celda, valor in zip(fila.cells, valores):
            _, r = escribir(celda, valor, unir=i == 0 or (entera and i < len(filas)))
            if i == 0:
                sombrear(celda, "F3F4F6" if metricas else AZUL)
                r.bold, r.font.color.rgb = True, color("000000" if metricas else "FFFFFF")
            elif i % 2 == 0:
                sombrear(celda, "F4F5F7" if metricas else "EEF2F6")
    return t


def campos(doc, filas):
    """Tabla de dos columnas, sin separar sus filas: rótulo sombreado y contenido."""
    t, anchos = nueva_tabla(doc, (0.24, 0.76))
    for i, (rotulo, valor) in enumerate(filas):
        fila = nueva_fila(t, anchos)
        unir = i < len(filas) - 1
        _, r = escribir(fila.cells[0], rotulo, unir)
        r.bold, r.font.color.rgb = True, color("1F4D78")
        sombrear(fila.cells[0], CELESTE)
        escribir(fila.cells[1], valor, unir)
    return t


def franja(doc, valores, proporciones, fondos):
    t, anchos = nueva_tabla(doc, proporciones)
    for celda, (arriba, abajo), fondo in zip(nueva_fila(t, anchos).cells, valores, fondos):
        p, r = escribir(celda, f"{arriba}\n{abajo}", unir=True)
        p.alignment, r.bold = WD_ALIGN_PARAGRAPH.CENTER, True
        sombrear(celda, fondo)
    return t


def separador(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = Pt(7)
    p.paragraph_format.keep_with_next = True


def bloque(doc, titulo, texto=None, nivel=1, pagina=False):
    p = doc.add_heading(titulo, nivel)
    p.paragraph_format.page_break_before = pagina
    if texto:
        doc.add_paragraph(texto)
    return p


def campo(parrafo, instruccion):
    simple = OxmlElement("w:fldSimple")
    simple.set(qn("w:instr"), instruccion)
    parrafo._p.append(simple)


def documento(codigo, nombre):
    doc = Document()
    propiedades = doc.core_properties
    propiedades.author = propiedades.last_modified_by = RESPONSABLE
    propiedades.title, propiedades.subject, propiedades.comments = nombre, "Taller integrador de Statia Platform", ""
    carga = codigo == "CA"
    s = doc.sections[0]
    ancho, alto, lateral, vertical = (8.27, 11.69, 1.18, 0.98) if carga else (8.5, 11, 1, 1)
    s.page_width, s.page_height = Inches(ancho), Inches(alto)
    s.left_margin = s.right_margin = Inches(lateral)
    s.top_margin = s.bottom_margin = Inches(vertical)
    s.header_distance = s.footer_distance = Pt(35.4)
    fuente = "Arial" if carga else "Calibri"
    estilos = doc.styles
    normal = estilos["Normal"]
    normal.font.name, normal.font.size = fuente, Pt(11)
    normal.font.color.rgb = color("000000" if carga else TINTA)
    normal.paragraph_format.space_after, normal.paragraph_format.line_spacing = Pt(6), 1.10
    for nivel, puntos, antes in ((1, 16, 15), (2, 13, 9), (3, 16, 7), (4, 11, 9)):
        e = estilos[f"Heading {nivel}"]
        e.font.name, e.font.size, e.font.bold, e.font.color.rgb = fuente, Pt(puntos), True, color(AZUL)
        e.font.italic = False
        # La plantilla fija la tipografía del tema, que Word antepone al nombre.
        for atributo in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            e.element.rPr.rFonts.attrib.pop(qn(f"w:{atributo}"), None)
        e.paragraph_format.space_before, e.paragraph_format.space_after = Pt(antes), Pt(5)
    leyenda = estilos["Caption"]
    leyenda.font.name, leyenda.font.size, leyenda.font.bold = fuente, Pt(9), True
    leyenda.font.color.rgb = color("1F4D78")
    leyenda.paragraph_format.space_before = leyenda.paragraph_format.space_after = Pt(1)
    for estilo, puntos, rgb, negrita in (("Título del índice", 16, AZUL, True), ("Fuente de evidencia", 8, GRIS, False)):
        e = estilos.add_style(estilo, WD_STYLE_TYPE.PARAGRAPH)
        e.base_style = normal
        e.font.size, e.font.color.rgb, e.font.bold = Pt(puntos), color(rgb), negrita
    estilos["Título del índice"].paragraph_format.page_break_before = True
    cabecera = s.header.paragraphs[0].add_run(f"STATIA PLATFORM  |  {nombre.removesuffix(' Statia').upper()}")
    cabecera.font.size, cabecera.font.bold, cabecera.font.color.rgb = Pt(8), True, color(GRIS)
    pie = s.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = pie.add_run(f"{RESPONSABLE}  |  Página ")
    r.font.size, r.font.color.rgb = Pt(8), color(GRIS)
    campo(pie, "PAGE")
    estilos["Footer"].font.size, estilos["Footer"].font.color.rgb = Pt(8), color(GRIS)
    return doc


def numerar_tablas(doc):
    for numero, t in enumerate(doc.tables, 1):
        p = doc.add_paragraph(f"Tabla {numero}.", "Caption")
        p.paragraph_format.keep_with_next = True
        t._tbl.addprevious(p._p)


# ---------------------------------------------------------------- portada y preliminares

def portada(doc, codigo, nombre, casos):
    tipo = nombre.removesuffix(" Statia").upper()
    if codigo in ("HU", "CN"):
        tipo = tipo.replace("PRUEBAS DE ", "PRUEBAS DE\n")
    for texto, puntos, rgb, negrita, antes, despues in (
        ("INFORME TÉCNICO DE CALIDAD", 10, AZUL, True, 102, 12), (tipo, 28, OSCURO, True, 0, 8),
        ("Statia Platform", 20, AZUL, True, 0, 10), (PERFILES[codigo]["subtitulo"], 13, GRIS, False, 0, 27),
    ):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(antes), Pt(despues)
        r = p.add_run(texto)
        r.font.size, r.font.color.rgb, r.bold = Pt(puntos), color(rgb), negrita
    pase, observado, _, _, total = contar(casos)
    cifras = ((total, "casos del informe" if codigo == "E2E" else "casos ejecutados"),
              (pase, "con estado PASE"), (observado, "con estado OBSERVADO"))
    t, anchos = nueva_tabla(doc, (1 / 3,) * 3)
    for celda, (numero, etiqueta), fondo in zip(nueva_fila(t, anchos).cells, cifras, (CELESTE, VERDE, AMARILLO)):
        p = celda.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(6)
        r = p.add_run(f"{numero}\n")
        r.bold, r.font.size, r.font.color.rgb = True, Pt(17), color(OSCURO)
        p.add_run(etiqueta).font.size = Pt(9)
        sombrear(celda, fondo)
    version, fecha = ("5.0", "18 de diciembre de 2026") if codigo == "E2E" and any(c["selenium"] for c in casos) else (VERSION, FECHA)
    p = doc.add_paragraph(f"Responsable: {RESPONSABLE}\nVersión: {version}\nFecha: {fecha}")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(32)


def cierre(codigo, casos):
    pase, _, _, _, total = contar(casos)
    texto = CIERRES[codigo]
    if codigo == "E2E" and any(c["selenium"] for c in casos):
        texto = ("Los resultados Selenium se registran en una campaña exclusiva. El alta, confirmación "
                 "y reingreso requieren intervención de la propietaria durante las pausas de grabación.")
    if codigo == "UN":
        m = {c["id"]: c["resultado"]["métricas"] for c in casos}
        texto = texto.format(backend=m["3"]["passed"], omitidas=m["3"]["skipped"], frontend=m["2"]["aprobadas"])
    return f"Cumplen sus criterios {pase} de {total} casos. {texto}"


def preliminares(doc, codigo, nombre, casos):
    alcance = PERFILES[codigo]["alcance"]
    nuevo_e2e = codigo == "E2E" and any(c["selenium"] for c in casos)
    version, fecha = ("5.0", "18 de diciembre de 2026") if nuevo_e2e else (VERSION, FECHA)
    bloque(doc, "Control del documento", pagina=True)
    tabla(doc, ("Campo", "Detalle"), [
        ("Documento", nombre), ("Proyecto", "Statia Platform"), ("Código documental", f"ST-{codigo}"),
        ("Versión", version), ("Estado", "Final"), ("Responsable", RESPONSABLE), ("Fecha", fecha),
        ("Repositorio evaluado", "Agape-exe/statia-platform · develop"), ("Alcance", alcance),
    ], (0.28, 0.72))
    bloque(doc, "Historial de revisiones", nivel=2)
    revisiones = [
        ("1.0", "9 de diciembre de 2026", EQUIPO_ANTERIOR, "Emisión del informe del taller."),
        ("2.0", "10 de diciembre de 2026", EQUIPO_ANTERIOR, "Formato de fichas con evidencias integradas."),
        ("3.0", FECHA, RESPONSABLE, "Campaña C1 sobre el despliegue."),
        (VERSION, FECHA, RESPONSABLE, "Resultados finales, con los casos repetidos en la campaña C2."),
    ]
    if codigo == "UN":
        revisiones.insert(2, ("2.1", "11 de diciembre de 2026", EQUIPO_ANTERIOR, "Suite completa en procesos aislados por módulo."))
    if nuevo_e2e:
        revisiones.append((version, fecha, RESPONSABLE, "Ejecución E2E con Selenium, logs y videos."))
    tabla(doc, ("Versión", "Fecha", "Responsable", "Descripción"), revisiones, (0.12, 0.23, 0.22, 0.43))
    bloque(doc, "Resumen ejecutivo", total_texto(casos) + ".", pagina=codigo == "HU")
    doc.add_paragraph(alcance)
    doc.add_paragraph(cierre(codigo, casos))
    doc.add_paragraph("Tabla de contenidos", "Título del índice")
    campo(doc.add_paragraph(), r'TOC \o "1-1" \h \z \u')


def introduccion(doc, codigo, casos):
    perfil = PERFILES[codigo]
    bloque(doc, "1. Introducción y objetivo", "Este informe reúne el método, la ejecución y la evidencia de sus casos de prueba.", pagina=True)
    bloque(doc, "1.1 Alcance", perfil["alcance"], 2)
    bloque(doc, "1.2 Fuera del alcance", perfil["fuera"], 2)
    bloque(doc, "1.3 Criterio de aprobación", perfil["criterio"], 2)
    bloque(doc, "1.4 Cómo leer la evidencia", "La cabecera de cada ficha vincula el caso con sus evidencias EV-nn, que llevan el "
           "mismo número en la imagen. El inventario indica los archivos de respaldo.", 2)
    bloque(doc, "2. Sistema bajo prueba", perfil["sistema"])
    if codigo not in COMPARTIDOS:
        tabla(doc, ("Componente", "Responsabilidad verificada", "Tecnología"), [
            ("Interfaz de Statia", "Acceso, proyectos y presentación de resultados según el alcance.", "React y TypeScript"),
            ("Backend de Statia", "Salud, rutas y servicios de lectura o exportación.", "FastAPI"),
            ("Persistencia y sesión", "Autenticación, datos y archivos, o dobles en las pruebas aisladas.", "Supabase"),
        ], (0.24, 0.54, 0.22), entera=True)
    bloque(doc, "3. Entorno de pruebas")
    entorno = ENTORNOS[codigo]
    campanas = ("Los casos afectados por las correcciones se repitieron en C2. Los demás conservan la "
                "evidencia de C1. La ficha y el anexo A indican la campaña y la revisión de cada resultado.")
    if codigo == "E2E" and any(c["selenium"] for c in casos):
        entorno = (("Navegador", "Selenium 4 · Chromium · https://app.statia.me", "Recorridos y aserciones"),
                   ("Grabación", "CDP · ffmpeg · H.264 · 1280 × 720 · 8 fps", "Videos con pasos y máscaras"),
                   *entorno[1:])
        campanas = ("La campaña E2E del 18 de diciembre de 2026 reevalúa únicamente los nueve recorridos. "
                    "Los otros 95 casos y la campaña de 104 casos aprobados quedan preservados en Git. "
                    "Las primeras ejecuciones fallidas de 3.20 y 1.18 se conservan en 933521b y ce281da. "
                    "La propietaria autorizó una sola repetición de cada caso, tras corregir el selector del diálogo "
                    "nativo y recuperar la pestaña de autenticación, respectivamente.")
    tabla(doc, ("Elemento", "Configuración utilizada", "Propósito"), entorno, (0.22, 0.40, 0.38), entera=True)
    bloque(doc, "3.1 Campañas y revisiones", campanas, 2)
    tabla(doc, ("Campaña", "Revisión probada", "Casos", "Cantidad"), filas_campana(casos), (0.21, 0.29, 0.36, 0.14), entera=True)


def filas_campana(casos):
    return [(campaña, revision, ", ".join(c["id"] for c in grupo), len(grupo))
            for (campaña, revision), grupo in procedencias(casos).items()]


# ---------------------------------------------------------------- fichas

def pasos(caso):
    partes = [p for p in re.split(r"(?<=\.) (?=[A-ZÁÉÍÓÚ])|; ", caso["procedimiento"]) if p]
    return "\n".join(f"{i}) {p[0].upper()}{p[1:]}" for i, p in enumerate(partes, 1))


def incidencia(caso):
    if caso["selenium"]:
        if caso["estado"] == "NO EJECUTADO":
            return "Alta omitida por decisión de la propietaria."
        return "Ninguna." if caso["estado"] == "PASE" else "Incidencia consignada en el resultado y la consola."
    if caso["id"] in CORREGIDOS:
        return f"Corregida y repetida. {CORREGIDOS[caso['id']]['correccion']} El detalle está en los hallazgos."
    if caso["id"] in SALVEDADES:
        return f"Salvedad. {SALVEDADES[caso['id']]}"
    if caso["id"] in OBSERVACIONES:
        return f"No afecta al estado. {OBSERVACIONES[caso['id']]}"
    return "Ninguna."


def codigo_evidencia(numero):
    return f"EV-{numero:02}"


def asignar_evidencias(casos, capturas):
    """Numera las evidencias del informe: primero las capturas de cada caso y después su consola."""
    numero = 0
    for caso in casos:
        caso["evidencias"] = []
        for archivo, descripcion, durante in caso["figuras"]:
            numero += 1
            ruta = ruta_captura(capturas, archivo)
            momento = "tomada al comprobar el caso" if durante else "posterior a la ejecución; ilustra la pantalla"
            caso["evidencias"].append({
                "numero": numero, "leyenda": descripcion, "archivo": ruta.name, "captura": ruta,
                "fuente": f"Fuente: elaboración propia. Captura de https://app.statia.me del {FECHA}, {momento} "
                          f"({caso['informe_id']}).",
            })
        numero += 1
        caso["evidencias"].append({
            "numero": numero, "leyenda": "Registro de la consola de ejecución", "archivo": "consola.txt", "captura": None,
            "fuente": "Fuente: elaboración propia a partir de la ejecución verificada de Statia "
                      f"({caso['informe_id']}, consola.txt).",
        })


def sin_margen(ruta):
    """Captura sin el borde inferior vacío que deja el navegador."""
    with Image.open(ruta) as original:
        imagen = original.convert("RGB")
    fondo = Image.new("RGB", imagen.size, imagen.getpixel((1, imagen.height - 2)))
    # Con umbral, porque la compresión JPEG ensucia el fondo.
    contenido = ImageChops.difference(imagen, fondo).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
    if contenido:
        imagen = imagen.crop((0, 0, imagen.width, min(imagen.height, contenido[3] + 24)))
    salida = BytesIO()
    imagen.save(salida, "PNG")
    salida.seek(0)
    return salida


def alto_estimado(filas, por_linea):
    """Pulgadas que ocupan unas filas de tabla a 9,5 puntos."""
    return sum(0.11 + 0.162 * sum(math.ceil(max(1, len(t)) / por_linea) for t in str(texto).split("\n")) for texto in filas)


def ancho_consola(caso, filas, maximo, razon):
    """Reduce un poco la consola si así cabe en la hoja de su ficha; si no, va completa en la siguiente."""
    por_linea, hoja = (72, 8.7) if caso["tipo"] == "carga" else (88, 7.45)
    detalle = filas_metricas(caso)
    reserva = 0.65 + (1.35 + alto_estimado([max(map(str, f), key=len) for f in detalle], 24) if detalle else 0)
    libre = hoja - alto_estimado(filas, por_linea) - reserva - 0.4 * (len(caso["evidencias"]) - 1)
    alto = maximo / razon
    if len(caso["evidencias"]) == 1 and alto > libre >= alto * 0.66:
        return libre * razon
    return min(maximo, (8.9 - reserva) * razon)


def insertar_evidencia(doc, caso, evidencia, filas):
    imagen = sin_margen(evidencia["captura"]) if evidencia["captura"] else panel(caso)
    with Image.open(imagen) as im:
        razon = im.width / im.height
    imagen.seek(0)
    maximo = ancho_util(doc) / Inches(1)
    ancho = min(maximo, 3.35 * razon) if evidencia["captura"] else ancho_consola(caso, filas, maximo, razon)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(10), Pt(2)
    p.paragraph_format.keep_with_next = True
    dibujo = p.add_run().add_picture(imagen, width=Inches(ancho))
    dibujo._inline.docPr.set("descr", f"{caso['informe_id']}. {evidencia['leyenda']}")
    for texto, estilo in ((f"Evidencia {evidencia['numero']}. {evidencia['leyenda']}", "Caption"),
                          (evidencia["fuente"], "Fuente de evidencia")):
        p = doc.add_paragraph(texto, estilo)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = estilo == "Caption"


def ficha(doc, caso, nueva_pagina):
    bloque(doc, f"{caso['informe_id']}. {caso['titulo']}", nivel=3, pagina=nueva_pagina)
    evidencias = " · ".join(codigo_evidencia(e["numero"]) for e in caso["evidencias"])
    franja(doc, (("Rol", caso["rol"]), ("Estado", caso["estado"]), ("Evidencia", evidencias)), (0.50, 0.19, 0.31),
           (CELESTE, VERDE if caso["estado"] == "PASE" else AMARILLO, CELESTE))
    separador(doc)
    datos = [
        ("Caso de uso asociado", f"{caso['area']} · {caso['titulo']}"),
        ("Objetivo", OBJETIVOS[caso["id"]]), ("Tipo de prueba", caso["clase"]), ("Entorno", procedencia(caso)),
        ("Precondiciones", caso["precondiciones"]), ("Datos de entrada", caso["escenario"]), ("Pasos", pasos(caso)),
        ("Resultado esperado", caso["esperado"]), ("Resultado real", caso["real"]), ("Incidencias", incidencia(caso)),
    ]
    campos(doc, datos)
    if caso["selenium"]:
        m = caso["resultado"]["métricas"]
        campos(doc, [
            ("Versiones", f"Selenium {m.get('selenium', '—')}, {m.get('navegador', '—')} "
             f"{m.get('version_navegador', '—')}, Python {m.get('python', '—')}; "
             f"{' '.join(m.get('ffmpeg', 'ffmpeg —').split()[:3])}"),
            ("Duración", f"{(caso['resultado']['duración_ms'] or 0) / 1000:.1f} s"),
            ("Video CDP", f"{m.get('video_segundos', 0):.1f} s · {m.get('video_bytes', 0) / 1000000:.2f} MB"),
            ("Intervenciones manuales", " ".join(m.get("intervenciones_manuales", [])) or "Ninguna."),
            ("Limpieza", caso["limpieza"]),
        ])
        if caso.get("video_url"):
            p = doc.add_paragraph()
            enlace = OxmlElement("w:hyperlink")
            enlace.set(qn("r:id"), p.part.relate_to(caso["video_url"], RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
            run = OxmlElement("w:r")
            props = OxmlElement("w:rPr")
            estilo = OxmlElement("w:rStyle")
            estilo.set(qn("w:val"), "Hyperlink")
            props.append(estilo)
            run.append(props)
            texto = OxmlElement("w:t")
            texto.text = "Video del caso en GitHub · " + caso["video_url"].split("/blob/")[1].split("/")[0][:12]
            run.append(texto)
            enlace.append(run)
            p._p.append(enlace)
    filas = [valor for _, valor in datos]
    if caso["tipo"] == "agentes":
        filas += [" " * 100] * (2 + len(TRAZAS[caso["id"]]))
        bloque(doc, "Traza de la conversación", nivel=4)
        tabla(doc, ("Turno de la campaña", "Interacción", "Análisis guardado"), TRAZAS[caso["id"]], (0.22, 0.48, 0.30), entera=True)
    for evidencia in caso["evidencias"]:
        insertar_evidencia(doc, caso, evidencia, filas)
    metricas(doc, caso)


def coma(valor, decimales=None):
    texto = f"{valor:.{decimales}f}" if decimales is not None else str(valor)
    return texto.replace(".", ",")


def mib(octetos):
    return f"{coma(octetos / 2**20, 1)} MiB"


def filas_metricas(caso):
    """Filas de la tabla de cobertura o de métricas que acompaña a la evidencia."""
    datos, sin_dato = caso["resultado"]["métricas"], "—"
    if caso["tipo"] == "caja-blanca":
        return [(archivo, "/".join(map(str, m["líneas"])), "/".join(map(str, m["ramas"])),
                 f"{coma(100 * m['ramas'][0] / m['ramas'][1], 1)} %")
                for archivo, m in datos.items() if isinstance(m, dict) and "ramas" in m]
    if caso["tipo"] != "carga":
        return []
    if caso["id"] == "4.16":
        return [(e["usuarios"], e["lecturas_estables"], f"{e['p50_ms']:.0f}", f"{p95_maximo(e):.0f}",
                 f"{coma(100 * e['tasa_error'], 2)} %", " / ".join(coma(v, 1) for v in e["subidas_s"]),
                 " / ".join(coma(v, 1) for v in e["turnos_s"]), "Sí" if e["cumple"] else "No") for e in datos["escalones"]]
    if caso["id"] == "4.3":
        return [(m["escenario"], f"{coma(m['csv_mib'])} MiB", m["filas"], m["columnas"], f"{coma(m['ingesta_s'])} s",
                 f"{coma(m['ingesta_pico_total_mib'])} MiB") for m in datos.values() if isinstance(m, dict) and "ingesta_s" in m]
    if caso["id"] == "4.4":
        return [("30 solicitudes, 10 concurrentes", sin_dato, sin_dato, sin_dato,
                 f"Mediana {coma(datos['p50_ms'], 0)} ms\np95 {coma(datos['p95_ms'], 0)} ms", mib(datos["rss_uvicorn_bytes"]))]
    if caso["id"] == "4.17":
        return [("4 exploraciones", sin_dato, sin_dato, sin_dato,
                 f"Inicial {coma(datos['inicial_ms'], 1)} ms\nMediana posterior {coma(datos['repetida_p50_ms'], 1)} ms",
                 mib(datos["rss_arbol_bytes"]))]
    filas = [(n, f"{m['bytes']} B", sin_dato, sin_dato, f"{coma(m['segundos'])} s", f"{coma(m['rss_mib'])} MiB")
             for n, m in datos.items() if isinstance(m, dict)]
    if caso["id"] == "4.18":
        filas.append(("Tres rondas, dos hojas", sin_dato, 3000, 3, sin_dato, f"Máximo {coma(datos['rss_maximo_mib'])} MiB"))
    return filas


def metricas(doc, caso):
    filas = filas_metricas(caso)
    if not filas:
        return
    if caso["tipo"] == "caja-blanca":
        titulo, cabecera, anchos = "Cobertura registrada", ("Archivo", "Líneas", "Ramas", "% de ramas"), (0.46, 0.17, 0.17, 0.20)
    elif caso["id"] == "4.16":
        titulo, cabecera, anchos = "Métricas registradas", (
            "Usuarios", "Lecturas", "p50 (ms)", "p95 máx. (ms)", "Error", "Ingesta (s)", "Turno IA (s)", "Cumple",
        ), (0.13, 0.13, 0.10, 0.12, 0.12, 0.13, 0.14, 0.13)
    else:
        titulo, cabecera, anchos = "Métricas registradas", ("Escenario", "Tamaño", "Filas", "Columnas", "Tiempo", "RSS"), (
            0.22, 0.15, 0.11, 0.14, 0.22, 0.16)
    bloque(doc, titulo, nivel=4)
    tabla(doc, cabecera, filas, anchos, metricas=caso["tipo"] == "carga", entera=True)


# ---------------------------------------------------------------- carga escalonada

def p95_maximo(escalon):
    return max(t["p95_ms"] for t in escalon["por_tipo"].values())


def comparacion_carga(doc, casos):
    caso = next(c for c in casos if c["id"] == "4.16")
    datos = caso["resultado"]["métricas"]["escalones"]
    bloque(doc, "6.1 Carga escalonada", "Los cuatro escalones cumplen los umbrales, sin errores de respuesta. La tabla muestra el p95 "
           "por tipo de lectura, en milisegundos; el máximo permitido es 2500.", 2)
    tabla(doc, ("Tipo de lectura", *(f"{e['usuarios']} usuarios" for e in datos)), [
        (nombre, *(f"{e['por_tipo'][clave]['p95_ms']:.0f}" for e in datos)) for clave, nombre in
        (("lista", "Lista de archivos"), ("pagina", "Página de registros"), ("perfil", "Perfil"), ("notebooks", "Lista de notebooks"))
    ], (0.32, 0.17, 0.17, 0.17, 0.17), entera=True)


# ---------------------------------------------------------------- secciones finales

def indice_casos(doc, casos):
    tabla(doc, ("ID", "Caso", "Estado", "Evidencia"), [
        (c["informe_id"], c["titulo"], c["estado"], " · ".join(codigo_evidencia(e["numero"]) for e in c["evidencias"])) for c in casos
    ], (0.12, 0.49, 0.14, 0.25))


def acceso(doc, titulo, casos):
    remotos = [c for c in casos if c["entorno"] == "despliegue"]
    bloque(doc, titulo, "Las cuentas de pruebas se identifican por su rol. Las capturas llevan los correos tapados.", 2)
    tabla(doc, ("Rol", "Acceso utilizado"), sorted({
        (c["rol"], "Sin sesión" if "sin sesión" in c["rol"] else "Cuenta de pruebas") for c in remotos
    }), (0.53, 0.47), entera=True)


def escenarios(doc, titulo, casos):
    bloque(doc, titulo, "Cada ficha recoge el escenario ejecutado, la salida observada y su evidencia.", pagina=True)
    for i, caso in enumerate(casos):
        ficha(doc, caso, i > 0)


def consolidado(doc, casos, clave="area"):
    grupos = list(dict.fromkeys(c[clave] for c in casos))
    filas = []
    for nombre, grupo in [*((g, [c for c in casos if c[clave] == g]) for g in grupos), ("Total", casos)]:
        pase, observado, falla, no_ejecutado, total = contar(grupo)
        filas.append((nombre, total, pase, observado, falla, no_ejecutado))
    tabla(doc, ("Ámbito", "Casos" if any(c["selenium"] for c in casos) else "Ejecutados", "PASE", "OBSERVADO", "FALLA", "NO EJECUTADO"), filas,
          (0.26, 0.15, 0.11, 0.17, 0.11, 0.20), entera=True)
    doc.add_paragraph(total_texto(casos) + ".")


def hallazgos(doc, casos, titulo, nivel=1):
    bloque(doc, titulo, nivel=nivel)
    if any(c["selenium"] for c in casos):
        tabla(doc, ("Caso", "Estado", "Observación"), [
            (c["id"], c["estado"], c["real"]) for c in casos
        ], (0.12, 0.18, 0.70))
        return
    grupos = [[c for c in casos if c["id"] in textos] for textos in (CORREGIDOS, SALVEDADES, OBSERVACIONES)]
    if not any(grupos):
        doc.add_paragraph("Las fichas de este informe no registran incidencias. Los rechazos previstos en cada escenario se "
                          "contabilizan como PASE.")
    for c in grupos[0]:
        h = CORREGIDOS[c["id"]]
        bloque(doc, f"{h['titulo']} · {c['informe_id']} (caso {c['id']})", nivel=nivel + 1 if nivel == 1 else 4)
        campos(doc, (("Qué pasaba", h["antes"]), ("Qué se corrigió", h["correccion"]), ("Cómo se repitió", h["repeticion"])))
    for rotulo, grupo, textos in (("Salvedades", grupos[1], SALVEDADES),
                                  ("Observaciones que no cambian el estado", grupos[2], OBSERVACIONES)):
        if grupo:
            bloque(doc, rotulo, nivel=nivel + 1 if nivel == 1 else 4)
            tabla(doc, ("ID", "Caso", "Detalle"), [(c["informe_id"], c["id"], textos[c["id"]]) for c in grupo], (0.12, 0.10, 0.78))


def trazabilidad(doc, casos):
    tabla(doc, ("ID del informe", "ID en Excel", "ID de matriz", "Campaña y revisión", "Ficha de ejecución"), [
        (c["informe_id"], c["cp"], c["id"], f"{c['resultado']['campaña'][:2]} · {c['revision']}", f"{c['ruta']}/README.md") for c in casos
    ], (0.13, 0.13, 0.12, 0.21, 0.41))


def inventario(doc, casos):
    tabla(doc, ("ID", "Evidencia", "Archivos", "Estado"), [
        (c["informe_id"], "\n".join(codigo_evidencia(e["numero"]) for e in c["evidencias"]),
         ", ".join(dict.fromkeys([*(e["archivo"] for e in c["evidencias"]), "resultado.json", *c["archivos"]])), c["estado"])
        for c in casos
    ], (0.13, 0.14, 0.55, 0.18))


def fuentes_tecnicas(doc, codigo):
    for ruta in FUENTES_TECNICAS[codigo]:
        doc.add_paragraph(ruta, "List Bullet").paragraph_format.keep_with_next = True
    doc.add_paragraph("Desde la raíz, consultar los requisitos en pruebas/README.md. Para repetir una ficha, usar "
                      "backend/.venv/Scripts/python.exe pruebas/<tipo>/<id>/ejecutar.py y revisar las condiciones del escenario "
                      "antes de ejecutarlo. Los resultados de esta entrega proceden de las ejecuciones registradas.")


def anexos(doc, codigo, casos):
    bloque(doc, "Anexo A. Matriz de trazabilidad", pagina=True)
    if codigo == "CN":
        bloque(doc, "A.1 Casos de interfaz y de contrato", nivel=2)
    trazabilidad(doc, casos)
    bloque(doc, "Anexo B. Inventario de evidencias")
    inventario(doc, casos)
    if codigo == "HU":
        bloque(doc, "Anexo C. Registro de consola del recorrido")
        tabla(doc, ("Caso", "Registro", "Resultado consignado"), [(c["informe_id"], "consola.txt", c["real"]) for c in casos],
              (0.15, 0.20, 0.65))
    if codigo == "CN":
        bloque(doc, "Anexo C. Verificaciones técnicas complementarias")
        bloque(doc, "Clases de equivalencia y valores límite", nivel=2)
        tabla(doc, ("Caso", "Técnica", "Representantes ejecutados"), [(c["informe_id"], *NEGRA[c["id"]]) for c in casos], (0.13, 0.25, 0.62))
    letra = "D" if codigo in ("HU", "CN") else "C"
    bloque(doc, f"Anexo {letra}. Fuentes técnicas revisadas")
    fuentes_tecnicas(doc, codigo)
    if codigo == "HU":
        hallazgos(doc, casos, "Anexo E. Hallazgos del recorrido")


def cuerpo(doc, codigo, casos):
    metodo = PERFILES[codigo]["metodo"]
    if codigo == "E2E" and any(c["selenium"] for c in casos):
        metodo = ("Selenium WebDriver 4 ejecuta los recorridos sobre https://app.statia.me con datos sintéticos. "
                  "Cada caso utiliza esperas explícitas, aserciones independientes y un único intento. "
                  "Los registros de consola y resultado.json describen cada paso y su estado. El protocolo CDP "
                  "graba el contenido de la pestaña a 1280 × 720, 8 cuadros por segundo y H.264 con ffmpeg. "
                  "Se ocultan los datos privados y se suspende la captura durante la autenticación. "
                  "Cinco casos requieren permiso explícito para enviar turnos a OpenAI.")
    if codigo == "CN":
        bloque(doc, "4. Casos de uso bajo prueba")
        indice_casos(doc, casos)
        bloque(doc, "5. Método de prueba", metodo)
        acceso(doc, "5.1 Datos de acceso utilizados", casos)
        bloque(doc, "5.2 Verificación complementaria de la API", "Las fichas de contexto, carga e ingesta contrastan la respuesta de la "
               "API y, cuando corresponde, la revisión guardada o la entrada original.", 2)
        escenarios(doc, "6. Escenarios ejecutados", casos)
        bloque(doc, "7. Resultado consolidado", pagina=True)
        consolidado(doc, casos)
        hallazgos(doc, casos, "7.1 Observaciones de consistencia", nivel=2)
        bloque(doc, "8. Conclusiones", cierre(codigo, casos))
    elif codigo == "CA":
        bloque(doc, "4. Diseño y criterios de aceptación", metodo)
        indice_casos(doc, casos)
        bloque(doc, "4.1 Interpretación de las métricas", "RSS indica el pico combinado de los procesos locales o, en 4.4 y 4.17, el máximo "
               "muestreado en el servidor. El guion indica una métrica que no se aplica al escenario.", 2)
        bloque(doc, "4.2 Escalones", "El objetivo de aceptación es un aula de 30 tesistas. El escalón de 10 calibra el instrumento, 25 "
               "aproxima el uso esperado, 30 decide la aceptación y 50 mide el margen.", 2)
        tabla(doc, ("Usuarios virtuales", "Rampa y tramo estable", "Ingestas", "Turnos de IA"), [
            (10, "1 min + 5 min", 1, 1), (25, "1 min + 5 min", 1, 1), (30, "1 min + 5 min", 2, 2), (50, "2 min + 5 min", 2, 2),
        ], (0.25, 0.35, 0.2, 0.2), entera=True)
        escenarios(doc, "5. Resultados por escenario", casos)
        bloque(doc, "6. Comparación consolidada", pagina=True)
        consolidado(doc, casos, "clase")
        comparacion_carga(doc, casos)
        hallazgos(doc, casos, "6.2 Hallazgos", nivel=2)
        bloque(doc, "7. Conclusiones", cierre(codigo, casos))
        bloque(doc, "8. Limitaciones")
        for texto in (
            "Los usuarios virtuales comparten una sola cuenta: no se mide la concurrencia de personas distintas ni los límites por cuenta.",
            "En 4.16 no se midieron la memoria, la CPU ni los reinicios del servidor. La memoria de 4.4 y 4.17 es el máximo de las muestras.",
            "Cada escalón se ejecutó una vez por campaña, desde un solo equipo y sobre un conjunto de datos pequeño.",
            "Los umbrales son los fijados en el plan; no hay un acuerdo de nivel de servicio externo.",
        ):
            doc.add_paragraph(texto, "List Bullet")
    else:
        if codigo == "HU":
            bloque(doc, "Índice de casos", nivel=2)
            indice_casos(doc, casos)
        bloque(doc, "4. Método de prueba", metodo)
        if codigo in COMPARTIDOS:
            doc.add_paragraph(f"El prefijo {PREFIJOS[casos[0]['tipo']]} se comparte entre dos tipos de prueba por trazabilidad histórica. Este "
                              "informe conserva los IDs del plan y numera sus evidencias desde 1.")
        if codigo not in ("HU", "UN", "CB"):
            acceso(doc, "4.1 Datos de acceso utilizados", casos)
        if codigo == "AG":
            bloque(doc, "4.2 Lectura de las trazas", "La traza de cada ficha numera los turnos dentro de los 19 autorizados en la campaña C1 y "
                   "resume lo que quedó guardado. El detalle está en la consola del caso.", 2)
        if codigo != "HU":
            bloque(doc, "Índice de casos", nivel=2)
            indice_casos(doc, casos)
        escenarios(doc, "5. Escenarios ejecutados", casos)
        bloque(doc, "6. Resultado consolidado", pagina=True)
        consolidado(doc, casos)
        if codigo == "HU":
            bloque(doc, "6.1 Observaciones de consistencia", "Los rechazos previstos en cada escenario se contabilizan como PASE. El anexo E "
                   "recoge los hallazgos del recorrido.", 2)
            bloque(doc, "7. Conclusiones", cierre(codigo, casos))
        else:
            hallazgos(doc, casos, "7. Hallazgos")
            bloque(doc, "8. Conclusiones", cierre(codigo, casos))


def sin_hojas_vacias(doc):
    """Un separador vacío delante de un salto de página puede caer solo en una hoja."""
    for p in doc.paragraphs:
        if not p.paragraph_format.page_break_before:
            continue
        anterior = p._p.getprevious()
        while (anterior is not None and anterior.tag == qn("w:p")
               and next(anterior.iter(qn("w:t"), qn("w:drawing"), qn("w:fldSimple"), qn("w:br")), None) is None):
            previo = anterior.getprevious()
            if previo is not None and previo.tag == qn("w:tbl"):
                formato = Paragraph(anterior, p._parent).paragraph_format
                formato.space_before = formato.space_after = Pt(0)
                formato.line_spacing = Pt(1)
                break
            anterior.getparent().remove(anterior)
            anterior = previo


def informe(carpeta, codigo, nombre, casos, capturas):
    doc = documento(codigo, nombre)
    asignar_evidencias(casos, capturas)
    portada(doc, codigo, nombre, casos)
    preliminares(doc, codigo, nombre, casos)
    introduccion(doc, codigo, casos)
    cuerpo(doc, codigo, casos)
    anexos(doc, codigo, casos)
    sin_hojas_vacias(doc)
    numerar_tablas(doc)
    doc.save(carpeta / f"{nombre}.docx")


# ---------------------------------------------------------------- resumen

def resumen(carpeta, casos):
    datos = campana()
    lineas = [
        "# Resumen de resultados de pruebas · Statia Platform", "",
        f"- Campañas `{datos['campana_anterior']}` y `{datos['id']}`, del {FECHA}.", f"- Responsable: {RESPONSABLE}.",
        f"- **{total_texto(casos)}.**", "",
        "| Tipo | Casos | PASE | OBSERVADO | FALLA | NO EJECUTADO |", "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, nombre, tipo in INFORMES:
        pase, observado, falla, no_ejecutado, total = contar([c for c in casos if c["tipo"] == tipo])
        lineas.append(f"| {nombre.removesuffix(' Statia')} | {total} | {pase} | {observado} | {falla} | {no_ejecutado} |")
    pase, observado, falla, no_ejecutado, total = contar(casos)
    lineas += [f"| **Total** | **{total}** | **{pase}** | **{observado}** | **{falla}** | **{no_ejecutado}** |", "",
               "## Campaña y revisión de cada resultado", "",
               "Los casos afectados por las correcciones se repitieron en C2. Los demás conservan la evidencia de C1.", "",
               "| Campaña | Revisión probada | Cantidad | Casos |", "| --- | --- | ---: | --- |"]
    lineas += [f"| {campaña} | {revision} | {n} | {ids} |" for campaña, revision, ids, n in filas_campana(casos)]
    por_id = {c["id"]: c for c in casos}
    lineas += ["", "## Hallazgos corregidos", "", "| Caso | Qué pasaba | Qué se corrigió | Cómo se repitió |", "| --- | --- | --- | --- |"]
    lineas += [f"| {i} · {por_id[i]['titulo']} | {h['antes']} | {h['correccion']} | {h['repeticion']} |" for i, h in CORREGIDOS.items()]
    lineas += ["", "El caso 1.4, que en C1 no se ejecutó, se completó a mano en C2: registro, enlace de confirmación y primer ingreso.", "",
               "## Salvedades", ""]
    lineas += [f"- **{i} · {por_id[i]['titulo']}.** {texto}" for i, texto in SALVEDADES.items()]
    lineas += ["", "## Carga", "", por_id["4.16"]["real"] + " Los usuarios virtuales comparten una sola cuenta.", "",
               "## Observaciones que no cambian el estado", ""]
    lineas += [f"- **{i}** · {texto}" for i, texto in OBSERVACIONES.items()]
    (carpeta / "resumen_resultados.md").write_text(privado("\n".join(lineas) + "\n", "resumen"), encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("salida", type=Path)
    cli.add_argument("--capturas", type=Path, required=True)
    cli.add_argument("--informes", nargs="+", choices=[codigo for codigo, _, _ in INFORMES])
    cli.add_argument("--sha-videos", help="Commit que contiene los MP4 Selenium.")
    args = cli.parse_args()
    if args.salida.resolve().is_relative_to(PRUEBAS.parent):
        cli.error("La carpeta de entrega debe estar fuera del repositorio.")
    args.salida.mkdir(parents=True, exist_ok=True)
    casos = cargar_casos()
    sin_texto = [c["id"] for c in casos if c["estado"] != "PASE" and not c["selenium"]]
    if sin_texto:
        cli.error(f"Hay casos sin PASE ({', '.join(sin_texto)}): describe la incidencia en textos.py antes de generar.")
    if not args.informes or "E2E" in args.informes:
        for caso in casos:
            if caso["selenium"] and "evidencia/recorrido.mp4" in caso["archivos"]:
                if not args.sha_videos or not re.fullmatch(r"[a-f0-9]{40}", args.sha_videos):
                    cli.error("Indica --sha-videos con el SHA completo del commit de evidencia.")
                archivo = caso["ruta"] + "/evidencia/recorrido.mp4"
                subprocess.run(["git", "cat-file", "-e", f"{args.sha_videos}:{archivo}"],
                               cwd=PRUEBAS.parent, check=True)
                caso["video_url"] = f"https://github.com/Agape-exe/statia-platform/blob/{args.sha_videos}/{archivo}"
    for codigo, nombre, tipo in INFORMES:
        if not args.informes or codigo in args.informes:
            informe(args.salida, codigo, nombre, [c for c in casos if c["tipo"] == tipo], args.capturas)
            print(nombre)
    if not args.informes:
        resumen(args.salida, casos)
    print(total_texto(casos), dict(Counter(c["resultado"]["campaña"] for c in casos)))


if __name__ == "__main__":
    main()
