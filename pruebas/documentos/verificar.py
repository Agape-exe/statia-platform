"""Compara los archivos terminados con las fichas, sus recuentos y evidencias."""

import argparse
import re
from collections import Counter
from pathlib import Path

from docx import Document
from fuentes import AREAS, ASEGURAR_PRIVACIDAD, INFORMES, cargar_casos, contar, leer, metadatos
from informes import evidencia_caso, total_texto
from openpyxl import load_workbook
from pypdf import PdfReader


def comprobar(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def verificar_excel(carpeta, casos, responsable):
    libro = load_workbook(carpeta / 'casos de prueba.xlsx')
    comprobar(libro.sheetnames == ['Matriz de Pruebas', 'Casos de Prueba'], 'Hojas inesperadas en el Excel.')
    matriz, fichas = libro.worksheets
    comprobar((libro.properties.creator, libro.properties.lastModifiedBy) == (responsable, responsable),
              'Propiedades de autoría incorrectas en el Excel.')
    comprobar(matriz['B4'].value == f'Plan de prueba creado por: {responsable}',
              'Responsable incorrecto en la cabecera de la matriz.')
    por_cp = {c['cp']: c for c in casos}
    estados = Counter()
    ids = []
    grupos = []
    for a, b, c, d, e, f in matriz.iter_rows(max_col=6):
        if str(a.value).startswith('GRUPO-'):
            grupos.append((a.value, b.value))
        if a.value not in por_cp:
            continue
        caso = por_cp[a.value]
        ids.append(a.value)
        comprobar((b.value, c.value, d.value, e.value) == (
            caso['titulo'], caso['area'], caso['estado_excel'], caso['severidad'],
        ), f'Matriz incorrecta para {a.value}')
        comprobar(a.comment and a.comment.text == f"Ficha: {caso['ruta']}/README.md"
                  and f.value == caso['comentario_excel'],
                  f'Trazabilidad ausente para {a.value}')
        estados[d.value] += 1
    comprobar(len(ids) == len(casos) and set(ids) == set(por_cp), 'IDs repetidos o ausentes en matriz.')
    comprobar(grupos == [(f'GRUPO-{i}.0', area) for i, area in enumerate(AREAS, 1)], 'Grupos incorrectos.')
    comprobar(estados == Counter(c['estado_excel'] for c in casos), 'Recuento incorrecto en matriz.')
    ids_ficha = []
    for a, b, *_ in fichas.iter_rows(max_col=4):
        if a.value != 'Nro de Caso':
            continue
        caso = por_cp[b.value]
        ids_ficha.append(b.value)
        comprobar(b.comment and b.comment.text == f"Ficha: {caso['ruta']}/README.md",
                  f'Nota ausente en ficha {b.value}')
        inicio = a.row
        comprobar((fichas[f'B{inicio + 2}'].value, fichas[f'B{inicio + 4}'].value,
                   fichas[f'B{inicio + 5}'].value, fichas[f'B{inicio + 6}'].value) ==
                  (caso['clase'], caso['rol'], responsable, caso['login']),
                  f'Metadatos de ficha incorrectos en {b.value}')
        primera = inicio + 8
        ultima = primera + len(caso['pasos']) - 1
        comprobar(fichas[f'B{primera}'].value == caso['datos'] and fichas[f'C{primera}'].value == caso['esperado'],
                  f'Datos o salida esperada incorrectos en {b.value}')
        comprobar(fichas[f'D{ultima}'].value == f"{caso['estado_excel']}\n{caso['real']}",
                  f'Resultado real incorrecto en {b.value}')
        comprobar(fichas[f'B{ultima + 1}'].value == caso['comentario_excel'],
                  f'Comentario de evidencia incorrecto en {b.value}')
        comprobar([fichas[f'A{fila}'].value for fila in range(primera, ultima + 1)] ==
                  [f'Paso {i}: {paso}' for i, paso in enumerate(caso['pasos'], 1)], f'Pasos incorrectos en {b.value}')
    comprobar(ids_ficha == ids, 'Las fichas tienen IDs distintos o en otro orden.')
    for hoja in libro.worksheets:
        comprobar(not any(ASEGURAR_PRIVACIDAD.search(str(c.value)) for fila in hoja for c in fila if c.value),
                  f'La hoja {hoja.title} contiene datos que requieren enmascaramiento.')
    print(f'Excel: dos hojas, {len(ids)} fichas, {len(grupos)} grupos y {dict(estados)}.')


def normalizar(texto):
    return ' '.join(texto.split())


def verificar_informes(carpeta, casos, responsable):
    for nombre, prefijo, _ in INFORMES:
        base = carpeta / f'Pruebas de {nombre} Statia'
        word = Document(base.with_suffix('.docx'))
        pdf = PdfReader(base.with_suffix('.pdf'))
        comprobar((word.core_properties.author, word.core_properties.last_modified_by, pdf.metadata.author) ==
                  (responsable, responsable, responsable), f'Autoría incorrecta en {nombre}.')
        paginas = [pagina.extract_text() for pagina in pdf.pages]
        contenido = normalizar(' '.join(paginas))
        comprobar(all(pagina.strip() for pagina in paginas), f'Página vacía en {nombre}')
        seleccion = [c for c in casos if c['informe'] == nombre]
        total = total_texto(contar(seleccion))
        comprobar(contenido.count(total) == 2, f'Recuento del PDF incorrecto en {nombre}')
        comprobar(sum(total in p.text for p in word.paragraphs) == 2, f'Recuento Word incorrecto en {nombre}')
        filas = next(t for t in word.tables if [c.text for c in t.rows[0].cells] == ['ID', 'Caso', 'Estado'])
        comprobar([[c.text for c in r.cells] for r in filas.rows[1:]] == [
            [c['id_informe'], c['titulo'], c['estado']] for c in seleccion
        ], f'Tabla consolidada incorrecta en {nombre}')
        esperadas = {c['id_informe'] for c in seleccion}
        comprobar(set(re.findall(r'\b(?:HU|EF|UB|CN|CA|IT)-\d{2,}\b', contenido)) == esperadas,
                  f'IDs incorrectos en el PDF de {nombre}')
        comprobar(len(word.inline_shapes) == sum(len(evidencia_caso(c)[0]) for c in seleccion),
                  f'Capturas Word incorrectas en {nombre}')
        comprobar(contenido.count('Evidencia: salida de consola.') == sum(
            not capturas and bool(consola) for capturas, consola in map(evidencia_caso, seleccion)
        ), f'Evidencia de consola incompleta en {nombre}')
        for c in seleccion:
            comprobar(f"{c['id_informe']} {c['cp']} {c['anterior']} {c['ruta']}/README.md" in contenido,
                      f'Trazabilidad ausente de {c["id_informe"]} en PDF')
        comprobar(not ASEGURAR_PRIVACIDAD.search(contenido), f'El PDF de {nombre} requiere enmascaramiento.')
        if prefijo == 'EF':
            comprobar('hallazgo de configuración' in contenido.lower() and
                      'http://localhost:5173/dashboard' in contenido and 'Redirect URLs' in contenido,
                      'Hallazgo de Supabase Auth ausente.')
        print(f'{nombre}: Word y PDF, {len(paginas)} páginas, {total}.')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('carpeta', type=Path)
    carpeta = cli.parse_args().carpeta
    casos = cargar_casos()
    responsable = metadatos()['responsable']
    verificar_excel(carpeta, casos, responsable)
    verificar_informes(carpeta, casos, responsable)
    total = '| **Total** | ' + ' | '.join(map(str, contar(casos))) + ' |'
    comprobar(leer(carpeta / 'resumen_resultados.md').count(total) == 2, 'Total incorrecto en el resumen.')


if __name__ == '__main__':
    main()
