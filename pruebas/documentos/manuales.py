"""Construye los manuales de Statia a partir de su contenido y capturas locales."""

import argparse
from pathlib import Path

from contenido_manuales import DESPLIEGUE, USUARIO
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from fuentes import PRUEBAS, metadatos

CIRUELA = RGBColor.from_string("543653")
TINTA = RGBColor.from_string("26232A")
GRIS = RGBColor.from_string("605768")


def estilo(doc, nombre, tamano, color=TINTA, negrita=False):
    if nombre not in doc.styles:
        doc.styles.add_style(nombre, WD_STYLE_TYPE.PARAGRAPH)
    s = doc.styles[nombre]
    s.font.name = "Aptos"
    s.font.size = Pt(tamano)
    s.font.color.rgb = color
    s.font.bold = negrita
    return s.paragraph_format


def tabla(doc, encabezados, anchos, filas):
    t = doc.add_table(rows=0, cols=len(encabezados))
    t.autofit = False
    for columna, ancho in zip(t.columns, anchos, strict=True):
        columna.width = Inches(ancho)
    for numero, fila in enumerate((encabezados, *filas)):
        row = t.add_row()
        props = row._tr.get_or_add_trPr()
        props.append(OxmlElement("w:cantSplit"))
        if numero == 0:
            props.append(OxmlElement("w:tblHeader"))
        for celda, valor, ancho in zip(row.cells, fila, anchos, strict=True):
            celda.width = Inches(ancho)
            p = celda.paragraphs[0]
            p.style = "Celda manual"
            p.add_run(valor).bold = numero == 0
            if numero == 0 or numero % 2 == 0:
                fondo = OxmlElement("w:shd")
                fondo.set(qn("w:fill"), "EAE2EC" if numero == 0 else "F7F4F7")
                celda._tc.get_or_add_tcPr().append(fondo)


def inicio(titulo, subtitulo, codigo, secciones, responsable):
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(1)
    s.top_margin, s.bottom_margin = Inches(0.86), Inches(0.77)
    s.header_distance = s.footer_distance = Inches(0.43)
    s.different_first_page_header_footer = True
    doc.core_properties.title = titulo
    doc.core_properties.subject = subtitulo
    doc.core_properties.author = responsable
    doc.core_properties.last_modified_by = responsable
    normal = estilo(doc, "Normal", 11)
    normal.line_spacing = 1.13
    normal.space_after = Pt(8)
    estilo(doc, "Title", 36, RGBColor(0, 0, 0), True).space_after = Pt(16)
    for borde in doc.styles["Title"]._element.xpath("./w:pPr/w:pBdr"):
        borde.getparent().remove(borde)
    estilo(doc, "Subtitle", 16, GRIS).space_after = Pt(16)
    h1 = estilo(doc, "Heading 1", 23, RGBColor(0, 0, 0), True)
    h1.space_before, h1.space_after = Pt(0), Pt(13)
    h2 = estilo(doc, "Heading 2", 13, RGBColor(0, 0, 0), True)
    h2.space_before, h2.space_after = Pt(11), Pt(4)
    estilo(doc, "Celda manual", 9.5).space_after = Pt(5)
    estilo(doc, "Índice manual", 11).space_after = Pt(4)
    estilo(doc, "Caption", 9.5, GRIS).space_after = Pt(12)
    estilo(doc, "Código manual", 9.5).space_after = Pt(11)
    doc.styles["Código manual"].font.name = "Consolas"
    estilo(doc, "Nota manual", 10, GRIS).space_after = Pt(8)

    header = s.header.paragraphs[0]
    header.paragraph_format.tab_stops.clear_all()
    header.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.RIGHT)
    r = header.add_run(f"STATIA PLATFORM\t{codigo}  ·  v1.0")
    r.font.size = Pt(9)
    r.font.color.rgb = CIRUELA
    footer = s.footer.paragraphs[0]
    footer.paragraph_format.tab_stops.clear_all()
    footer.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.RIGHT)
    footer.add_run("Taller integrador\t").font.size = Pt(9)
    numero_pagina = OxmlElement("w:fldSimple")
    numero_pagina.set(qn("w:instr"), "PAGE")
    footer._p.append(numero_pagina)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(103)
    marca = p.add_run("STATIA PLATFORM")
    marca.bold = True
    marca.font.size = Pt(16)
    marca.font.color.rgb = CIRUELA
    doc.add_paragraph(titulo, "Title")
    doc.add_paragraph(subtitulo, "Subtitle")
    p = doc.add_paragraph(f"Taller integrador\nEdición 1.0 • Diciembre de 2026\nResponsable del taller: {responsable}")
    p.paragraph_format.space_before = Pt(28)

    doc.add_page_break()
    doc.add_heading("Control del documento", 1)
    tabla(doc, ("Campo", "Registro"), (1.4, 5.1), (
        ("Código", codigo), ("Versión", "1.0"),
        ("Fecha", "10 de diciembre de 2026"), ("Producto", "Statia Platform"),
        ("Referencia", "Taller integrador · base 55bc612"),
        ("Responsable del taller", responsable),
    ))
    doc.add_heading("Historial de cambios", 2)
    tabla(doc, ("Versión", "Fecha", "Cambio"), (0.8, 1.2, 4.5), (
        ("1.0", "10/12/2026", "Primera edición para la entrega del taller."),
    ))
    doc.add_heading("Índice", 2)
    for numero, (nombre, _) in enumerate(secciones, 1):
        p = doc.add_paragraph(style="Índice manual")
        p.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        p.add_run(f"{numero}. {nombre}\t{numero + 2}")
    return doc


def figura(doc, numero, pie, nueva, evidencia, capturas, alto=4.12):
    ruta = capturas / f"{nueva}.png" if nueva else None
    fuente = " Captura local."
    if not ruta or not ruta.is_file():
        ruta = PRUEBAS / evidencia
        fuente = f" Evidencia local del caso {ruta.parent.name}."
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if not ruta.is_file():
        p.add_run(f"[CAPTURA PENDIENTE: {pie}]").bold = True
        return
    p.paragraph_format.keep_with_next = True
    img = p.add_run().add_picture(str(ruta))
    ancho, altura = img.width, img.height
    if fuente == " Captura local." and nueva in {"acceso", "registro", "sesion-cerrada"}:
        recorte = OxmlElement("a:srcRect")
        for lado, valor in (("l", "25500"), ("r", "25500"), ("t", "10500"), ("b", "10500")):
            recorte.set(lado, valor)
        relleno = img._inline.xpath(".//pic:blipFill")[0]
        relleno.insert(1, recorte)
        ancho, altura = ancho * 0.49, altura * 0.79
    escala = min(Inches(6.45) / ancho, Inches(alto) / altura)
    img.width, img.height = round(ancho * escala), round(altura * escala)
    img._inline.docPr.set("descr", pie)
    doc.add_paragraph(f"Figura {numero}. {pie}.{fuente}", "Caption").alignment = WD_ALIGN_PARAGRAPH.CENTER


def construir(titulo, subtitulo, codigo, secciones, capturas, responsable):
    doc = inicio(titulo, subtitulo, codigo, secciones, responsable)
    for numero, (nombre, bloques) in enumerate(secciones, 1):
        doc.add_page_break()
        doc.add_heading(f"{numero}  {nombre}", 1)
        for tipo, contenido in bloques:
            if tipo == "p":
                doc.add_paragraph(contenido)
            elif tipo == "h":
                doc.add_heading(contenido, 2)
            elif tipo == "pasos":
                for i, linea in enumerate(contenido, 1):
                    p = doc.add_paragraph()
                    p.paragraph_format.left_indent = Inches(0.28)
                    p.paragraph_format.first_line_indent = Inches(-0.28)
                    p.add_run(f"{i}. ").bold = True
                    p.add_run(linea)
            elif tipo == "tabla":
                tabla(doc, *contenido)
            elif tipo == "figura":
                figura(doc, *contenido[:4], capturas, *contenido[4:])
            elif tipo in {"nota", "codigo"}:
                estilo_bloque = "Nota manual" if tipo == "nota" else "Código manual"
                doc.add_paragraph(contenido, estilo_bloque)
            else:
                raise ValueError(f"Bloque desconocido: {tipo}")
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salida", type=Path)
    parser.add_argument("--capturas", type=Path, default=Path("."))
    args = parser.parse_args()
    args.salida.mkdir(exist_ok=True, parents=True)
    responsable = metadatos()["responsable"]
    for titulo, subtitulo, codigo, secciones in (
        ("Manual de usuario de Statia", "Guía para trabajar con proyectos y analizar datos", "STA-MU-01", USUARIO),
        ("Manual de instalación y despliegue de Statia", "Entorno local y operación de Statia en producción", "STA-MD-01", DESPLIEGUE),
    ):
        doc = construir(titulo, subtitulo, codigo, secciones, args.capturas, responsable)
        doc.save(args.salida / f"{titulo}.docx")


if __name__ == "__main__":
    main()
