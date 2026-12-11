"""Actualiza estados y resultados en una copia del Excel SevenToy aprobado."""

import argparse
import re
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

from fuentes import cargar_casos, total_excel
from openpyxl import load_workbook


def fichas_excel(hoja):
    """Entrega la fila de resultado y la de comentarios para cada ID."""
    caso = None
    for etiqueta, valor, _, resultado in hoja.iter_rows(max_col=4):
        if etiqueta.value == 'Nro de Caso':
            caso = valor.value
        elif etiqueta.value == 'Comentarios / evidencia:' and caso:
            yield caso, hoja[f'D{resultado.row - 1}'], valor
            caso = None


def actualizaciones(libro, casos):
    matriz, fichas = libro.worksheets
    por_cp = {caso['cp']: caso for caso in casos}
    estilos = {
        d.value: d.style_id for a, _, _, d, _, _ in matriz.iter_rows(max_col=6) if a.value in por_cp
    }
    cambios_matriz, cambios_fichas = {}, {}
    total = total_excel(casos)
    ids = set()
    for a, b, _, d, _, f in matriz.iter_rows(max_col=6):
        if a.value in por_cp:
            caso = por_cp[a.value]
            ids.add(a.value)
            if b.value != caso['titulo']:
                raise ValueError(f'{a.value} no corresponde a la matriz.')
            if d.value != caso['estado_excel']:
                cambios_matriz[d.coordinate] = caso['estado_excel'], estilos[caso['estado_excel']]
            if f.value != caso['comentario_excel']:
                cambios_matriz[f.coordinate] = caso['comentario_excel'], f.style_id
        elif isinstance(b.value, str) and b.value != total and re.match(r'^\d+ casos · \d+ PASE ·', b.value):
            cambios_matriz[b.coordinate] = total, b.style_id
    ids_ficha = set()
    for cp, resultado, nota in fichas_excel(fichas):
        caso = por_cp[cp]
        ids_ficha.add(cp)
        texto = f"{caso['estado_excel']}\n{caso['real_excel']}"
        if resultado.value != texto:
            cambios_fichas[resultado.coordinate] = texto, estilos[caso['estado_excel']]
        if nota.value != caso['comentario_excel']:
            cambios_fichas[nota.coordinate] = caso['comentario_excel'], nota.style_id
    if ids != set(por_cp) or ids_ficha != ids:
        raise ValueError('El Excel no contiene todos los ID de la matriz.')
    return cambios_matriz, cambios_fichas


def parchear_hoja(xml, cambios):
    # Mantiene intactos el estilo global, el diseño y las demás celdas del libro fuente.
    # El libro SevenToy guarda el texto de estas celdas con t="str".
    referencias = set()

    def actualizar(coincidencia):
        referencia = coincidencia['referencia']
        if referencia not in cambios:
            return coincidencia[0]
        referencias.add(referencia)
        valor, estilo = cambios[referencia]
        prefijo = coincidencia['prefijo'] or ''
        return f'<{prefijo}c r="{referencia}" s="{estilo}" t="str"><{prefijo}v>{escape(valor)}</{prefijo}v></{prefijo}c>'

    nuevo = re.sub(r'<(?P<prefijo>x:)?c\b(?=[^>]*\br="(?P<referencia>[A-Z]+\d+)")[^>]*(?<!/)>.*?</(?:x:)?c>',
                   actualizar, xml, flags=re.DOTALL)
    if referencias != cambios.keys():
        raise ValueError('Faltan celdas editables en el libro de origen.')
    return nuevo


def actualizar_excel(origen, destino):
    if origen.resolve() == destino.resolve():
        raise ValueError('Genera primero una copia del original para revisión.')
    libro = load_workbook(origen)
    if libro.sheetnames != ['Matriz de Pruebas', 'Casos de Prueba']:
        raise ValueError('El libro aprobado debe tener las dos hojas de SevenToy.')
    cambios = actualizaciones(libro, cargar_casos())
    por_archivo = {f'xl/worksheets/sheet{i}.xml': cambios_hoja for i, cambios_hoja in enumerate(cambios, 1)}
    with ZipFile(origen) as original, ZipFile(destino, 'w') as copia:
        for pieza in original.infolist():
            datos = original.read(pieza)
            if pieza.filename in por_archivo:
                datos = parchear_hoja(datos.decode('utf-8'), por_archivo[pieza.filename]).encode('utf-8')
            copia.writestr(pieza, datos)
    print(f'Excel: {len(cambios[0])} celdas de matriz y {len(cambios[1])} de fichas actualizadas.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('origen', type=Path)
    cli.add_argument('destino', type=Path)
    argumentos = cli.parse_args()
    actualizar_excel(argumentos.origen, argumentos.destino)
