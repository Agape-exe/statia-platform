"""Redacta los informes Word y el resumen a partir de la ejecución registrada."""

import json
import re
from pathlib import Path
from urllib.parse import quote

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from fuentes import INFORMES, PRUEBAS, TIPOS, contar, leer, titulo_informe
from PIL import Image

AZUL = '2E74B5'
OSCURO = '0B2545'
GRIS = '5B6573'
TINTA = '1F2937'
VERDE = 'E2F0D9'
AMARILLO = 'FFF2CC'

PERFILES = {
    'HU': {
        'sistema': 'El frontend muestra la pantalla de acceso y protege la navegación privada. FastAPI expone salud y exige autenticación en las rutas privadas.',
        'alcance': 'Comprobar arranque local, salud, CORS, acceso y redirección, Supabase Auth, listado mínimo de base de datos y Storage, presencia de la clave de Terra y disponibilidad pública.',
        'entorno': 'Windows 11, Microsoft Edge con Playwright 1.65.3, FastAPI servido por Uvicorn y Vite en puertos locales.',
        'metodo': 'Usar GET y preflight en local, abrir acceso y panel en Edge y listar recursos de Supabase con la cuenta autorizada. Para producción se hacen dos GET sin seguir redirecciones.',
        'criterio': 'Contrastar los códigos HTTP, permisos de CORS, redirección, carga del panel y presencia de la clave con la salida esperada de cada ficha.',
        'cierre': 'El humo registra la disponibilidad de cada dependencia, el acceso y la protección inicial. La comprobación de la clave se limita a su presencia.',
    },
    'EF': {
        'sistema': 'La interfaz React y TypeScript usa Supabase Auth y proyectos. FastAPI atiende contexto, ingesta, corrección y resultados con la sesión de la usuaria.',
        'alcance': 'Cubrir alta, acceso y reingreso, proyectos y contexto, asociación de archivos con y sin instrumento, consulta y recuperación de Datos y Resultados, y variantes de corrección y descarga.',
        'entorno': 'Windows 11, Edge 158.0.4370.61 con Playwright 1.65.3 para los recorridos automatizados, Vite y FastAPI locales. El alta manual se hizo en http://localhost:5173. Supabase y Terra se usaron en los recorridos registrados que los requieren.',
        'metodo': 'Los recorridos automatizados comprueban pantallas, respuestas y persistencia. En el alta histórica, la usuaria abrió el enlace de su buzón. Se usan cuentas de pruebas y entradas sintéticas. La ficha del reintento identifica la respuesta 503 inyectada y el GET real que la siguió.',
        'criterio': 'El recorrido alcanza la salida esperada registrada en su ficha. Los casos de persistencia requieren comprobar el dato al volver a abrirlo. Corrección exige descargar una copia y comprobar la integridad del original.',
        'cierre': 'El alta llegó al panel tras incorporar el destino local a Redirect URLs. El filtro por identificador recuperó el análisis cuando el selector mostraba dos opciones llamadas «Nueva conversación». La conversión descargó una copia XLSX y conservó el SAV original.',
    },
    'UB': {
        'sistema': 'El frontend usa React y TypeScript. Las unidades de Python incluyen perfilado, lectura, formatos, instrumentos, contexto y exportación de resultados de FastAPI.',
        'alcance': 'Documentar las suites históricas, los recuentos por módulo de frontend y backend, y la cobertura medida de líneas y ramas por archivo.',
        'entorno': 'Windows 11, Node 24.13.0, Vitest 5.1.1 con jsdom, Python 3.12.10, pytest 9.2.0 y Coverage.py 7.18.0.',
        'metodo': 'Vitest y pytest ejecutan selecciones sin proveedores. Coverage.py conserva por archivo la selección base y la ampliada, incluyendo el lector de ingesta en proceso hijo. Las pruebas históricas habilitan LEGACY_CHAT en conftest.',
        'criterio': 'Las selecciones deben completar sus aserciones y producir registros. La cobertura se acompaña de su denominador. La suite completa debe contabilizar las 1.048 pruebas de referencia, sin fallos ni errores y con la omisión de Welch declarada.',
        'cierre': 'La suite de backend completó 49 módulos secuenciales en procesos aislados. Pasaron 1.047 pruebas con cero fallos, cero errores y una omisión declarada. Las mediciones de líneas y ramas conservan sus selecciones y denominadores.',
    },
    'CN': {
        'sistema': 'Los puntos observables son los formularios de autenticación, el contrato HTTP de contexto, el lector de archivos y el límite del flujo de carga.',
        'alcance': 'Probar particiones de acceso y de formatos y límites de contraseña, proyectos, contexto, filas y tamaño de carga.',
        'entorno': 'Windows 11. Edge con Playwright para los formularios. Python 3.12 y pytest para los contratos locales, con ASGI y el subproceso real de ingesta donde se documentó.',
        'metodo': 'Se eligen representantes de clases válidas o inválidas y pares en torno a los límites registrados. Se valida la salida visible o el código HTTP y, cuando aplica, el efecto sobre la persistencia.',
        'criterio': 'Las entradas admitidas alcanzan su destino o producen tabla. Las inválidas se rechazan con la validación o código esperado, y la revisión o los datos permanecen intactos cuando la ficha lo requiere.',
        'cierre': 'Las fichas muestran la respuesta de cada límite y clase de entrada. Los envíos interceptados acreditan el comportamiento de los formularios en el navegador.',
    },
    'CA': {
        'sistema': 'El medidor invoca la ingesta y las lecturas derivadas. Los escenarios HTTP usan Uvicorn local y cubren salud, protección de rutas, registros y exploración.',
        'alcance': 'Medir ingesta y consulta en distintos tamaños y formatos, concurrencia con y sin sesión, exploración repetida y memoria de los procesos de lectura.',
        'entorno': 'Windows 11, 8 procesadores lógicos y 15,9 GiB de RAM. Python 3.12.10, medidor de Statia y cliente HTTPX contra Uvicorn local para la concurrencia.',
        'metodo': 'Los ejecutores usan archivos sintéticos y originales de prueba, registran tiempos y muestrean RSS. Los lotes HTTP incluyen el contraste histórico entre salud y acceso anónimo, y consultas autenticadas de registros y exploración.',
        'criterio': 'Los resultados se comparan con las salidas esperadas por escenario. Los tiempos y los picos RSS se interpretan en el entorno local, sin un SLA externo.',
        'cierre': 'La ingesta completó los escenarios medidos. Datos ofreció perfil y vista previa hasta 500 columnas en la muestra. En el escenario de 1.000 columnas avisó del límite de la vista previa y permitió descargar el original intacto.',
    },
    'IT': {
        'sistema': 'Supabase aporta Auth, REST, Storage y RLS. FastAPI valida el JWT y persiste los manifiestos verificados producidos por Terra con Code Interpreter. El navegador muestra los resultados guardados.',
        'alcance': 'Comprobar autenticación, aislamiento de API y Storage entre cuentas, migraciones y políticas locales, trazabilidad del cálculo de Terra y comportamiento del agente.',
        'entorno': 'Windows 11. PGlite para migraciones y políticas locales. Supabase con cuentas de pruebas, Edge con Playwright y backend local en los flujos registrados. Terra y Code Interpreter se documentan con evidencia de la ejecución original.',
        'metodo': 'Comparar acceso propio, ajeno y anónimo desde REST, FastAPI y Storage, ejecutar migraciones y políticas en PostgreSQL local y contrastar estados y salidas guardadas de Terra.',
        'criterio': 'Se preserva el aislamiento y se recupera el manifiesto validado. Las respuestas cumplen las condiciones de aclaración, descripción, instrumento, ajuste de lectura o gráfico según cada ficha.',
        'cierre': 'El aislamiento se verificó en ambos sentidos y la credencial inválida recibió HTTP 401. FastAPI recuperó los manifiestos verificados. En la repetición de la petición ambigua, Terra pidió aclarar la comparación y quedaron cero análisis guardados.',
    },
}


def color(valor):
    return RGBColor.from_string(valor)


def sombrear(celda, fondo):
    sombra = OxmlElement('w:shd')
    sombra.set(qn('w:fill'), fondo)
    celda._tc.get_or_add_tcPr().append(sombra)


def tabla(doc, cabecera, filas, proporciones, carga=False, entera=False):
    ancho = doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin
    tabla = doc.add_table(rows=1, cols=len(cabecera))
    tabla.style = 'Table Grid'
    tabla.autofit = False
    for col, proporcion in zip(tabla.columns, proporciones):
        col.width = int(ancho * proporcion)
    propiedades = tabla.rows[0]._tr.get_or_add_trPr()
    propiedades.append(OxmlElement('w:tblHeader'))
    for i, valores in enumerate([cabecera, *filas]):
        fila = tabla.rows[0] if i == 0 else tabla.add_row()
        fila._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for celda, valor, col in zip(fila.cells, valores, tabla.columns):
            celda.width = col.width
            p = celda.paragraphs[0]
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.keep_with_next = i == 0 or (entera and i < len(filas))
            r = p.add_run(str(valor))
            r.font.size = Pt(9.5)
            if i == 0:
                sombrear(celda, 'F3F4F6' if carga else AZUL)
                r.bold = True
                r.font.color.rgb = color('000000' if carga else 'FFFFFF')
            elif i % 2 == 0:
                sombrear(celda, 'F4F5F7' if carga else 'EEF2F6')
    return tabla


def linea(doc, etiqueta, valor, unir=False):
    p = doc.add_paragraph()
    p.add_run(etiqueta + '  ').bold = True
    p.add_run(valor)
    p.paragraph_format.keep_with_next = unir


def configurar(doc, nombre, codigo):
    seccion = doc.sections[0]
    carga = codigo == 'CA'
    ancho, alto, lateral, vertical = (8.27, 11.69, 1.18, .98) if carga else (
        (8.5, 11, .75, .75) if codigo == 'EF' else (8.5, 11, 1, 1)
    )
    seccion.page_width, seccion.page_height = Inches(ancho), Inches(alto)
    seccion.left_margin = seccion.right_margin = Inches(lateral)
    seccion.top_margin = seccion.bottom_margin = Inches(vertical)
    seccion.header_distance = seccion.footer_distance = Inches(.45 if codigo == 'EF' else .5)
    fuente = 'Arial' if carga else 'Calibri'
    normal = doc.styles['Normal']
    normal.font.name = fuente
    normal.font.size = Pt(10.5 if codigo == 'EF' else 11)
    normal.font.color.rgb = color('000000' if carga else TINTA)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.08
    for nivel in (1, 2, 3):
        estilo = doc.styles[f'Heading {nivel}']
        estilo.font.name = fuente
        estilo.font.color.rgb = color('000000' if carga else (AZUL if nivel == 1 else '1F4D78'))
        estilo.font.size = Pt({1: 15 if carga or codigo == 'EF' else 16, 2: 12.5, 3: 11}[nivel])
        estilo.font.bold = True
        estilo.paragraph_format.space_before = Pt({1: 15, 2: 9, 3: 7}[nivel])
        estilo.paragraph_format.space_after = Pt(5)
    titulo = doc.styles['Title']
    titulo.font.name = fuente
    titulo.font.size = Pt(20 if carga else 28)
    titulo.font.bold = True
    titulo.font.color.rgb = color('000000' if carga else OSCURO)
    titulo.paragraph_format.space_after = Pt(10)
    borde_titulo = titulo.element.find('w:pPr/w:pBdr', namespaces=titulo.element.nsmap)
    if borde_titulo is not None:
        borde_titulo.getparent().remove(borde_titulo)
    caption = doc.styles['Caption']
    caption.font.name = fuente
    caption.font.size = Pt(9)
    caption.font.color.rgb = color(GRIS)
    caption.paragraph_format.space_before = Pt(1)
    caption.paragraph_format.space_after = Pt(10)

    props = doc.core_properties
    props.title = titulo_informe(nombre)
    props.subject = 'Taller integrador de Statia Platform'
    props.comments = ''
    if not carga and codigo != 'HU':
        cabecera = seccion.header.paragraphs[0].add_run(f'STATIA PLATFORM  |  {props.title.removesuffix(" Statia").upper()}')
        cabecera.font.size = Pt(8)
        cabecera.font.bold = True
        cabecera.font.color.rgb = color(GRIS)
    if carga:
        seccion.different_first_page_header_footer = True
    pie = seccion.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = pie.add_run(f'Statia Platform  |  ST-{codigo}  |  Página ')
    r.font.size = Pt(8)
    r.font.color.rgb = color(GRIS)
    campo = OxmlElement('w:fldSimple')
    campo.set(qn('w:instr'), 'PAGE')
    pie._p.append(campo)


def portada(doc, nombre, codigo, meta, totales):
    carga = codigo == 'CA'
    seccion = doc.sections[0]
    estilo_centrado = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    p.alignment = estilo_centrado
    p.paragraph_format.space_before = Pt(120 if not carga else 68)
    p.paragraph_format.space_after = Pt(14)
    r = p.add_run('TALLER INTEGRADOR' if carga else 'INFORME TÉCNICO DE CALIDAD')
    r.bold = True
    r.font.size = Pt(16 if carga else 10)
    r.font.color.rgb = color('000000' if carga else AZUL)
    titulos = {
        'HU': 'PRUEBAS DE\nHUMO', 'EF': 'PRUEBAS E2E\nY FUNCIONALES',
        'UB': 'PRUEBAS UNITARIAS\nY CAJA BLANCA', 'CN': 'PRUEBAS DE\nCAJA NEGRA',
        'IT': 'PRUEBAS DE INTEGRACIÓN\nY AGENTES TERRA',
    }
    p = doc.add_paragraph(titulos.get(codigo, f'PRUEBAS DE {nombre.upper()}'), 'Title')
    p.alignment = estilo_centrado
    p = doc.add_paragraph()
    p.alignment = estilo_centrado
    r = p.add_run('Statia Platform')
    r.font.size = Pt(17 if carga else 20)
    r.bold = True
    r.font.color.rgb = color('000000' if carga else AZUL)
    p = doc.add_paragraph('Taller integrador')
    p.alignment = estilo_centrado
    p.paragraph_format.space_after = Pt(28)
    p.runs[0].italic = not carga
    p.runs[0].font.color.rgb = color(GRIS)
    if not carga:
        franja = doc.add_table(rows=1, cols=5)
        franja.style = 'Table Grid'
        pases, observados, fallas, pendientes, total = totales
        for celda, numero, texto, fondo in zip(franja.rows[0].cells, (total, pases, observados, fallas, pendientes),
                                               ('Casos', 'PASE', 'OBSERVADO', 'FALLA', 'NO EJECUTADO'),
                                               ('E8EEF5', VERDE, AMARILLO if observados else 'E8EEF5', 'FCE8E6' if fallas else 'E8EEF5', 'E8EEF5')):
            sombrear(celda, 'FFFFFF' if codigo == 'HU' else fondo)
            celda.width = int((seccion.page_width - seccion.left_margin - seccion.right_margin) / 5)
            parrafo = celda.paragraphs[0]
            parrafo.alignment = estilo_centrado
            parrafo.paragraph_format.space_before = Pt(5)
            parrafo.paragraph_format.space_after = Pt(5)
            numero_run = parrafo.add_run(str(numero) + '\n')
            numero_run.font.size = Pt(17)
            numero_run.bold = True
            numero_run.font.color.rgb = color(OSCURO)
            parrafo.add_run(texto).font.size = Pt(9)
    p = doc.add_paragraph(f"Responsable del plan  {meta['responsable']}\nVersión  1.0\n{meta['fecha']}")
    p.alignment = estilo_centrado
    p.paragraph_format.space_before = Pt(32)
    doc.add_page_break()


def evidencia_caso(caso):
    capturas = [archivo for archivo in caso['evidencias'] if Path(archivo).suffix.lower() in ('.png', '.jpg', '.jpeg')]
    consola = [archivo for archivo in caso['evidencias'] if Path(archivo).suffix.lower() == '.txt']
    return capturas, consola


def ficha(doc, caso):
    inicio = len(doc.paragraphs)
    doc.add_heading(f"{caso['id_informe']} · {caso['titulo']}", 2)
    linea(doc, 'Clasificación', f"{caso['clase']} · {caso['area']} · Severidad {caso['severidad']}", unir=True)
    linea(doc, 'Escenario y datos', caso['datos'])
    if caso['login'] == 'cuenta de pruebas':
        linea(doc, 'Acceso', f"{caso['rol']} · cuenta de pruebas")
    for i, paso in enumerate(caso['pasos'], 1):
        linea(doc, f'Paso {i}', paso)
    linea(doc, 'Resultado esperado', caso['esperado'], unir=True)
    linea(doc, 'Resultado real', f"{caso['estado']} · {caso['real']}")
    for etiqueta, nota in caso['notas'].items():
        linea(doc, etiqueta, nota)
    capturas, consola = evidencia_caso(caso)
    if capturas:
        fuente = f'{len(capturas)} capturas' if len(capturas) > 1 else '1 captura'
        if consola:
            fuente += ' y salida de consola'
        doc.add_paragraph(f'Evidencia: {fuente}. Véase el anexo B.')
    elif consola:
        doc.add_paragraph('Evidencia: salida de consola. Véase el anexo B.')
    else:
        doc.add_paragraph('Evidencia pendiente de registro.')
    for p in doc.paragraphs[inicio:-1]:
        p.paragraph_format.keep_with_next = True


def comandos(doc, pares):
    for nombre, comando in pares:
        p = doc.add_paragraph()
        p.paragraph_format.keep_together = True
        p.add_run(nombre + '\n').bold = True
        r = p.add_run(comando)
        r.font.name = 'Consolas'
        r.font.size = Pt(9)


def resultado_cobertura(archivo):
    return re.findall(r'^(app/\S+|TOTAL)\s+(?:\d+\s+){4}(\d+%)', leer(archivo), re.MULTILINE)


def unidad(doc):
    doc.add_heading('Selecciones y comandos registrados', 2)
    comandos(doc, [
        ('Frontend desde frontend', 'npm.cmd test -- --no-color'),
        ('Backend desde backend, por módulo', 'python -m pytest -q tests/<módulo>.py'),
        ('Cobertura desde backend, por selección', 'python -m coverage run -m pytest -q <selección>'),
        ('Combinación y reporte', 'python -m coverage combine\npython -m coverage report -m <módulos>'),
        ('Lectores desde backend', 'python ../pruebas/caja-blanca/3.1/lectores.py'),
        ('Contrato de exportación desde backend', 'python -m pytest -q tests/test_chat_terra.py::test_results_module_lists_filters_and_exports_without_code'),
        ('Ampliación desde la raíz', 'backend/.venv/Scripts/python.exe pruebas/taller_ampliacion.py --bloque caja-blanca'),
    ])
    log = leer(PRUEBAS / 'caja-blanca/3.1/consola.txt')
    suites = re.findall(r'^(test_\S+\.py)\n.*?^(\d+) passed', log, re.MULTILINE | re.DOTALL)
    doc.add_paragraph(f'La selección de cobertura registró {sum(int(cantidad) for _, cantidad in suites)} aprobaciones. La configuración de Coverage.py activó líneas y ramas, ejecución paralela y patch de subprocesos.')
    tabla(doc, ['Suite de la selección de cobertura', 'Aprobadas'], suites, [.78, .22])
    doc.add_paragraph('La consola recoge los recuentos de la selección registrada. El ejecutor incluye pruebas de SAV/DTA con etiquetas y valores perdidos, formatos no admitidos e instrumentos XLSForm.')
    doc.add_heading('Cobertura medida', 2)
    base = PRUEBAS / 'caja-blanca/3.1'
    tabla(doc, ['Medición', 'Módulo o total', 'Cobertura'], [
        (medicion, modulo, porcentaje) for medicion, archivo in (
            ('Selección pytest', 'consola.txt'), ('Proceso lector', 'cobertura-lectores.txt'),
        ) for modulo, porcentaje in resultado_cobertura(base / archivo)
    ], [.22, .60, .18])
    doc.add_paragraph('El 43 % del informe inicial corresponde a una selección distinta. La medición directa del lector procesó entradas CSV, TSV y JSON y confirmó que los originales seguían intactos. Las fichas de la ampliación detallan líneas y ramas de cada archivo y conservan el JSON de ambas selecciones.')


def suites_backend(doc):
    doc.add_heading('Anexo C · Barrido de módulos y repeticiones', 1)
    doc.add_paragraph('Las cifras por módulo corresponden al barrido inicial. El anexo conserva los fallos y el timeout antes de consultar las repeticiones.')
    base = PRUEBAS / 'unitaria/3'
    filas = []
    for nombre, salida, codigo in re.findall(r'^\$ python -m pytest -q (tests/\S+\.py)\n(.*?)\nSalida (\d+)', leer(base / 'consola.txt'), re.MULTILINE | re.DOTALL):
        aprobadas = re.findall(r'\b(\d+) passed\b', salida)
        registro = f'{aprobadas[-1]} aprobadas' if aprobadas else 'Sin resumen de pytest'
        if codigo != '0':
            registro += f' · salida {codigo}'
        if nombre.endswith('/test_large_datasets.py'):
            registro += ' · 4 pruebas completadas antes del timeout a 480 s'
        filas.append((nombre.removeprefix('tests/'), registro))
    tabla(doc, ['Módulo de pytest', 'Resultado inicial'], filas, [.53, .47])
    doc.add_paragraph('Las tres selecciones fallidas aprobaron por separado. En el módulo de datasets grandes se completaron cuatro pruebas en el intento inicial, dos en la primera selección de repetición y diez en la segunda. Las selecciones de cobertura y el contrato de exportación se informan como ejecuciones específicas, con posible solapamiento con el barrido.')
    for archivo in ('repeticiones.txt', 'repeticion-datasets-grandes.txt'):
        comandos(doc, [(archivo, cmd.strip()) for cmd in re.findall(r'^\$ (.+)$', leer(base / archivo), re.MULTILINE)])


def suites_frontend(doc):
    doc.add_heading('Anexo D · Inventario de suites de frontend', 1)
    # El log consolidado de Vitest conserva los totales y el árbol de la rama conserva los nombres.
    suites = sorted(ruta.name for ruta in (PRUEBAS.parent / 'frontend/src/test').glob('*.test.*'))
    filas = [tuple(suites[i:i + 3] + [''] * (3 - len(suites[i:i + 3]))) for i in range(0, len(suites), 3)]
    doc.add_paragraph('Archivos de frontend/src/test en la rama del taller. El resultado de la ejecución consta en UB-01 y en su salida de consola.')
    tabla(doc, ['Archivo', 'Archivo', 'Archivo'], filas, [.34, .33, .33], entera=True)


def particiones(doc, casos):
    clases = {
        '1.1': ('Particiones de acceso', 'Correo vacío o inválido, contraseña vacía y cuenta de pruebas con credencial incorrecta.'),
        '1.2': ('Valor límite y clase inválida', '7 y 8 caracteres, confirmación diferente. Se interceptó el POST en el límite válido.'),
        '2.2': ('Valores límite y confirmación', '2.000/2.001 caracteres, 20/21 ítems, documento de más de 16.000 caracteres y confirmación omitida o falsa.'),
        '3.2': ('Particiones del lector', 'Tres codificaciones, tres separadores, encabezados vacíos y un identificador con ceros iniciales.'),
        '3.3': ('Clases de formatos', 'SAV, DTA, TSV y XLS en la clase admitida. ODS en la clase rechazada.'),
        '3.5': ('Valor límite', 'Tamaño exacto configurado y un byte por encima. El exceso devuelve HTTP 413.'),
        '1.13': ('Equivalencia', 'Arroba doble, dominio sin punto, espacio interno y correo etiquetado con contraseña vacía.'),
        '2.8': ('Equivalencia', 'Nombre vacío y formado solo por espacios.'),
        '2.9': ('Valor límite', '119, 120 y 121 caracteres en nombre.'),
        '2.10': ('Valor límite', '1.999, 2.000 y 2.001 caracteres en descripción.'),
        '2.11': ('Valor límite', 'JSON canónico de 16.000 y 16.001 caracteres.'),
        '3.13': ('Valor límite', 'Archivo de cero bytes.'),
        '3.14': ('Valor límite', 'Encabezado con cero registros.'),
        '3.15': ('Equivalencia', 'Contenido binario con extensión CSV.'),
        '3.16': ('Equivalencia', 'Tres columnas con el mismo encabezado.'),
        '3.17': ('Equivalencia', 'Barras verticales, UTF-8 con BOM y UTF-16 BE sin BOM.'),
        '3.18': ('Equivalencia', 'Archivo ARFF, formato fuera del contrato.'),
        '3.19': ('Valor límite', 'Dos y tres filas con el máximo configurado en dos.'),
    }
    filas = [(c['id_informe'], *clases[c['anterior']]) for c in casos if c['anterior'] in clases]
    doc.add_heading('Clases de equivalencia y valores límite', 2)
    tabla(doc, ['Caso', 'Técnica', 'Representantes ejecutados'], filas, [.15, .24, .61])


def rendimiento(doc):
    doc.add_heading('Comandos y parámetros de carga', 2)
    comandos(doc, [
        ('Medición local desde backend', 'python scripts/measure_large_datasets.py tesis-1700 tesis-6300 25m 1000col'),
        ('Caso HTTP desde la raíz', 'backend/.venv/Scripts/python.exe pruebas/ejecutar.py 4.4'),
    ])
    doc.add_paragraph('El escenario HTTP usa HTTPX y ThreadPoolExecutor con diez hilos. Mide la mediana, el valor en la posición 29 de las 30 latencias ordenadas (p95 del ejecutor) y el RSS muestreado de Uvicorn. Se enviaron 15 solicitudes a cada ruta.')
    doc.add_heading('Mediciones de ingesta y consulta', 2)
    registros = [json.loads(linea) for linea in leer(PRUEBAS / 'carga/4.3/consola.txt').splitlines() if linea.startswith('{')]
    tabla(doc, ['Escenario', 'Ingesta', 'RSS combinado', 'Consulta y exploración'], [
        (r['escenario'], f"{r['ingesta_s']} s", f"{r['ingesta_pico_total_mib']} MiB", r.get('error') or
         f"Última página de {r['ver_datos_filas']} filas en {r['ver_datos_ultima_pagina_s']} s. Exploración en {r['exploracion_s']} s.")
        for r in registros
    ], [.17, .16, .20, .47], carga=True)


def anexos(doc, casos, codigo):
    carga = codigo == 'CA'
    if carga:
        doc.add_page_break()
    doc.add_heading('Anexo A · Trazabilidad de casos', 1)
    tabla(doc, ['ID del informe', 'ID en Excel', 'ID anterior', 'Ficha de ejecución'], [
        (c['id_informe'], c['cp'], c['anterior'], f"{c['ruta']}/README.md") for c in casos
    ], [.18, .16, .14, .52], carga)
    doc.add_heading('Anexo B · Inventario de evidencias', 1)
    doc.add_paragraph('Los nombres de archivo se resuelven dentro de la carpeta de la ficha indicada en el anexo A. Las salidas de consola se conservan como archivos de evidencia de la ejecución.')
    tabla(doc, ['ID del informe', 'Salida de consola', 'Capturas'], [
        (c['id_informe'], '\n'.join(consola) or '—', '\n'.join(capturas) or '—')
        for c in casos for capturas, consola in [evidencia_caso(c)]
    ], [.18, .37, .45], carga)
    fotos = [(c, foto) for c in casos for foto in evidencia_caso(c)[0]]
    if not fotos:
        return
    if codigo != 'HU':
        doc.add_page_break()
    doc.add_heading('Anexo C · Capturas enmascaradas', 1)
    for i, (caso, foto) in enumerate(fotos, 1):
        ruta = PRUEBAS.parent / caso['ruta'] / foto
        with Image.open(ruta) as imagen:
            razon = imagen.width / imagen.height
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(0)
        p.add_run().add_picture(str(ruta), width=Inches(min(6.25, 3.55 * razon)))
        p = doc.add_paragraph(f"Figura {i}. {caso['id_informe']} · {Path(foto).stem.replace('-', ' ').replace('_', ' ')}", 'Caption')
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def informe(carpeta, nombre, codigo, casos, meta):
    salida = f'Pruebas de {nombre} Statia'
    doc = Document()
    carga = codigo == 'CA'
    perfil = PERFILES[codigo]
    configurar(doc, nombre, codigo)
    doc.core_properties.author = meta['responsable']
    doc.core_properties.last_modified_by = meta['responsable']
    totales = contar(casos)
    portada(doc, nombre, codigo, meta, totales)
    doc.add_heading('Control del documento', 1)
    tabla(doc, ['Campo', 'Detalle'], [
        ('Documento', salida), ('Código', f'ST-{codigo}'), ('Versión', '1.0'), ('Proyecto', 'Statia Platform'),
        ('Responsable del plan', meta['responsable']), ('Fecha del plan', meta['fecha']),
        ('Rama y base', f"{meta['rama']} · {meta['base']}"),
        ('Alcance documental', '1 caso registrado' if len(casos) == 1 else f'{len(casos)} casos registrados'),
    ], [.30, .70], carga)
    doc.add_heading('Historial de revisiones', 2)
    tabla(doc, ['Versión', 'Fecha', 'Descripción'], [
        ('1.0', meta['fecha'], 'Emisión del informe por tipo a partir de las fichas y evidencias del taller.'),
    ], [.15, .32, .53], carga)
    doc.add_heading('Resumen ejecutivo', 1)
    doc.add_paragraph(perfil['alcance'])
    linea(doc, 'Resultado', total_texto(totales) + '.')
    doc.add_paragraph(perfil['cierre'])
    doc.add_page_break()
    doc.add_heading('1. Introducción y objetivo', 1)
    doc.add_heading('1.1 Alcance', 2)
    doc.add_paragraph(perfil['alcance'])
    doc.add_heading('1.2 Criterios de aprobación', 2)
    doc.add_paragraph(perfil['criterio'])
    doc.add_heading('2. Sistema bajo prueba', 1)
    doc.add_paragraph(perfil['sistema'])
    doc.add_heading('3. Entorno de pruebas', 1)
    doc.add_paragraph(perfil['entorno'])
    doc.add_heading('4. Método de prueba', 1)
    doc.add_paragraph(perfil['metodo'])
    if codigo == 'UB':
        unidad(doc)
    elif codigo == 'CN':
        particiones(doc, casos)
    elif carga:
        rendimiento(doc)
    doc.add_heading('5. Escenarios y casos', 1)
    for caso in casos:
        ficha(doc, caso)
    doc.add_heading('6. Resultado consolidado', 1)
    tabla(doc, ['ID', 'Caso', 'Estado'], [(c['id_informe'], c['titulo'], c['estado']) for c in casos],
          [.16, .59, .25], carga, entera=len(casos) <= 12)
    doc.add_paragraph(total_texto(totales) + '.')
    doc.add_heading('7. Conclusiones', 1)
    doc.add_paragraph(perfil['cierre'])
    anexos(doc, casos, codigo)
    if codigo == 'UB':
        suites_backend(doc)
        suites_frontend(doc)
    doc.save(carpeta / (salida + '.docx'))


def total_texto(totales):
    pase, observado, falla, no_ejecutado, total = totales
    cantidad = '1 caso' if total == 1 else f'{total} casos'
    return f'{cantidad} · {pase} PASE · {observado} OBSERVADO · {falla} FALLA · {no_ejecutado} NO EJECUTADO'


def resumen(carpeta, casos, meta, informes=INFORMES):
    lineas = ['# Resumen de resultados de Statia Platform', '',
              f"{meta['fecha_estabilizacion']} · Taller integrador  ",
              f"Responsable de las pruebas: {meta['responsable']}  ",
              f"Rama `{meta['rama']}` · Base `{meta['base']}`", '', f"**{total_texto(contar(casos))}**", '']
    encabezado = ['| Tipo | PASE | OBSERVADO | FALLA | NO EJECUTADO | Total |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    def fila(nombre, resultados):
        return f'| {nombre} | ' + ' | '.join(map(str, resultados)) + ' |'
    lineas.extend(['## Recuento por tipo de prueba', '', *encabezado])
    lineas.extend(fila(nombre, contar(c for c in casos if c['tipo'] == tipo)) for tipo, nombre in TIPOS.items())
    lineas.extend([fila('**Total**', contar(casos)), '', '## Recuento por informe', '', *encabezado])
    for nombre, _, _ in informes:
        lineas.append(fila(nombre, contar(c for c in casos if c['informe'] == nombre)))
    lineas.extend([fila('**Total**', contar(casos)), '', '## Observaciones y hallazgos documentados', ''])
    hallazgos = {
        '1.4': 'Se incorporó http://localhost:5173/dashboard a Redirect URLs de Supabase Auth. El enlace confirmó el alta y abrió el panel.',
        '1.20': 'La repetición corrigió el HTTP 403 inicial. FastAPI devolvió HTTP 401 con el token inválido, '
                'mostró el mensaje de sesión vencida y devolvió HTTP 200 con la sesión válida.',
        '3': 'En Windows, una invocación ejecutó 49 módulos en procesos de pytest secuenciales y aislados '
             'en 83 min 59 s. De 1.048 pruebas, 1.047 pasaron, con cero fallos, cero errores y una omisión '
             'por falta de STATIA_WELCH_CSV. La estabilización restauró el estado de gráficos compartido '
             'y redujo el RSS acumulado que cuenta hacia la barrera de memoria del ejecutor estadístico.',
        '4.3': 'Las tablas de 300 y 500 columnas generaron vista previa con ingestas de 7,2 y 17,6 s. '
               'La de 1.000 columnas conservó el original en 7,7 s. Datos mostró el aviso de tabla '
               'demasiado ancha y permitió descargar los 10.044.001 bytes idénticos al original.',
        '4.12': 'El selector mostró dos opciones llamadas «Nueva conversación». El filtro por ID '
                'recuperó el resultado después de recargar y abrió su conversación de origen. '
                'Se reutilizó el manifiesto de 5.8 como dato de prueba, con cero turnos nuevos.',
        '5.7': 'Terra pidió aclarar qué comparar antes de analizar. En la repetición, la traza registró '
               'una solicitud de decisión y el listado de FastAPI devolvió cero análisis guardados.',
    }
    por_id = {c['anterior']: c for c in casos}
    for anterior, hallazgo in hallazgos.items():
        c = por_id[anterior]
        lineas.append(f"- **{anterior} · {c['titulo']} ({c['estado']}).** {hallazgo} Ficha `{c['ruta']}/README.md`.")
    lineas.append(
        '- **Storage privado.** Tras borrar proyectos temporales desde la interfaz, se eliminaron sus objetos '
        'con la sesión propietaria. En 4.3 el listado quedó vacío. El GET directo inicial devolvió 200 '
        'tras la descarga y, al repetirlo con una URL única y sin caché, devolvió 400 para los dos objetos.'
    )
    turnos = sum(bool(linea.strip()) for linea in leer(PRUEBAS / 'turnos.jsonl').splitlines())
    lineas.extend(['', '## Alcance de la generación', '',
                   f'La generación usa evidencias registradas y suma cero turnos. El consumo acumulado de OpenAI es {turnos} de 29 turnos.',
                   'El Excel presenta OBSERVADO como PASE CON OBSERVACIÓN y NO EJECUTADO como NO EJECUTADA. Las fichas e informes conservan el estado registrado.',
                   'Los lotes HTTP del Chat 2 miden FastAPI local con Supabase. La latencia y el consumo del dyno Basic en el despliegue permanecen pendientes.',
                   '', '## Archivos', '', '- [Matriz y fichas en Excel](casos%20de%20prueba.xlsx)'])
    for nombre, _, _ in informes:
        base = quote(titulo_informe(nombre))
        lineas.append(f'- {nombre} · [Word]({base}.docx) · [PDF]({base}.pdf)')
    (carpeta / 'resumen_resultados.md').write_text('\n'.join(lineas) + '\n', encoding='utf-8')
