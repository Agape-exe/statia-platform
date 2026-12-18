"""Reescribe «casos de prueba.xlsx» con la campaña vigente, conservando la plantilla del curso.

    python pruebas/documentos/actualizar_excel.py <plantilla.xlsx> <salida.xlsx>
"""

import argparse
import math
import re
from copy import copy
from pathlib import Path

import openpyxl
from fuentes import (
    AREAS,
    ESTADOS,
    FECHA,
    RESPONSABLE,
    campana,
    cargar_casos,
    privado,
    total_excel,
)
from informes import pasos
from openpyxl.comments import Comment
from openpyxl.styles import PatternFill
from textos import CORREGIDOS, OBSERVACIONES, SALVEDADES

RELLENOS = {"PASE": "C6EFCE", "PASE CON OBSERVACIÓN": "FFF2CC", "FALLA": "FFC7CE", "NO EJECUTADA": "E7E6E6"}
ROTULOS = ("Nro de Caso", "Área de Prueba", "Tipo de prueba", "Nombre", "Rol Usado", "Asignado a", "Login del sistema")


def relleno(estado):
    return PatternFill("solid", fgColor=RELLENOS[estado])


def resumen(caso):
    if caso["selenium"]:
        return caso["real"]
    if caso["id"] in CORREGIDOS:
        h = CORREGIDOS[caso["id"]]
        return f"Hallazgo corregido. {h['antes']} {h['correccion']} {h['repeticion']}"
    if caso["id"] in SALVEDADES:
        return f"Cumple, con una salvedad. {SALVEDADES[caso['id']]}"
    if caso["id"] in OBSERVACIONES:
        return f"Cumple. Observación: {OBSERVACIONES[caso['id']]}"
    return caso["real"]


def comentario(caso):
    archivos = ", ".join(["README.md", "resultado.json", *caso["archivos"]])
    r = caso["resultado"]
    origen = f"Campaña {r['campaña'] if caso['selenium'] else r['campaña'][:2]}, revisión {caso['revision']}."
    if caso["selenium"]:
        m = r["métricas"]
        origen += (f" Selenium {m.get('selenium', '—')}; duración {(r['duración_ms'] or 0) / 1000:.1f} s;"
                   f" video {m.get('video_bytes', 0) / 1_000_000:.2f} MB.")
    return f"{caso['clase']} — {resumen(caso)} {origen} Evidencia: {caso['ruta']}/ ({archivos})"


def alto(textos_y_anchos, minimo=16.5):
    lineas = 1
    for texto, ancho in textos_y_anchos:
        por_linea = max(8, int(ancho * 1.08))
        lineas = max(lineas, sum(math.ceil(max(1, len(t)) / por_linea) for t in str(texto).split("\n")))
    return min(409, max(minimo, 14.6 * (lineas + (lineas > 6)) + 4))


def estilos(hoja, fila, columnas):
    return [copy(hoja.cell(fila, c)._style) for c in range(1, columnas + 1)]


def vaciar(hoja, desde):
    for rango in [r for r in hoja.merged_cells.ranges if r.min_row >= desde]:
        hoja.unmerge_cells(str(rango))
    hoja.delete_rows(desde, hoja.max_row - desde + 1)
    for fila in [f for f in hoja.row_dimensions if f >= desde]:
        del hoja.row_dimensions[fila]


def poner(hoja, fila, valores, estilo):
    for columna, (valor, formato) in enumerate(zip(valores, estilo), 1):
        celda = hoja.cell(fila, columna)
        celda._style = copy(formato)
        if valor is not None:
            celda.value = privado(valor, "Excel") if isinstance(valor, str) else valor


def matriz(hoja, casos):
    anchos = {c: hoja.column_dimensions[c].width for c in "ABCDEF"}
    grupo, fila_caso, blanca = estilos(hoja, 7, 6), estilos(hoja, 8, 6), estilos(hoja, hoja.max_row - 3, 6)
    pies = [estilos(hoja, f, 6) for f in range(hoja.max_row - 2, hoja.max_row + 1)]
    severidad = hoja.cell(hoja.max_row, 2).value
    hoja["B3"] = f"Fecha de creación del plan de pruebas: {FECHA}"
    hoja["B4"] = f"Plan de prueba creado por: {RESPONSABLE}"
    hoja["B5"] = f"Taller integrador · campañas {campana()['campana_anterior'][:2]} y {campana()['id'][:2]} del {FECHA}"
    vaciar(hoja, 7)
    n = 7
    for numero, area in enumerate(AREAS, 1):
        poner(hoja, n, (f"GRUPO-{numero}.0", area, area, None, None, "Grupo de casos"), grupo)
        hoja.row_dimensions[n].height = 16.5
        n += 1
        for caso in [c for c in casos if c["area"] == area]:
            estado = ESTADOS[caso["estado"]]
            valores = (caso["cp"], caso["titulo"], area, estado, caso["severidad"], comentario(caso))
            poner(hoja, n, valores, fila_caso)
            hoja.cell(n, 4).fill = relleno(estado)
            hoja.cell(n, 1).comment = Comment(f"Ficha: {caso['ruta']}/README.md", RESPONSABLE)
            hoja.row_dimensions[n].height = alto([(valores[5], anchos["F"]), (valores[1], anchos["B"]),
                                                  (estado, anchos["D"])])
            n += 1
        poner(hoja, n, (None,) * 6, blanca)
        n += 1
    leyenda = (f"Responsable de las pruebas: {RESPONSABLE}. Estados de la fuente → Excel: PASE → PASE, OBSERVADO → "
               "PASE CON OBSERVACIÓN, FALLA → FALLA, NO EJECUTADO → NO EJECUTADA. Verde: pase. Amarillo: "
               "observación. Rojo: falla. Gris: no ejecutada.")
    for estilo, texto, altura in zip(pies, (total_excel(casos), leyenda, severidad), (18, 34, 30)):
        poner(hoja, n, (None, texto, None, None, None, None), estilo)
        hoja.merge_cells(start_row=n, start_column=2, end_row=n, end_column=6)
        hoja.row_dimensions[n].height = altura
        n += 1
    hoja.print_area = f"A1:F{n - 1}"


def fichas(hoja, casos):
    anchos = [hoja.column_dimensions[c].width for c in "ABCD"]
    campos = [estilos(hoja, f, 4) for f in range(3, 10)]
    cabecera, paso, nota, blanca = (estilos(hoja, f, 4) for f in (10, 11, 12, 13))
    titulos = [hoja.cell(10, c).value for c in range(1, 5)]
    vaciar(hoja, 3)
    n = 3
    for caso in casos:
        estado = ESTADOS[caso["estado"]]
        valores = (caso["cp"], caso["area"], caso["clase"], caso["titulo"], caso["rol"], RESPONSABLE,
                   "Sin sesión" if "sin sesión" in caso["rol"].lower() else
                   ("No aplica" if caso["entorno"] != "despliegue" else "Cuenta de pruebas"))
        for rotulo, valor, estilo in zip(ROTULOS, valores, campos):
            poner(hoja, n, (rotulo, valor, None, None), estilo)
            hoja.merge_cells(start_row=n, start_column=2, end_row=n, end_column=4)
            n += 1
        poner(hoja, n, titulos, cabecera)
        hoja.row_dimensions[n].height = 20.4
        n += 1
        lista = [p.split(") ", 1)[1] for p in pasos(caso).split("\n")]
        for i, texto in enumerate(lista, 1):
            ultimo = i == len(lista)
            fila = (f"Paso {i}: {texto}", caso["escenario"] if i == 1 else None,
                    caso["esperado"] if ultimo else None,
                    f"{estado}\n{caso['real']}" if ultimo else None)
            poner(hoja, n, fila, paso)
            if ultimo:
                hoja.cell(n, 4).fill = relleno(estado)
            # La columna de resultado va en negrita y admite menos caracteres por línea.
            hoja.row_dimensions[n].height = alto([(v or "", a) for v, a in zip(fila, (*anchos[:3], anchos[3] * 0.8))])
            n += 1
        texto = comentario(caso)
        poner(hoja, n, ("Comentarios / evidencia:", texto, None, None), nota)
        hoja.merge_cells(start_row=n, start_column=2, end_row=n, end_column=4)
        hoja.row_dimensions[n].height = alto([(texto, sum(anchos[1:]))], 27)
        n += 1
        poner(hoja, n, (None,) * 4, blanca)
        n += 1
    hoja.print_area = f"A1:D{n - 1}"


def actualizar_e2e(libro, casos):
    """Actualiza las celdas de las nueve fichas en sus posiciones existentes."""
    propios = {c["cp"]: c for c in casos if c["tipo"] == "e2e" and c["selenium"]}
    hoja = libro["Matriz de Pruebas"]
    for fila in range(1, hoja.max_row + 1):
        caso = propios.get(hoja.cell(fila, 1).value)
        if caso:
            estado = ESTADOS[caso["estado"]]
            hoja.cell(fila, 4, estado).fill = relleno(estado)
            nota = comentario(caso)
            hoja.cell(fila, 6, nota)
            hoja.row_dimensions[fila].height = alto([(nota, hoja.column_dimensions["F"].width)])
        elif isinstance(hoja.cell(fila, 2).value, str) and re.match(r"^\d+ casos ·", hoja.cell(fila, 2).value):
            hoja.cell(fila, 2, total_excel(casos))
    hoja = libro["Casos de Prueba"]
    for fila in range(3, hoja.max_row + 1):
        if hoja.cell(fila, 1).value != "Nro de Caso":
            continue
        caso = propios.get(hoja.cell(fila, 2).value)
        if caso is None:
            continue
        hoja.cell(fila + 5, 2, RESPONSABLE)
        desde = fila + 8
        hasta = next(n for n in range(desde, hoja.max_row + 1)
                      if hoja.cell(n, 1).value == "Comentarios / evidencia:")
        cantidad = hasta - desde
        procedimiento = [p.split(") ", 1)[1] for p in pasos(caso).splitlines()]
        # Conserva la posición de todas las otras fichas aunque cambie el número de pasos.
        if len(procedimiento) > cantidad:
            procedimiento = procedimiento[:cantidad - 1] + [" ".join(procedimiento[cantidad - 1:])]
        procedimiento += ["Comprobaciones y registro de evidencia Selenium."] * (cantidad - len(procedimiento))
        estado = ESTADOS[caso["estado"]]
        for n, paso in enumerate(procedimiento, desde):
            ultimo = n == hasta - 1
            valores = (f"Paso {n - desde + 1}: {paso}", caso["escenario"] if n == desde else None,
                       caso["esperado"] if ultimo else None,
                       f"{estado}\n{caso['real']}" if ultimo else None)
            for columna, valor in enumerate(valores, 1):
                hoja.cell(n, columna).value = valor
            if ultimo:
                hoja.cell(n, 4).fill = relleno(estado)
            hoja.row_dimensions[n].height = alto([(v or "", hoja.column_dimensions[col].width)
                                                  for v, col in zip(valores, "ABCD")])
        nota = comentario(caso)
        hoja.cell(hasta, 2, nota)
        hoja.row_dimensions[hasta].height = alto([(nota, sum(hoja.column_dimensions[col].width for col in "BCD"))], 27)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("plantilla", type=Path)
    cli.add_argument("salida", type=Path)
    cli.add_argument("--solo-e2e", action="store_true")
    args = cli.parse_args()
    casos = cargar_casos()
    libro = openpyxl.load_workbook(args.plantilla)
    if args.solo_e2e:
        actualizar_e2e(libro, casos)
    else:
        matriz(libro["Matriz de Pruebas"], casos)
        fichas(libro["Casos de Prueba"], casos)
    libro.properties.creator = libro.properties.lastModifiedBy = RESPONSABLE
    libro.save(args.salida)
    print(total_excel(casos))


if __name__ == "__main__":
    main()
