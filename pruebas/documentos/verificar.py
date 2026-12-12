"""Compara los archivos terminados con las fichas, sus recuentos y evidencias."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from actualizar_excel import fichas_excel
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from evidencias_informes import origenes, privado
from fuentes import (
    AREAS,
    ASEGURAR_PRIVACIDAD,
    INFORMES,
    INFORMES_INICIALES,
    PRUEBAS,
    cargar_casos,
    contar,
    leer,
    metadatos,
    titulo_informe,
    total_excel,
)
from informes import evidencia_caso, total_texto
from informes_detallados import (
    CABECERA,
    CODIGOS,
    FILAS,
    PREFIJOS_COMPARTIDOS,
    cargar_detalles,
    codigo_evidencia,
    titulo_caso,
)
from mediciones_informes import CABECERA_CARGA, CABECERA_TERRA, carga, traza_terra
from openpyxl import load_workbook
from pypdf import PdfReader


def comprobar(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def verificar_excel(carpeta, casos, responsable, formato_inicial=False):
    libro = load_workbook(carpeta / 'casos de prueba.xlsx')
    comprobar(libro.sheetnames == ['Matriz de Pruebas', 'Casos de Prueba'], 'Hojas inesperadas en el Excel.')
    matriz, fichas = libro.worksheets
    comprobar(libro.properties.creator == responsable, 'Autoría incorrecta en el Excel.')
    if formato_inicial:
        comprobar(libro.properties.lastModifiedBy == responsable, 'Última edición incorrecta en el Excel.')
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
    comprobar(sum(c.value == total_excel(casos) for fila in matriz for c in fila) == 1,
              'Total visible incorrecto en la matriz de Excel.')
    resultados = {
        cp: (resultado.value, nota.value)
        for cp, resultado, nota in fichas_excel(fichas)
    }
    comprobar(len(resultados) == len(ids) and set(resultados) == set(ids), 'Las fichas no cubren la matriz.')
    for cp, (real, nota) in resultados.items():
        caso = por_cp[cp]
        comprobar(real == f"{caso['estado_excel']}\n{caso['real_excel']}" and nota == caso['comentario_excel'],
                  f'Estado, resultado o evidencia incorrectos en {cp}.')
    ids_ficha = []
    for a, b, *_ in fichas.iter_rows(max_col=4):
        if a.value != 'Nro de Caso':
            continue
        caso = por_cp[b.value]
        ids_ficha.append(b.value)
        comprobar(b.comment and b.comment.text == f"Ficha: {caso['ruta']}/README.md",
                  f'Nota ausente en ficha {b.value}')
        if not formato_inicial:
            continue
        inicio = a.row
        comprobar((fichas[f'B{inicio + 2}'].value, fichas[f'B{inicio + 4}'].value,
                   fichas[f'B{inicio + 5}'].value, fichas[f'B{inicio + 6}'].value) ==
                  (caso['clase'], caso['rol'], responsable, caso['login']),
                  f'Metadatos de ficha incorrectos en {b.value}')
        primera = inicio + 8
        ultima = primera + len(caso['pasos']) - 1
        comprobar(fichas[f'B{primera}'].value == caso['datos'] and fichas[f'C{primera}'].value == caso['esperado'],
                  f'Datos o salida esperada incorrectos en {b.value}')
        comprobar(fichas[f'D{ultima}'].value == f"{caso['estado_excel']}\n{caso['real_excel']}",
                  f'Resultado real incorrecto en {b.value}')
        comprobar(fichas[f'B{ultima + 1}'].value == caso['comentario_excel'],
                  f'Comentario de evidencia incorrecto en {b.value}')
        comprobar([fichas[f'A{fila}'].value for fila in range(primera, ultima + 1)] ==
                  [f'Paso {i}: {paso}' for i, paso in enumerate(caso['pasos'], 1)], f'Pasos incorrectos en {b.value}')
    comprobar(ids_ficha == ids, 'Las fichas tienen IDs distintos o en otro orden.')
    for hoja in libro.worksheets:
        for fila in hoja:
            for c in fila:
                if isinstance(c.value, str):
                    privado(c.value, f'{hoja.title}!{c.coordinate}')
                    comprobar(not MARCADOR.search(c.value), f'Marcador de pendiente en {hoja.title}!{c.coordinate}.')
    print(f'Excel: dos hojas, {len(ids)} fichas, {len(grupos)} grupos y {dict(estados)}.')


def normalizar(texto):
    return ' '.join(texto.split())


def verificar_informes(carpeta, casos, responsable):
    for nombre, prefijo, _ in INFORMES_INICIALES:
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


INDICE_CASOS = ['ID', 'Caso', 'Estado', 'Evidencia']
CASOS_ESPERADOS = {'UN': 12, 'CB': 10, 'E2E': 8, 'FU': 16, 'IN': 10, 'AG': 8, 'HU': 8, 'CN': 18, 'CA': 6}
MARCADOR = re.compile(
    r'\b(?:TODO|TBD|POR COMPLETAR|EVIDENCIA PENDIENTE|PENDIENTE DE REGISTRO|CAPTURA PENDIENTE)\b',
    re.IGNORECASE,
)
NUMERO_TABLA = re.compile(r'^Tabla (\d+)\.$')
ID_CASO = re.compile(r'\b(?:HU|EF|UB|CN|CA|IT)-\d{2,}\b')


def celdas(tabla):
    return [[celda.text for celda in fila.cells] for fila in tabla.rows]


def estados_matriz(casos):
    matriz = json.loads(leer(PRUEBAS / 'matriz.json'))
    identidad = [(registro[0], registro[1]) for registro in matriz]
    comprobar(identidad == [(c['anterior'], c['tipo']) for c in casos], 'La relación de casos difiere de matriz.json.')
    # matriz.json contiene el plan. El índice de la matriz y resultado.json contienen los estados.
    estados = dict(re.findall(
        r'^\| \[([\d.]+)\]\([^)]*\) \| [^|]+ \| [^|]+ \| [^|]+ \| ([A-Z ]+) \|',
        leer(PRUEBAS / 'README.md'), re.MULTILINE,
    ))
    comprobar(estados == {c['anterior']: c['estado'] for c in casos}, 'Los estados difieren del índice de la matriz.')
    return estados


def verificar_indice(word, paginas, nombre):
    titulos = [p.text for p in word.paragraphs if p.style.name == 'Heading 1']
    indice, = [i for i, pagina in enumerate(paginas) if 'Tabla de contenidos' in pagina]
    titulos_indice = re.findall(r'^\s*(.+?)\s*\.{4,}[. \t]*(\d+)[ \t]*$', paginas[indice], re.MULTILINE)
    comprobar([normalizar(t) for t, _ in titulos_indice] == titulos, f'Índice sin actualizar en {nombre}.')
    for titulo, pagina in titulos_indice:
        numero = int(pagina)
        comprobar(
            1 <= numero <= len(paginas) and normalizar(titulo) in normalizar(paginas[numero - 1]),
            f'Página {numero} incorrecta en el índice de {nombre}: {titulo}.',
        )


def verificar_fichas(word, seleccion, detalles, estados):
    por_titulo = {titulo_caso(c): c for c in seleccion}
    bloques = [
        b for b in word.iter_inner_content()
        if not (isinstance(b, Paragraph) and NUMERO_TABLA.fullmatch(b.text))
    ]
    posiciones = [i for i, p in enumerate(bloques) if isinstance(p, Paragraph) and p.text in por_titulo]
    comprobar([bloques[i].text for i in posiciones] == list(por_titulo), 'Hay fichas repetidas, ausentes o reordenadas.')
    figuras = 0
    for posicion in posiciones:
        encabezado, resumen, _, detalle = bloques[posicion:posicion + 4]
        caso = por_titulo[encabezado.text]
        id_caso = caso['id_informe']
        configuracion = detalles[caso['anterior']]
        valores = (configuracion['rol'], estados[caso['anterior']], codigo_evidencia(caso))
        comprobar(isinstance(resumen, Table) and celdas(resumen) == [
            [f'{campo}\n{valor}' for campo, valor in zip(CABECERA, valores)]
        ], f'Cabecera incorrecta en {id_caso}.')
        comprobar(isinstance(detalle, Table), f'Falta la tabla de detalle en {id_caso}.')
        filas = celdas(detalle)
        comprobar(all(len(fila) == 2 for fila in filas)
                  and tuple(fila[0] for fila in filas) == FILAS
                  and all(fila[1].strip() for fila in filas), f'Filas incorrectas en {id_caso}.')
        comprobar(filas[2][1] == caso['clase'], f'Tipo incorrecto en {id_caso}.')
        pasos = [f'{i}) {paso}' for i, paso in enumerate(configuracion['pasos'], 1)]
        comprobar(filas[6][1].splitlines() == pasos and 'ejecutar.py' not in filas[6][1],
                  f'Pasos incorrectos en {id_caso}.')
        comprobar(filas[7][1] == caso['esperado'] and filas[8][1] == caso['real'],
                  f'Resultado incorrecto en {id_caso}.')
        comprobar((filas[9][1] == 'Ninguna.') == (caso['estado'] == 'PASE'),
                  f'Incidencias inconsistentes en {id_caso}.')
        inicio = posicion + 4
        if caso['tipo'] == 'agentes':
            verificar_tabla_adicional(bloques, inicio, CABECERA_TERRA, traza_terra(caso['anterior']), id_caso)
            inicio += 2
        origen = ', '.join(a.name for a in origenes(caso, configuracion))
        imagen, pie, fuente = bloques[inicio:inicio + 3]
        figuras += 1
        comprobar(isinstance(imagen, Paragraph) and len(imagen._p.xpath('.//w:drawing')) == 1,
                  f'Falta la figura {figuras} en {id_caso}.')
        comprobar(pie.text.startswith(f'Evidencia {figuras}. ') and
                  fuente.text == 'Fuente: elaboración propia a partir de la ejecución verificada de Statia '
                  f'({id_caso}, {origen}).', f'Pie incorrecto en {id_caso}.')
        fin = inicio + 3
        if caso['tipo'] == 'carga':
            verificar_tabla_adicional(bloques, fin, CABECERA_CARGA, carga(caso['anterior']), id_caso)
            fin += 2
        comprobar(isinstance(bloques[fin], Paragraph) and bloques[fin].style.name.startswith('Heading'),
                  f'Hay bloques adicionales en la ficha {id_caso}.')
    comprobar(figuras == len(word.inline_shapes), 'La cantidad de figuras de Word es incorrecta.')
    return figuras


def verificar_tabla_adicional(bloques, posicion, cabecera, datos, id_caso):
    titulo, tabla = bloques[posicion:posicion + 2]
    comprobar(isinstance(titulo, Paragraph) and isinstance(tabla, Table) and datos and celdas(tabla) == [
        list(cabecera), *[list(map(str, fila)) for fila in datos],
    ], f'Tabla adicional incorrecta en {id_caso}.')


def verificar_detallados(carpeta, casos, responsable, codigos):
    estados = estados_matriz(casos)
    comprobar(len(casos) == sum(CASOS_ESPERADOS.values()) and set(estados.values()) == {'PASE'},
              'La entrega debe acreditar los 96 casos en PASE.')
    for nombre, codigo, tipos in INFORMES:
        if codigo not in codigos:
            continue
        base = carpeta / titulo_informe(nombre)
        word = Document(base.with_suffix('.docx'))
        pdf = PdfReader(base.with_suffix('.pdf'))
        comprobar(word.core_properties.author == pdf.metadata.author == responsable,
                  f'Autoría incorrecta en {nombre}.')
        if codigo in PREFIJOS_COMPARTIDOS:
            comprobar(word.core_properties.last_modified_by == responsable,
                      f'Última edición incorrecta en {nombre}.')
        seleccion = [c for c in casos if c['informe'] == nombre]
        comprobar(len(seleccion) == CASOS_ESPERADOS[codigo] and {c['tipo'] for c in seleccion} == set(tipos),
                  f'Número o tipo de casos incorrecto en {nombre}.')
        figuras = verificar_fichas(word, seleccion, cargar_detalles(seleccion), estados)
        paginas = [pagina.extract_text() for pagina in pdf.pages]
        verificar_indice(word, paginas, nombre)
        contenido = normalizar(' '.join(paginas))
        comprobar(all(pagina.strip() for pagina in paginas), f'Página vacía en {nombre}.')
        comprobar(contenido.count(total_texto(contar(seleccion))) == 2, f'Totales incorrectos en {nombre}.')
        comprobar(sum(len(pagina.images) for pagina in pdf.pages) == figuras == CASOS_ESPERADOS[codigo],
                  f'Imágenes incompletas en {nombre}.')
        for caso in seleccion:
            fichas_pdf = [normalizar(pagina) for pagina in paginas if titulo_caso(caso) in normalizar(pagina)]
            comprobar(len(fichas_pdf) == 1 and all(campo in fichas_pdf[0] for campo in (*CABECERA, *FILAS)),
                      f'Ficha de PDF incompleta en {caso["id_informe"]}.')
        for i, pagina in enumerate(pdf.pages):
            pies = re.findall(r'\bEvidencia \d+\.', paginas[i])
            fuentes = paginas[i].count('Fuente: elaboración propia a partir de la ejecución verificada de Statia')
            comprobar(len(pagina.images) == len(pies) == fuentes, f'Figura separada de su pie en {nombre}, página {i + 1}.')
        esperadas = [[c['id_informe'], c['titulo'], c['estado'], codigo_evidencia(c)] for c in seleccion]
        comprobar(any(celdas(t) == [INDICE_CASOS, *esperadas] for t in word.tables),
                  f'Índice de casos incorrecto en {nombre}.')
        trazabilidad = [[c['id_informe'], c['cp'], c['anterior'], f'{c["ruta"]}/README.md'] for c in seleccion]
        inventario = [[codigo_evidencia(c), str(i), '\n'.join(c['evidencias']), c['estado']]
                      for i, c in enumerate(seleccion, 1)]
        tablas = [celdas(t) for t in word.tables]
        comprobar([['ID del informe', 'ID en Excel', 'ID de matriz', 'Ficha de ejecución'], *trazabilidad] in tablas,
                  f'Anexo de trazabilidad incorrecto en {nombre}.')
        comprobar([['ID', 'Figuras', 'Archivos de evidencia', 'Estado'], *inventario] in tablas,
                  f'Inventario de evidencias incorrecto en {nombre}.')
        comprobar(set(ID_CASO.findall(contenido)) ==
                  {c['id_informe'] for c in seleccion}, f'IDs incorrectos en {nombre}.')
        texto_word = ' '.join(word.element.body.xpath('.//w:t/text()'))
        comprobar(re.findall(r'\bEvidencia (\d+)\.', contenido) == [str(i) for i in range(1, figuras + 1)],
                  f'Numeración de las figuras incorrecta en {nombre}.')
        if codigo in PREFIJOS_COMPARTIDOS:
            verificar_secciones(word, paginas, codigo, contenido)
        for salida in (texto_word, contenido):
            privado(salida, nombre)
            comprobar(not MARCADOR.search(salida), f'Marcador de pendiente en {nombre}.')
        print(f'{nombre}: {len(pdf.pages)} páginas, {figuras} imágenes, {total_texto(contar(seleccion))}.')


def verificar_secciones(word, paginas, codigo, contenido):
    esperadas = (
        'Control del documento', 'Resumen ejecutivo', '1. Introducción y objetivo', '2. Sistema bajo prueba',
        '3. Entorno de pruebas', '4. Método de prueba', '5. Escenarios ejecutados', '6. Resultado consolidado',
        '7. Hallazgos', '8. Conclusiones', 'Anexo A. Matriz de trazabilidad', 'Anexo B. Inventario de evidencias',
        'Anexo C. Fuentes técnicas revisadas',
    )
    comprobar(tuple(p.text for p in word.paragraphs if p.style.name == 'Heading 1') == esperadas,
              f'Secciones incorrectas en {codigo}.')
    numeracion = [str(i) for i in range(1, len(word.tables) + 1)]
    comprobar([m[1] for p in word.paragraphs if (m := NUMERO_TABLA.fullmatch(p.text))] == numeracion
              and re.findall(r'\bTabla (\d+)\.', contenido) == numeracion,
              f'Numeración de tablas incorrecta en {codigo}.')
    comprobar(f'El prefijo {PREFIJOS_COMPARTIDOS[codigo]} se comparte' in contenido,
              f'Falta explicar el prefijo compartido en {codigo}.')
    comprobar(contenido.count('Traza de la conversación') == (CASOS_ESPERADOS[codigo] if codigo == 'AG' else 0),
              f'Trazas conversacionales fuera de su informe en {codigo}.')
    for numero, pagina in enumerate(paginas, 1):
        comprobar(re.search(rf'^.+\|[ \t]+Página[ \t]+{numero}[ \t]*$', pagina, re.MULTILINE),
                  f'Número de página incorrecto en {codigo}, página {numero}.')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('carpeta', type=Path)
    cli.add_argument('--informes', nargs='+', choices=CODIGOS, help='Verifica solo los informes detallados elegidos.')
    cli.add_argument('--formato-inicial', action='store_true', help='Verifica los informes de la primera versión.')
    args = cli.parse_args()
    carpeta = args.carpeta
    casos = cargar_casos(INFORMES_INICIALES) if args.formato_inicial else cargar_casos()
    responsable = metadatos()['responsable']
    if args.informes:
        verificar_detallados(carpeta, casos, responsable, args.informes)
        return
    verificar_excel(carpeta, casos, responsable, args.formato_inicial)
    if args.formato_inicial:
        verificar_informes(carpeta, casos, responsable)
    else:
        verificar_detallados(carpeta, casos, responsable, CODIGOS)
    total = '| **Total** | ' + ' | '.join(map(str, contar(casos))) + ' |'
    resumen = leer(carpeta / 'resumen_resultados.md')
    comprobar(resumen.count(total) == 2, 'Total incorrecto en el resumen.')
    informes = INFORMES_INICIALES if args.formato_inicial else INFORMES
    enlaces = [f'{quote(titulo_informe(nombre))}.{extension}' for nombre, _, _ in informes
               for extension in ('docx', 'pdf')]
    comprobar(re.findall(r'\[(?:Word|PDF)\]\(([^)]*)\)', resumen) == enlaces,
              'Los enlaces del resumen difieren de los informes de la entrega.')


if __name__ == '__main__':
    main()
