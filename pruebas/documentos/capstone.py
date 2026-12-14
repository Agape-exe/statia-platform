"""Actualiza el resumen de pruebas del Informe Capstone sin regenerar el resto del documento.

    python pruebas/documentos/capstone.py <informe anterior.docx> <salida.docx> <gráfico.png>

El informe de entrada es la versión anterior (respaldada en «anteriores»): no se puede aplicar dos veces.
El gráfico lo dibuja antes `grafico.py` con el mismo recuento.
"""

import argparse
import copy
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from fuentes import ESTADOS, INFORMES, TIPOS, cargar_casos, contar, privado
from PIL import Image, ImageChops
from textos import INCIDENCIAS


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


def ensanchar(tabla, origen, destino, emu):
    """Pasa ancho de una columna a otra para que «NO EJECUTADO» no se parta."""
    for fila in tabla.rows:
        desde, hacia = fila.cells[origen], fila.cells[destino]
        if desde.width and hacia.width:
            desde.width, hacia.width = desde.width - emu, hacia.width + emu
    columnas = tabla.columns
    if columnas[origen].width and columnas[destino].width:
        columnas[origen].width -= emu
        columnas[destino].width += emu


def cambiar_imagen(doc, parrafo, datos):
    blip = next(parrafo._p.iter(qn("a:blip")))
    parte = doc.part.related_parts[blip.get(qn("r:embed"))]
    parte._blob = datos


def sin_magenta(doc, parrafo):
    blip = next(parrafo._p.iter(qn("a:blip")))
    parte = doc.part.related_parts[blip.get(qn("r:embed"))]
    with Image.open(BytesIO(parte.blob)) as original:
        imagen = original.convert("RGB")
    fondo = Image.new("RGB", imagen.size, "#ff00ff")
    canales = ImageChops.difference(imagen, fondo).split()
    distinto = ImageChops.lighter(ImageChops.lighter(canales[0], canales[1]), canales[2])
    imagen.paste("#C9CDD3", mask=distinto.point(lambda v: 255 if v == 0 else 0))
    salida = BytesIO()
    imagen.save(salida, "PNG")
    parte._blob = salida.getvalue()


def otros(estados):
    pase, observado, falla, no_ejecutado, total = estados
    detalle = [f"{n} {nombre}" for n, nombre in ((falla, "falla"), (observado, "observado"), (no_ejecutado, "sin ejecutar")) if n]
    return f"{pase}" + (f" ({', '.join(detalle)})" if detalle else "")


def actualizar(doc, casos, grafico):
    pase, observado, falla, no_ejecutado, total = contar(casos)
    por_id = {c["id"]: c for c in casos}
    m = {c["id"]: c["resultado"]["métricas"] for c in casos}
    backend, frontend = m["3"], m["2"]
    escalon = {e["usuarios"]: e for e in m["4.16"]["escalones"]}

    def p95(usuarios):
        return max(t["p95_ms"] for t in escalon[usuarios]["por_tipo"].values())

    def coma(valor, decimales=1):
        return f"{valor:.{decimales}f}".replace(".", ",")

    bloques = list(doc.iter_inner_content())

    def texto(i, inicio):
        bloque = bloques[i]
        if not isinstance(bloque, Paragraph) or not bloque.text.startswith(inicio):
            raise ValueError(f"El bloque {i} no es el esperado: {getattr(bloque, 'text', 'tabla')[:80]}")
        return bloque

    def tabla(i, encabezado):
        bloque = bloques[i]
        if not isinstance(bloque, Table) or bloque.rows[0].cells[0].text != encabezado:
            raise ValueError(f"El bloque {i} no es la tabla esperada.")
        return bloque

    sustituir(texto(21, "Resultados."), "Se aprobaron 96 de 96 casos de prueba de nueve tipos.",
              f"De {total} casos de prueba de nueve tipos, ejecutados en su mayoría sobre el despliegue, {pase} cumplen, "
              f"{falla} fallan, {observado} quedan observados y {no_ejecutado} no se ejecutó.")
    sustituir(texto(23, "Abstract."), "and passed 96 of 96 test cases",
              f"and, in a test campaign mostly run on the deployed system, passed {pase} of {total} test cases "
              f"({falla} failed, {observado} were inconclusive and {no_ejecutado} was not run)")
    sustituir(texto(138, "Las exclusiones"), "la ejecución de las pruebas en local con un número limitado de turnos de IA",
              "la ejecución de las pruebas con una sola cuenta principal, sin telemetría del servidor y con un número "
              "limitado de turnos de IA")

    riesgos = tabla(176, "Id.")
    celda(riesgos.rows[2].cells[5], "Sin incidentes del proveedor en los turnos de la campaña")
    celda(riesgos.rows[3].cells[5], f"Controlado: la tabla de 1 000 columnas se ingiere en {coma(m['4.3']['1000col']['ingesta_s'])} s "
          "y conserva el original")
    celda(riesgos.rows[6].cells[5], f"Matriz ampliada a {total} casos y reejecutada: {pase} cumplen")

    sustituir(texto(253, "Se definió"), "una matriz de 96 casos", f"una matriz de {total} casos")
    sustituir(texto(253, "Se definió"), "Los resultados están en el capítulo 5.",
              "La campaña vigente se ejecutó el 14 de diciembre de 2026 sobre el despliegue (revisión 108606e de develop), "
              "salvo las pruebas que por su naturaleza son locales o de integración continua. Los resultados están en el capítulo 5.")
    sustituir(texto(256, "La Tabla 15"), "(todos con estado PASE)",
              "(sus resultados, con las fallas abiertas, se detallan en las secciones 5.2 y 5.6)")

    metas = tabla(258, "Id.")
    celda(metas.rows[2].cells[2], "11 de 11 tablas con RLS y 24 políticas; 2 de 2 buckets privados; casos 2.4, 2.5, 2.21, "
          "2.22 y 2.23 aprobados. En 3.21 se denegó la cuenta ajena, la petición sin sesión y la ruta pública, pero tras "
          "eliminar el objeto una URL ya leída devolvió la copia en caché (falla abierta)")
    celda(metas.rows[2].cells[3], "Cumplido, con una falla abierta en el borrado")
    sustituir(texto(259, "Nota."), "a partir de la matriz de pruebas,", "a partir de la campaña de pruebas del 14/12/2026,")

    reescribir(texto(262, "Los 96 casos"),
               f"La campaña abarca {total} casos (Tabla 16 y Figura 12): {pase} PASE, {falla} FALLA, {observado} OBSERVADO y "
               f"{no_ejecutado} NO EJECUTADO, el alta con confirmación por correo (caso 1.4). En GitHub Actions (Linux), la suite "
               f"del backend cerró con {backend['passed']} pruebas aprobadas, {backend['failed']} fallos y {backend['skipped']} "
               f"omitidas; la del frontend, con {frontend['aprobadas']} aprobadas. FALLA significa que se incumple al menos un "
               "criterio; OBSERVADO, que la evidencia es parcial.")
    objetivos = {
        "humo": "Arranque, salud, CORS, rutas privadas y disponibilidad (O1, O4)",
        "unitaria": "Suites del backend y del frontend; contratos y componentes",
        "caja-blanca": "Cobertura de ramas de lectura, sesión, contexto y notebooks",
        "caja-negra": "Equivalencias y límites de contraseña, nombres, tamaños y formatos",
        "funcional": "Proyectos, contexto, corrección, exploración y notebooks",
        "e2e": "Recorridos completos hasta lo guardado o descargado",
        "integracion": "401, aislamiento entre cuentas, Storage y migraciones (O1, O2)",
        "carga": "Sesiones simultáneas, datasets anchos y memoria",
        "agentes": "Aclaración, columnas inexistentes, gráficos y modo tesis",
    }
    celda(tabla(264, "Tipo").rows[0].cells[2], "Aprobados")
    por_tipo = [(TIPOS[t] if t != "agentes" else "Agentes (Terra)", sum(c["tipo"] == t for c in casos),
                 otros(contar([c for c in casos if c["tipo"] == t])), objetivos[t]) for _, _, t in INFORMES]
    filas(tabla(264, "Tipo"), [*por_tipo, ("Total", total, otros(contar(casos)), "")])
    sustituir(texto(266, "Figura 12"), "Casos aprobados por tipo de prueba", "Resultado de los casos por tipo de prueba")
    cambiar_imagen(doc, bloques[267], grafico)

    sustituir(texto(270, "Las Figuras 13"), "muestran capturas tomadas durante las pruebas, con el correo del usuario de prueba ocultado",
              "muestran capturas de la campaña anterior (ejecución local, 9 y 10 de diciembre de 2026), con el correo "
              "ocultado; ilustran la interfaz y no son evidencia de la campaña vigente")
    for i, numero in ((273, "9"), (276, "10"), (279, "10")):
        p = texto(i, "Nota.")
        reescribir(p, f"{p.text} Campaña anterior, ejecución local, {numero} de diciembre de 2026.")
    for i in (272, 275, 278):
        sin_magenta(doc, bloques[i])

    sustituir(texto(280, "5.4"), "Rendimiento con datasets grandes", "Rendimiento y carga")
    anchas = m["4.3"]
    e30, e50 = escalon[30], escalon[50]
    filas(tabla(282, "Caso"), [
        ("4.3", "CSV de hasta 200 000 filas y de 300, 500 y 1 000 columnas (local)",
         f"PASE: ingesta en {coma(anchas['300col']['ingesta_s'])}, {coma(anchas['500col']['ingesta_s'])} y "
         f"{coma(anchas['1000col']['ingesta_s'])} s para 300, 500 y 1 000 columnas; 200 000 filas en "
         f"{coma(anchas['25m']['ingesta_s'])} s"),
        ("4.4", "30 peticiones al despliegue, 10 concurrentes, sin IA",
         f"OBSERVADO: 15 respuestas 200 y 15 respuestas 401; mediana {coma(m['4.4']['p50_ms'], 0)} ms y p95 "
         f"{coma(m['4.4']['p95_ms'], 0)} ms; memoria no observable"),
        ("4.15", "Derivación de CSV, TSV y XLS (local)",
         f"PASE: entre {coma(min(v['segundos'] for v in m['4.15'].values()))} y "
         f"{coma(max(v['segundos'] for v in m['4.15'].values()))} s; pico de "
         f"{coma(max(v['rss_mib'] for v in m['4.15'].values()))} MiB"),
        ("4.16", "10, 25, 30 y 50 sesiones sobre el despliegue",
         f"FALLA en 50. 10, 25 y 30 cumplen (p95 máximo {p95(10):.0f}, {p95(25):.0f} y {p95(30):.0f} ms; error 0 %); "
         f"con 50 el p95 de las páginas de registros llega a {e50['por_tipo']['pagina']['p95_ms']:.0f} ms (máximo 2500)"),
        ("4.17", "Exploración inicial y repetida (despliegue)",
         f"OBSERVADO: primera consulta {coma(m['4.17']['inicial_ms'], 0)} ms; mediana repetida "
         f"{coma(m['4.17']['repetida_p50_ms'], 0)} ms; memoria no observable"),
        ("4.18", "Recorrido de las hojas de un libro (local)",
         f"PASE: conteos estables; RSS combinado máximo de {coma(m['4.18']['rss_maximo_mib'])} MiB"),
    ])
    sustituir(texto(283, "Nota."), "mediciones en local (pruebas/carga).",
              "campaña del 14/12/2026; 4.3, 4.15 y 4.18 en local y 4.4, 4.16 y 4.17 sobre el despliegue.")
    reescribir(texto(284, "Las pruebas se ejecutaron"),
               "El objetivo de aceptación son 30 sesiones simultáneas, un aula de tesistas: 10 calibra el instrumento, 25 "
               f"aproxima el uso esperado, 30 decide y 50 mide el margen. El escalón de 30 cumple ({e30['lecturas_estables']} "
               f"lecturas estables, p50 {e30['p50_ms']:.0f} ms, sin errores) y el de 50 no. Las sesiones virtuales comparten una "
               "sola cuenta y la memoria y los reinicios del servidor no son observables, así que el resultado no mide "
               "usuarias distintas ni el margen de memoria.")

    hallazgos = tabla(287, "Hallazgo")
    celda(hallazgos.rows[2].cells[2], f"En la campaña vigente: {backend['passed']} aprobadas, {backend['failed']} fallos "
          f"y {backend['skipped']} omitidas")

    # Calendario y limitaciones se desplazan para dejar la 5.6 a las fallas abiertas.
    titulos = [b for b in bloques if isinstance(b, Paragraph) and b.style.name.startswith("Heading")]
    for antes, despues in (("5.7 Limitaciones", "5.8"), ("5.6 Cumplimiento", "5.7")):
        sustituir(next(t for t in titulos if t.text.startswith(antes)), antes[:3], despues)

    # Sección nueva de fallas abiertas, con el mismo formato que la de hallazgos corregidos.
    ancla = bloques[288]._p
    nuevos = [copy.deepcopy(bloques[i]._tbl if isinstance(bloques[i], Table) else bloques[i]._p) for i in (285, 286, 287, 288)]
    for elemento in nuevos:
        for marca in list(elemento.iter(qn("w:bookmarkStart"), qn("w:bookmarkEnd"))):
            marca.getparent().remove(marca)
        ancla.addnext(elemento)
        ancla = elemento
    seccion, rotulo = Paragraph(nuevos[0], doc._body), Paragraph(nuevos[1], doc._body)
    sustituir(seccion, "5.5 Hallazgos corregidos durante el proyecto", "5.6 Fallas abiertas y casos sin evidencia completa")
    sustituir(rotulo, "Hallazgos de las pruebas y su corrección", "Fallas abiertas de la campaña del 14 de diciembre")
    abiertas = Table(nuevos[2], doc._body)
    for c, valor in zip(abiertas.rows[0].cells, ("Caso y estado", "Causa", "Impacto")):
        celda(c, valor)
    filas(abiertas, [(f"{c['id']} · {ESTADOS[c['estado']]}: {INCIDENCIAS[c['id']]['resumen']}",
                      INCIDENCIAS[c["id"]]["causa"], INCIDENCIAS[c["id"]]["impacto"])
                     for c in casos if c["estado"] != "PASE"])
    # La tabla copiada obligaba a mantenerse entera y dejaba una página casi en blanco.
    for fila in abiertas.rows[1:]:
        for c in fila.cells:
            for p in c.paragraphs:
                p.paragraph_format.keep_with_next = False

    sustituir(texto(295, "•"), "Las pruebas de carga son locales y de volumen moderado; el servicio opera con un único worker.",
              "La carga se midió con una sola cuenta y sin telemetría de memoria del servidor; el servicio opera con un "
              "único worker y 50 sesiones simultáneas no cumplen el umbral.")
    sustituir(texto(302, "5."), "que se corrigieron, y quedó aprobado en 96 de 96 casos. Los resultados negativos no "
              "corregidos se documentaron en lugar de ocultarse.",
              f"que se corrigieron. La campaña final deja {pase} de {total} casos aprobados, {falla} fallas abiertas, "
              f"{observado} observados y {no_ejecutado} sin ejecutar, documentados con su causa e impacto.")
    sustituir(texto(309, "5."), "Probar la carga sobre el entorno desplegado y valorar",
              "Corregir las fallas abiertas: contrastar los casos usados con la tabla (2.20), validar el archivo antes de "
              "responder la subida (3.14 y 3.15) y revisar la caché de Storage (3.21). Además, perfilar las páginas de "
              "registros para superar las 30 sesiones (4.16) y valorar")
    sustituir(texto(330, "•"), "(matriz.json, README de cada caso, consola y capturas)",
              "(matriz.json y, por caso, ficha, resultado.json y consola.txt)")

    sustituir(texto(339, "Anexo D."), "(96 casos)", f"({total} casos)")
    sustituir(texto(340, "Tabla 19"), "Casos de prueba ejecutados", "Casos de prueba y su estado")
    orden = sorted(por_id, key=lambda i: [int(n) for n in i.split(".")])
    filas(tabla(341, "Caso"), [(i, TIPOS[por_id[i]["tipo"]], por_id[i]["area"], por_id[i]["titulo"], por_id[i]["estado"])
                               for i in orden])
    ensanchar(tabla(341, "Caso"), origen=3, destino=4, emu=300000)
    reescribir(texto(342, "Nota."), f"Nota. Fuente: pruebas/matriz.json y resultado.json de cada caso: {pase} PASE, "
               f"{falla} FALLA, {observado} OBSERVADO y {no_ejecutado} NO EJECUTADO.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("anterior", type=Path)
    cli.add_argument("salida", type=Path)
    cli.add_argument("grafico", type=Path)
    args = cli.parse_args()
    doc = Document(args.anterior)
    actualizar(doc, cargar_casos(), args.grafico.read_bytes())
    doc.save(args.salida)


if __name__ == "__main__":
    main()
