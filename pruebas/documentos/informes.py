"""Genera los nueve informes de pruebas en Word y el resumen de resultados.

    python pruebas/documentos/informes.py <carpeta de entrega> [--manual "Manual de usuario de Statia.docx"]

La carpeta debe estar fuera del repositorio. Las capturas previas se leen de la historia de Git y las de
Notebooks, del manual de usuario.
"""

import argparse
import re
import subprocess
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph
from fuentes import (
    FECHA,
    HISTORICA,
    INFORMES,
    PRUEBAS,
    REPO,
    RESPONSABLE,
    campana,
    cargar_casos,
    contar,
    fecha_larga,
    privado,
    total_texto,
)
from PIL import Image, ImageChops
from textos import INCIDENCIAS, NEGRA, OBJETIVOS, OBSERVACIONES, PERFILES

AZUL, OSCURO, GRIS, TINTA = "2E74B5", "0B2545", "5B6573", "1F2937"
FONDOS = {"PASE": "E2F0D9", "OBSERVADO": "FFF2CC", "FALLA": "FFC7CE", "NO EJECUTADO": "E7E6E6"}
VERSION = "3.0"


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


def escribir(celda, valor, puntos=9.5, negrita=False, rgb=None, centro=False, unir=False):
    p = celda.paragraphs[0]
    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_with_next = unir
    if centro:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(str(valor))
    r.font.size, r.bold = Pt(puntos), negrita
    if rgb:
        r.font.color.rgb = color(rgb)


def tabla(doc, cabecera, filas, proporciones, puntos=9.5, fondos=None, entera=True):
    t = doc.add_table(rows=0, cols=len(proporciones))
    t.style, t.autofit = "Table Grid", False
    anchos = [int(ancho_util(doc) * p) for p in proporciones]
    for columna, ancho in zip(t.columns, anchos):
        columna.width = ancho
    todas = [cabecera, *filas] if cabecera else list(filas)
    for i, valores in enumerate(todas):
        fila = t.add_row()
        propiedades = fila._tr.get_or_add_trPr()
        propiedades.append(OxmlElement("w:cantSplit"))
        encabezado = cabecera is not None and i == 0
        if encabezado:
            propiedades.append(OxmlElement("w:tblHeader"))
        for j, (celda, valor) in enumerate(zip(fila.cells, valores)):
            celda.width = anchos[j]
            escribir(celda, valor, puntos, negrita=encabezado, rgb="FFFFFF" if encabezado else None,
                     unir=encabezado or (entera and i < len(todas) - 1))
            if encabezado:
                sombrear(celda, AZUL)
            elif fondos and fondos.get((i - bool(cabecera), j)):
                sombrear(celda, fondos[i - bool(cabecera), j])
    separacion = doc.add_paragraph()
    separacion.paragraph_format.space_after = Pt(0)
    separacion.paragraph_format.line_spacing = Pt(8)
    return t


def ficha_campos(doc, filas):
    """Tabla de dos columnas: rótulo sombreado y contenido."""
    t = tabla(doc, None, filas, (0.24, 0.76), fondos={(i, 0): "E8EEF5" for i in range(len(filas))}, entera=len(filas) <= 4)
    for fila in t.rows:
        for r in fila.cells[0].paragraphs[0].runs:
            r.bold, r.font.color.rgb = True, color("1F4D78")
    return t


def titulo(doc, texto, nivel=1, pagina=False):
    p = doc.add_heading(texto, nivel)
    p.paragraph_format.page_break_before = pagina
    p.paragraph_format.keep_with_next = True
    return p


def parrafo(doc, texto, estilo=None, unir=False):
    p = doc.add_paragraph(texto, estilo)
    p.paragraph_format.keep_with_next = unir
    return p


def campo(run, instruccion):
    inicio, codigo, fin = OxmlElement("w:fldChar"), OxmlElement("w:instrText"), OxmlElement("w:fldChar")
    inicio.set(qn("w:fldCharType"), "begin")
    codigo.set(qn("xml:space"), "preserve")
    codigo.text = instruccion
    fin.set(qn("w:fldCharType"), "end")
    for elemento in (inicio, codigo, fin):
        run._r.append(elemento)


def documento(codigo):
    doc = Document()
    doc.core_properties.author = doc.core_properties.last_modified_by = RESPONSABLE
    s = doc.sections[0]
    carta = codigo != "CA"
    s.page_width, s.page_height = (Inches(8.5), Inches(11)) if carta else (Inches(8.27), Inches(11.69))
    s.left_margin = s.right_margin = Inches(0.9)
    s.top_margin = s.bottom_margin = Inches(0.85)
    s.header_distance = s.footer_distance = Inches(0.45)
    estilos = doc.styles
    normal = estilos["Normal"]
    normal.font.name, normal.font.size, normal.font.color.rgb = "Calibri", Pt(11), color(TINTA)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.08
    for nivel, puntos in ((1, 16), (2, 13), (3, 12.5)):
        e = estilos[f"Heading {nivel}"]
        e.font.name, e.font.size, e.font.color.rgb = "Calibri", Pt(puntos), color(AZUL)
        e.paragraph_format.space_before, e.paragraph_format.space_after = Pt(10), Pt(6)
    pie_figura = estilos["Caption"]
    pie_figura.font.size, pie_figura.font.bold, pie_figura.font.color.rgb = Pt(9), True, color("1F4D78")
    pie_figura.paragraph_format.space_after = Pt(8)
    consola = estilos.add_style("Consola", WD_STYLE_TYPE.PARAGRAPH)
    consola.base_style = normal
    consola.font.name, consola.font.size = "Consolas", Pt(7.5)
    consola.paragraph_format.space_after = Pt(0)
    consola.paragraph_format.line_spacing = 1.0
    indice = estilos.add_style("Título del índice", WD_STYLE_TYPE.PARAGRAPH)
    indice.base_style = normal
    indice.font.size, indice.font.bold, indice.font.color.rgb = Pt(16), True, color(AZUL)
    indice.paragraph_format.page_break_before = True
    for nivel in (1, 2):
        toc = estilos.add_style(f"toc {nivel}", WD_STYLE_TYPE.PARAGRAPH)
        toc.base_style = normal
        toc.paragraph_format.space_after = Pt(0)
        toc.paragraph_format.left_indent = Pt(12 * (nivel - 1))
        toc.paragraph_format.tab_stops.add_tab_stop(s.page_width - s.left_margin - s.right_margin, 2, 1)
    pie = s.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pie.add_run(f"{RESPONSABLE}  |  Página ").font.size = Pt(9)
    numero = pie.add_run()
    numero.font.size = Pt(9)
    campo(numero, "PAGE")
    return doc


# ---------------------------------------------------------------- portada y preliminares

def portada(doc, codigo, nombre, casos):
    perfil = PERFILES[codigo]
    tipo = nombre.removesuffix(" Statia").upper().replace("PRUEBAS DE ", "PRUEBAS DE\n")
    for texto, puntos, rgb, negrita, antes, despues in (
        ("INFORME TÉCNICO DE CALIDAD", 10, AZUL, True, 96, 12), (tipo, 28, OSCURO, True, 0, 8),
        ("Statia Platform", 20, AZUL, True, 0, 10), (perfil["subtitulo"], 13, GRIS, False, 0, 28),
    ):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(antes), Pt(despues)
        r = p.add_run(texto)
        r.font.size, r.font.color.rgb, r.bold = Pt(puntos), color(rgb), negrita
    pase, observado, falla, no_ejecutado, total = contar(casos)
    cifras = ((total, "casos", "E8EEF5"), (pase, "PASE", FONDOS["PASE"]), (falla, "FALLA", FONDOS["FALLA" if falla else "PASE"]),
              (observado, "OBSERVADO", FONDOS["OBSERVADO" if observado else "PASE"]),
              (no_ejecutado, "NO EJECUTADO", FONDOS["NO EJECUTADO" if no_ejecutado else "PASE"]))
    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    for celda, (numero, etiqueta, fondo) in zip(t.rows[0].cells, cifras):
        p = celda.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(6)
        r = p.add_run(f"{numero}\n")
        r.bold, r.font.size, r.font.color.rgb = True, Pt(18), color(OSCURO)
        p.add_run(etiqueta).font.size = Pt(8.5)
        sombrear(celda, fondo)
    datos = campana()
    p = doc.add_paragraph(f"Responsable: {RESPONSABLE}\nVersión: {VERSION}\nFecha: {FECHA}\n"
                          f"Campaña {datos['id']} · revisión desplegada {datos['revision_despliegue'][:7]}")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(36)


def preliminares(doc, codigo, nombre, casos):
    perfil = PERFILES[codigo]
    titulo(doc, "Control del documento", pagina=True)
    tabla(doc, ("Campo", "Detalle"), [
        ("Documento", nombre), ("Proyecto", "Statia Platform"), ("Código documental", f"ST-{codigo}"),
        ("Versión", VERSION), ("Estado", "Final"), ("Responsable", RESPONSABLE), ("Fecha", FECHA),
        ("Repositorio", "Agape-exe/statia-platform"), ("Alcance", perfil["alcance"]),
    ], (0.26, 0.74))
    titulo(doc, "Historial de revisiones", 2)
    tabla(doc, ("Versión", "Fecha", "Responsable", "Descripción"), [
        ("2.0", "Diciembre de 2026", "Diego Valverde", "Campaña anterior sobre una ejecución local."),
        (VERSION, FECHA, RESPONSABLE, "Campaña ejecutada sobre el despliegue, con los casos de Notebooks y la carga escalonada."),
    ], (0.11, 0.21, 0.19, 0.49))
    titulo(doc, "Resumen ejecutivo")
    parrafo(doc, total_texto(casos) + ".")
    parrafo(doc, conclusion(codigo, casos))
    pendientes = [c for c in casos if c["estado"] != "PASE"]
    if pendientes:
        tabla(doc, ("ID", "Caso", "Estado", "Qué ocurrió"), [
            (c["informe_id"], f"{c['id']} {c['titulo']}", c["estado"], INCIDENCIAS[c["id"]]["resumen"])
            for c in pendientes
        ], (0.10, 0.27, 0.16, 0.47), fondos={(i, 2): FONDOS[c["estado"]] for i, c in enumerate(pendientes)})
    parrafo(doc, "Tabla de contenidos", "Título del índice")
    campo(doc.add_paragraph().add_run(), 'TOC \\o "1-2" \\h \\z \\u')


def introduccion(doc, codigo, casos):
    perfil, datos = PERFILES[codigo], campana()
    titulo(doc, "1. Introducción y objetivo", pagina=True)
    parrafo(doc, perfil["alcance"])
    titulo(doc, "1.1 Fuera del alcance", 2)
    parrafo(doc, perfil["fuera"])
    titulo(doc, "1.2 Criterio de aprobación", 2)
    parrafo(doc, perfil["criterio"])
    tabla(doc, ("Estado", "Significado"), [
        ("PASE", "Cumple todos los criterios del caso."), ("FALLA", "Incumple al menos un criterio."),
        ("OBSERVADO", "Evidencia parcial: algún criterio no pudo comprobarse."),
        ("NO EJECUTADO", "Sin ejecución en esta campaña."),
    ], (0.22, 0.78))
    titulo(doc, "2. Sistema bajo prueba")
    parrafo(doc, perfil["sistema"])
    titulo(doc, "3. Entorno de pruebas")
    entornos = sorted({c["entorno"] for c in casos})
    filas = [("Campaña", f"{datos['id']}, ejecutada el {FECHA}")]
    if "despliegue" in entornos:
        filas += [
            ("Despliegue", "Web https://app.statia.me (GitHub Pages) y API https://api.statia.me (Heroku), con Supabase y OpenAI."),
            ("Revisión desplegada", f"{datos['revision_despliegue'][:7]} de develop. Los archivos de la web son idénticos a los "
             "construidos desde esa revisión y el flujo de la API terminó con éxito; la API no expone la revisión del proceso."),
            ("Cliente", "Windows 11, navegador integrado y clientes HTTP en Python."),
        ]
    if "local/CI" in entornos:
        filas.append(("Ejecución aislada", "Windows 11 (Python 3.12, pytest, Coverage.py, Vitest) y GitHub Actions en Linux. "
                      "Sin credenciales ni proveedores."))
    filas.append(("Datos", "Archivos sintéticos y cuentas de pruebas. Los recursos creados se eliminan al cerrar cada caso."))
    ficha_campos(doc, filas)


def conclusion(codigo, casos):
    pase, observado, falla, no_ejecutado, total = contar(casos)
    base = f"Cumplen sus criterios {pase} de {total} casos. "
    if codigo == "UN":
        por_id = {c["id"]: c["resultado"]["métricas"] for c in casos}
        return base + (f"Las suites completas terminaron sin fallos: {por_id['3']['passed']} pruebas de backend aprobadas, "
                       f"{por_id['3']['skipped']} omitidas, y {por_id['2']['aprobadas']} de frontend.")
    return base + {
        "HU": "El despliegue está disponible y protege el acceso: salud, CORS, rutas privadas, Auth, lectura mínima y panel respondieron como se esperaba. La clave de OpenAI se comprobó solo por su presencia.",
        "E2E": "Los recorridos de chat, corrección, libro multihoja y notebook se completaron. El proyecto de tesis (2.20) falla porque el recuento guardado no coincide con su tabla. El alta (1.4) no se ejecutó, así que el primer paso de una usuaria nueva no está verificado sobre el despliegue.",
        "FU": "Las funciones visibles respondieron según cada caso. Queda anotado un detalle de presentación en el diálogo de borrado (2.17).",
        "CB": "Las selecciones terminaron sin fallos y declaran las líneas y ramas pendientes. Los porcentajes describen cada selección, no el sistema completo.",
        "CN": "Fallan 3.14 y 3.15: en el despliegue, un CSV sin registros o con contenido binario no se rechaza al subirlo y queda como archivo fallido.",
        "CA": "Statia admite 30 sesiones simultáneas dentro de los umbrales en este despliegue. Con 50, las páginas de registros superan el p95 permitido, así que ese nivel no se cumple. La memoria del servidor no se pudo observar.",
        "IN": "El aislamiento entre cuentas y la coherencia entre chat, Resultados y Notebooks se verificaron. Falla 3.21: tras eliminar el objeto, una URL ya leída siguió devolviendo durante un tiempo la copia en caché.",
        "AG": "Terra se comportó como pide cada caso en los turnos ejecutados. Cada turno se ejecutó una vez, por lo que no se afirma repetibilidad.",
    }[codigo]


# ---------------------------------------------------------------- fichas

def _marca(criterio):
    return {True: "✔", False: "✘", None: "—"}[criterio["cumple"]]


def resultado_real(caso):
    lineas = [caso["real"]] + [f"{_marca(c)} {c['criterio']}" for c in caso["criterios"]]
    if any(c["cumple"] is None for c in caso["criterios"]):
        lineas.append("(— criterio no comprobable)")
    return "\n".join(lineas)


def incidencia(caso):
    if caso["id"] in INCIDENCIAS:
        i = INCIDENCIAS[caso["id"]]
        return f"{i['resumen']}\nCausa: {i['causa']}\nImpacto: {i['impacto']}"
    if caso["id"] in OBSERVACIONES:
        return f"No afecta al estado. {OBSERVACIONES[caso['id']]}"
    return "Ninguna."


def extracto(texto, maximo=22):
    ruido = re.compile(
        r"ramas pendientes|^Análisis posterior|^Corrección del registro|^No se inicia el escalón|warnings summary|StarletteDeprecation|from starlette|^-- Docs|^Wrote JSON|^Combined "
        r"|coverage (json|combine)|^[.sF]+(\s+\[\s*\d+%\])?$|^\s*\[\s*\d+%\]$|site-packages|^\.venv|^\s+(\.\\|from )|^Salida 0$"
        r"|^\{\"escenario\"|^\d+ usuarios: \{|^Adjuntar turno|^Procesamiento de turno")
    lineas = []
    for linea in texto.splitlines():
        linea = re.sub(r"\x1b\[[0-9;]*m", "", linea).rstrip()
        if not linea or ruido.search(linea):
            continue
        linea = linea.replace(" (el arnés no guardó el texto completo)", "")
        lineas.append(linea if len(linea) <= 200 else linea[:199] + "…")
    if len(lineas) > maximo:
        repetido = re.compile(r"^(Procesamiento de .*: listo|GET (perfil|registros|descarga) → 200|Adjuntar turno)")
        lineas = [linea for linea in lineas if not repetido.match(linea)]
    if len(lineas) <= maximo:
        return lineas
    clave = re.compile(r"NO CUMPLE|Oráculo|passed|failed|líneas \d|Test Files|^\s*Tests\s|resúmenes|aprobadas|^\d+ usuarios")
    elegidas = set(range(5))
    for i, linea in enumerate(lineas):
        if clave.search(linea) and len(elegidas) < maximo:
            elegidas.add(i)
    for i in range(len(lineas) - 1, -1, -1):
        if len(elegidas) >= maximo - 4:
            break
        elegidas.add(i)
    salida, anterior = [], -1
    for i in sorted(elegidas):
        if i > anterior + 1:
            salida.append(f"[… {i - anterior - 1} líneas omitidas; ver consola.txt]")
        salida.append(lineas[i])
        anterior = i
    return salida


def bloque_consola(doc, caso):
    parrafo(doc, f"Extracto de {caso['ruta']}/consola.txt", "Caption", unir=True)
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    celda = t.rows[0].cells[0]
    celda.width = ancho_util(doc)
    sombrear(celda, "F4F5F7")
    lineas = extracto(caso["consola"]) or ["(sin salida adicional)"]
    privado("\n".join(lineas), caso["id"])
    celda.paragraphs[0].style = "Consola"
    celda.paragraphs[0].add_run(lineas[0])
    for linea in lineas[1:]:
        celda.add_paragraph(linea, "Consola")
    if len(lineas) <= 14:
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def metricas(doc, caso):
    datos = caso["resultado"]["métricas"]
    if caso["tipo"] == "caja-blanca" and datos:
        filas = [(archivo, f"{m['líneas'][0]}/{m['líneas'][1]}", f"{m['ramas'][0]}/{m['ramas'][1]}",
                  f"{100 * m['ramas'][0] / m['ramas'][1]:.1f} %")
                 for archivo, m in datos.items() if isinstance(m, dict) and "ramas" in m]
        if filas:
            parrafo(doc, "Cobertura registrada", "Caption", unir=True)
            tabla(doc, ("Archivo", "Líneas", "Ramas", "% de ramas"), filas, (0.46, 0.17, 0.17, 0.20), puntos=9)
    if caso["id"] == "4.3":
        parrafo(doc, "Mediciones registradas", "Caption", unir=True)
        tabla(doc, ("Escenario", "Filas", "Columnas", "Ingesta (s)", "Pico total (MiB)"), [
            (m.get("escenario", n), m.get("filas", "—"), m.get("columnas", "—"), m.get("ingesta_s", "—"),
             m.get("ingesta_pico_total_mib", "—")) for n, m in datos.items() if isinstance(m, dict) and "ingesta_s" in m
        ], (0.28, 0.16, 0.16, 0.18, 0.22), puntos=9)
    if caso["id"] == "4.15":
        parrafo(doc, "Mediciones registradas", "Caption", unir=True)
        tabla(doc, ("Archivo", "Bytes", "Segundos", "RSS combinado (MiB)"),
              [(n, m["bytes"], m["segundos"], m["rss_mib"]) for n, m in datos.items()], (0.34, 0.22, 0.20, 0.24), puntos=9)
    if caso["id"] == "4.16":
        parrafo(doc, "Resultado por escalón", "Caption", unir=True)
        escalones(doc, caso)


def figura(doc, imagen, leyenda, numero, alto=3.1):
    with Image.open(imagen) as im:
        razon = im.width / im.height
    imagen.seek(0)
    ancho = min(ancho_util(doc) / Inches(1), alto * razon)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    dibujo = p.add_run().add_picture(imagen, width=Inches(ancho))
    dibujo._inline.docPr.set("descr", leyenda)
    doc.add_paragraph(f"Figura {numero}. {leyenda}", "Caption").alignment = WD_ALIGN_PARAGRAPH.CENTER


# ---------------------------------------------------------------- capturas

# Zonas que además se tapan en capturas antiguas: puntos de contraseña y remitente del correo.
TAPADOS = {
    ("1.4", "1_formulario"): [(138, 428, 546, 468), (138, 534, 546, 574)],
    ("1.4", "2_correo"): [(222, 141, 450, 161)],
}


class Capturas:
    def __init__(self, manual):
        self.manual = self._del_manual(manual) if manual else {}

    @staticmethod
    def _del_manual(ruta):
        doc, ultima, figuras = Document(ruta), None, {}
        for p in doc.paragraphs:
            for blip in p._p.iter(qn("a:blip")):
                ultima = doc.part.related_parts[blip.get(qn("r:embed"))].blob
            if (m := re.match(r"Figura (\d+)\.", p.text)) and ultima:
                figuras[int(m[1])] = ultima
        return figuras

    def obtener(self, caso, fuente, nombre, descripcion):
        """Devuelve (imagen, leyenda, origen) sin las máscaras chillonas de la campaña anterior."""
        if fuente == "manual":
            if nombre not in self.manual:
                raise ValueError(f"El manual no tiene la figura {nombre}; indica --manual.")
            return (BytesIO(self.manual[nombre]),
                    f"{descripcion}. Captura del Manual de usuario de Statia; ilustra la función, no es evidencia de esta ejecución.",
                    f"Manual de usuario, Figura {nombre}")
        ruta = f"pruebas/{caso['tipo']}/{caso['id']}/{nombre}.png"
        git = ["git", "-c", "core.quotePath=false", "-C", str(REPO)]
        datos = subprocess.run([*git, "show", f"{HISTORICA}:{ruta}"], capture_output=True, check=True).stdout
        fecha = subprocess.run([*git, "log", "-1", "--format=%ad", "--date=short", HISTORICA, "--", ruta],
                               capture_output=True, check=True, text=True).stdout.strip()
        with Image.open(BytesIO(datos)) as original:
            imagen = original.convert("RGB")
        magenta = Image.new("RGB", imagen.size, "#ff00ff")
        canales = ImageChops.difference(imagen, magenta).split()
        distinto = ImageChops.lighter(ImageChops.lighter(canales[0], canales[1]), canales[2])
        imagen.paste("#C9CDD3", mask=distinto.point(lambda v: 255 if v == 0 else 0))
        for zona in TAPADOS.get((caso["id"], nombre), []):
            imagen.paste("#C9CDD3", zona)
        salida = BytesIO()
        imagen.save(salida, "PNG")
        salida.seek(0)
        return (salida, f"{descripcion}. Captura de la campaña anterior, ejecución local, {fecha_larga(fecha)}.",
                f"{ruta} en {HISTORICA}")


def figuras(doc, caso, capturas, contador):
    for fuente, nombre, descripcion in caso["figuras"]:
        imagen, leyenda, _ = capturas.obtener(caso, fuente, nombre, descripcion)
        contador[0] += 1
        figura(doc, imagen, leyenda, contador[0])


def entorno_de(caso):
    r = caso["resultado"]
    if not r["inicio_utc"]:
        return f"{caso['entorno']} · sin ejecución"
    revision = f" · revisión {r['revisión_despliegue'][:7]}" if r["revisión_despliegue"] else ""
    return f"{caso['entorno']}{revision} · {r['inicio_utc'][:19].replace('T', ' ')} UTC"


def banda(doc, caso):
    t = tabla(doc, None, [(f"Rol\n{caso['rol']}", f"Estado\n{caso['estado']}", f"Caso en Excel\n{caso['cp']}")],
              (0.46, 0.27, 0.27), fondos={(0, 0): "E8EEF5", (0, 1): FONDOS[caso["estado"]], (0, 2): "E8EEF5"})
    for celda in t.rows[0].cells:
        celda.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        celda.paragraphs[0].runs[0].bold = True
        celda.paragraphs[0].paragraph_format.keep_with_next = True


def pasos(caso):
    partes = [p for p in re.split(r"(?<=\.) (?=[A-ZÁÉÍÓÚ])|; ", caso["procedimiento"]) if p]
    partes = [p[0].upper() + p[1:] for p in partes]
    return "\n".join(f"{i}) {p}" for i, p in enumerate(partes, 1))


def ficha(doc, caso, capturas, contador):
    titulo(doc, f"{caso['informe_id']}. {caso['id']} {caso['titulo']}", 2, pagina=contador[1] > 0)
    contador[1] += 1
    banda(doc, caso)
    ficha_campos(doc, [
        ("Caso de uso asociado", f"{caso['area']} · {caso['titulo']}"),
        ("Objetivo", OBJETIVOS[caso["id"]]),
        ("Tipo de prueba", f"{caso['clase']} · severidad {caso['severidad']}"),
        ("Entorno", entorno_de(caso)),
        ("Precondiciones", caso["precondiciones"]),
        ("Datos de entrada", caso["escenario"]),
        ("Pasos", pasos(caso)),
        ("Resultado esperado", caso["esperado"]),
        ("Resultado real", resultado_real(caso)),
        ("Incidencias", incidencia(caso)),
    ])
    metricas(doc, caso)
    bloque_consola(doc, caso)
    figuras(doc, caso, capturas, contador)


def ficha_negra(doc, caso, capturas, contador):
    """Formato del ejemplo de caja negra del curso."""
    d = NEGRA[caso["id"]]
    titulo(doc, f"{caso['informe_id']}. {caso['id']} {caso['titulo']}", 2, pagina=contador[1] > 0)
    contador[1] += 1
    banda(doc, caso)
    ficha_campos(doc, [
        ("Caso de uso asociado", f"{caso['area']} · {caso['titulo']}"),
        ("Objetivo", OBJETIVOS[caso["id"]]),
        ("Tipo de prueba y técnica", f"Caja negra · {d['tecnica']}"),
        ("Datos de entrada", caso["escenario"]),
        ("Entorno", entorno_de(caso)),
        ("Parámetros", d["parametros"]),
        ("Respuesta de otros módulos", d["respuesta"]),
        ("Condiciones iniciales (clases de entrada)", d["clases"]),
        ("Datos de salida (esperados)", caso["esperado"]),
        ("Resultados entregados", resultado_real(caso)),
        ("Estado final de las variables", d["estado"]),
        ("Requisitos de configuración", d["requisitos"]),
        ("Método de prueba", pasos(caso)),
        ("Módulos involucrados", d["modulos"]),
    ])
    parrafo(doc, "Procedimiento de la prueba", "Caption", unir=True)
    tabla(doc, ("N.º", "Acción", "Resultado observable"),
          [(i, accion, visto) for i, (accion, visto) in enumerate(d["pasos"], 1)], (0.09, 0.42, 0.49), puntos=9)
    parrafo(doc, "Resultado del escenario", "Caption", unir=True)
    ficha_campos(doc, [("Estado", caso["estado"]), ("Incidencia", incidencia(caso))])
    parrafo(doc, "Evidencias", "Heading 3", unir=True)
    bloque_consola(doc, caso)
    figuras(doc, caso, capturas, contador)


# ---------------------------------------------------------------- secciones propias

def escalones(doc, caso, detalle=False):
    datos = caso["resultado"]["métricas"]["escalones"]

    def segundos(valores):
        return " / ".join(f"{v:.1f}" for v in valores)

    filas = [(e["usuarios"], e["lecturas_estables"], f"{e['p50_ms']:.0f}",
              f"{max(t['p95_ms'] for t in e['por_tipo'].values()):.0f}", f"{100 * e['tasa_error']:.2f} %",
              segundos(e["subidas_s"]), segundos(e["turnos_s"]), "Cumple" if e["cumple"] else "NO cumple")
             for e in datos]
    fondos = {(i, 7): FONDOS["PASE" if e["cumple"] else "FALLA"] for i, e in enumerate(datos)}
    tabla(doc, ("Sesiones", "Lecturas estables", "p50 (ms)", "p95 máx. (ms)", "Error", "Ingesta (s)", "Turno IA (s)", "Resultado"),
          filas, (0.11, 0.13, 0.10, 0.12, 0.11, 0.13, 0.14, 0.16), puntos=8.5, fondos=fondos)
    if not detalle:
        return
    parrafo(doc, "p95 por tipo de lectura, en milisegundos (máximo permitido: 2500)", "Caption", unir=True)
    nombres = (("lista", "Lista de archivos"), ("pagina", "Página de registros"), ("perfil", "Perfil"),
               ("notebooks", "Lista de notebooks"))
    rojos = {(i, j): FONDOS["FALLA"] for i, (clave, _) in enumerate(nombres) for j, e in enumerate(datos, 1)
             if e["por_tipo"][clave]["p95_ms"] > 2500}
    tabla(doc, ("Tipo de lectura", *(f"{e['usuarios']} sesiones" for e in datos)),
          [(nombre, *(f"{e['por_tipo'][clave]['p95_ms']:.0f}" for e in datos)) for clave, nombre in nombres],
          (0.32, 0.17, 0.17, 0.17, 0.17), puntos=9, fondos=rojos)


def carga_diseno(doc):
    titulo(doc, "4.1 Por qué 30 sesiones", 2)
    parrafo(doc, "El objetivo de aceptación es un aula de tesistas trabajando a la vez: 30 sesiones simultáneas. "
            "Cada escalón tiene una función: 10 calibra el instrumento, 25 aproxima el uso esperado, 30 decide la "
            "aceptación y 50 mide el margen. Que 50 no cumpla no cambia la respuesta para 30, pero marca hasta dónde "
            "llega el despliegue actual.")
    titulo(doc, "4.2 Escalones", 2)
    tabla(doc, ("Sesiones", "Rampa y estable", "Ingestas", "Turnos de IA"), [
        (10, "1 min + 5 min", 1, 1), (25, "1 min + 5 min", 1, 1), (30, "1 min + 5 min", 2, 2), (50, "2 min + 5 min", 2, 2),
    ], (0.2, 0.4, 0.2, 0.2))


def carga_resultados(doc, casos):
    principal = next(c for c in casos if c["id"] == "4.16")
    titulo(doc, "6. Resultados de la carga escalonada", pagina=True)
    parrafo(doc, "El escalón de 30 sesiones cumple todos los umbrales. El de 50 no cumple: el p95 de las páginas de "
            "registros supera los 2500 ms, sin errores de respuesta.")
    escalones(doc, principal, detalle=True)
    titulo(doc, "6.1 Límites de la medición", 2)
    for texto in (
        "Una sola cuenta: las sesiones virtuales comparten la sesión de la cuenta principal. No se mide la concurrencia "
        "de usuarias distintas ni los límites que se apliquen por cuenta.",
        "Memoria, CPU y reinicios del servidor no son observables en el despliegue: no se afirma nada sobre ellos.",
        "Cada escalón se ejecutó una vez, desde un solo equipo y sobre un conjunto de datos pequeño.",
        "Los umbrales son los fijados en el plan de la campaña; no hay un acuerdo de nivel de servicio externo.",
    ):
        parrafo(doc, texto, "List Bullet")


def consolidado(doc, casos, numero):
    titulo(doc, f"{numero}. Resultado consolidado", pagina=True)
    filas = []
    for area in dict.fromkeys(c["area"] for c in casos):
        pase, observado, falla, no_ejecutado, total = contar([c for c in casos if c["area"] == area])
        filas.append((area, total, pase, observado, falla, no_ejecutado))
    pase, observado, falla, no_ejecutado, total = contar(casos)
    filas.append(("Total", total, pase, observado, falla, no_ejecutado))
    tabla(doc, ("Área", "Casos", "PASE", "OBSERVADO", "FALLA", "NO EJECUTADO"), filas,
          (0.34, 0.10, 0.10, 0.17, 0.11, 0.18))


def hallazgos(doc, casos, numero, codigo):
    titulo(doc, f"{numero}. Hallazgos", 1)
    pendientes = [c for c in casos if c["estado"] != "PASE"]
    if not pendientes:
        parrafo(doc, "Todos los casos de este informe cumplen sus criterios. Los rechazos previstos por un caso cuentan como PASE.")
    for c in pendientes:
        titulo(doc, f"{c['informe_id']} · {c['estado']} · severidad {c['severidad']}", 3)
        i = INCIDENCIAS[c["id"]]
        ficha_campos(doc, [("Caso", f"{c['id']} {c['titulo']}"), ("Qué ocurrió", i["resumen"]),
                           ("Causa", i["causa"]), ("Impacto", i["impacto"])])
    observados = [c for c in casos if c["estado"] == "PASE" and c["id"] in OBSERVACIONES]
    if observados:
        titulo(doc, "Observaciones que no cambian el estado", 2)
        tabla(doc, ("ID", "Observación"), [(c["informe_id"], OBSERVACIONES[c["id"]]) for c in observados], (0.13, 0.87))
    titulo(doc, f"{numero + 1}. Conclusiones")
    parrafo(doc, conclusion(codigo, casos))


def anexos(doc, casos, capturas):
    titulo(doc, "Anexo A. Trazabilidad", pagina=True)
    tabla(doc, ("ID del informe", "ID en Excel", "ID de matriz", "Ficha"),
          [(c["informe_id"], c["cp"], c["id"], f"{c['ruta']}/README.md") for c in casos],
          (0.16, 0.14, 0.14, 0.56), puntos=9, entera=False)
    titulo(doc, "Anexo B. Inventario de evidencias")
    tabla(doc, ("ID", "Archivos de la campaña", "Capturas reutilizadas", "Estado"), [
        (c["informe_id"], "\n".join(["resultado.json", *c["archivos"]]),
         "\n".join(capturas.obtener(c, *f)[2] for f in c["figuras"]) or "Sin captura", c["estado"])
        for c in casos
    ], (0.11, 0.22, 0.49, 0.18), puntos=8, entera=False)
    titulo(doc, "Anexo C. Reproducción")
    parrafo(doc, "Cada caso se repite desde la raíz del repositorio con:", unir=True)
    parrafo(doc, "backend/.venv/Scripts/python.exe pruebas/<tipo>/<id>/ejecutar.py", "Consola", unir=True)
    parrafo(doc, "Los casos contra el despliegue requieren la sesión iniciada a mano y el permiso previo cuando "
            "consumen OpenAI o generan carga. El detalle está en pruebas/PLAN.md.")


def sin_hojas_vacias(doc):
    """Un separador vacío delante de un salto de página puede caer solo en una hoja."""
    for p in doc.paragraphs:
        if not p.paragraph_format.page_break_before:
            continue
        anterior = p._p.getprevious()
        while (anterior is not None and anterior.tag == qn("w:p")
               and next(anterior.iter(qn("w:t"), qn("w:drawing"), qn("w:fldChar"), qn("w:br")), None) is None):
            previo = anterior.getprevious()
            if previo is not None and previo.tag == qn("w:tbl"):
                # Word exige un párrafo tras la tabla: se deja mínimo.
                formato = Paragraph(anterior, p._parent).paragraph_format
                formato.space_before = formato.space_after = Pt(0)
                formato.line_spacing = Pt(1)
                break
            anterior.getparent().remove(anterior)
            anterior = previo


def informe(carpeta, codigo, nombre, casos, capturas):
    doc = documento(codigo)
    portada(doc, codigo, nombre, casos)
    preliminares(doc, codigo, nombre, casos)
    introduccion(doc, codigo, casos)
    titulo(doc, "4. Método de prueba", pagina=True)
    parrafo(doc, PERFILES[codigo]["metodo"])
    if codigo == "CA":
        carga_diseno(doc)
    if codigo == "CN":
        titulo(doc, "4.1 Casos de uso bajo prueba", 2)
    else:
        titulo(doc, "Índice de casos", 2)
    tabla(doc, ("ID", "Caso", "Estado", "Excel"),
          [(c["informe_id"], f"{c['id']} {c['titulo']}", c["estado"], c["cp"]) for c in casos],
          (0.12, 0.60, 0.17, 0.11), puntos=9, fondos={(i, 2): FONDOS[c["estado"]] for i, c in enumerate(casos)},
          entera=False)
    if codigo == "CN":
        titulo(doc, "4.2 Dependencias", 2)
        ficha_campos(doc, [
            ("Hardware", "Equipo con Windows 11 y conexión a internet."),
            ("Software", "Navegador integrado, Python 3.12 con pytest, Node.js con Vitest."),
            ("Servicios", "Web y API publicadas, Supabase Auth, base de datos y Storage."),
            ("Datos", "Cuentas de pruebas y archivos sintéticos creados para cada caso."),
        ])
    titulo(doc, "5. Escenarios ejecutados", pagina=True)
    parrafo(doc, "Cada ficha reúne el escenario, lo observado y su evidencia. Las capturas proceden de la campaña "
            "anterior o del manual de usuario, están rotuladas como tales y no determinan el estado del caso.")
    contador = [0, 0]  # figuras y fichas
    for caso in casos:
        (ficha_negra if codigo == "CN" else ficha)(doc, caso, capturas, contador)
    numero = 6
    if codigo == "CA":
        carga_resultados(doc, casos)
        numero = 7
    consolidado(doc, casos, numero)
    hallazgos(doc, casos, numero + 1, codigo)
    anexos(doc, casos, capturas)
    sin_hojas_vacias(doc)
    doc.save(carpeta / f"{nombre}.docx")


def resumen(carpeta, casos):
    datos = campana()
    lineas = [
        "# Resumen de resultados de pruebas · Statia Platform", "",
        f"- Campaña `{datos['id']}` del {FECHA} sobre el despliegue, revisión `{datos['revision_despliegue'][:7]}` de `develop`.",
        f"- Responsable: {RESPONSABLE}.",
        f"- **{total_texto(casos)}.**", "",
        "| Tipo | Casos | PASE | OBSERVADO | FALLA | NO EJECUTADO |", "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, nombre, tipo in INFORMES:
        pase, observado, falla, no_ejecutado, total = contar([c for c in casos if c["tipo"] == tipo])
        lineas.append(f"| {nombre.removesuffix(' Statia')} | {total} | {pase} | {observado} | {falla} | {no_ejecutado} |")
    pase, observado, falla, no_ejecutado, total = contar(casos)
    lineas += [f"| **Total** | **{total}** | **{pase}** | **{observado}** | **{falla}** | **{no_ejecutado}** |", ""]
    for estado, rotulo in (("FALLA", "Fallos"), ("OBSERVADO", "Observados"), ("NO EJECUTADO", "No ejecutados")):
        lineas += [f"## {rotulo}", ""]
        for c in casos:
            if c["estado"] == estado:
                i = INCIDENCIAS[c["id"]]
                lineas.append(f"- **{c['id']} · {c['titulo']}** (severidad {c['severidad']}). {i['resumen']} "
                              f"Causa: {i['causa']} Impacto: {i['impacto']}")
        lineas.append("")
    carga = next(c for c in casos if c["id"] == "4.16")
    lineas += ["## Carga", "", "30 sesiones simultáneas cumplen los umbrales; 50 no. " + carga["real"], "",
               "Límites: una sola cuenta compartida y memoria del servidor no observable.", "",
               "## Observaciones que no cambian el estado", ""]
    lineas += [f"- **{c}** · {OBSERVACIONES[c]}" for c in OBSERVACIONES]
    texto = "\n".join(lineas) + "\n"
    privado(texto, "resumen")
    (carpeta / "resumen_resultados.md").write_text(texto, encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("salida", type=Path)
    cli.add_argument("--manual", type=Path)
    args = cli.parse_args()
    if args.salida.resolve().is_relative_to(PRUEBAS.parent):
        cli.error("La carpeta de entrega debe estar fuera del repositorio.")
    args.salida.mkdir(parents=True, exist_ok=True)
    manual = args.manual or args.salida / "Manual de usuario de Statia.docx"
    casos, capturas = cargar_casos(), Capturas(manual)
    for codigo, nombre, tipo in INFORMES:
        informe(args.salida, codigo, nombre, [c for c in casos if c["tipo"] == tipo], capturas)
        print(nombre)
    resumen(args.salida, casos)
    print(total_texto(casos))


if __name__ == "__main__":
    main()
