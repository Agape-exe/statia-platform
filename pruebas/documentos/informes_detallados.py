
"""Genera Word con las fichas de ensayo y las imágenes revisadas."""

import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from evidencias_informes import imagen_local, origenes, preparar_imagenes, privado
from fuentes import INFORMES, PRUEBAS, cargar_casos, contar, leer, metadatos
from informes import (
    AZUL,
    GRIS,
    OSCURO,
    PERFILES,
    color,
    configurar,
    particiones,
    resumen,
    sombrear,
    tabla,
    total_texto,
)
from mediciones_informes import CABECERA_CARGA, CABECERA_TERRA, carga, traza_terra
from PIL import Image

DETALLES = Path(__file__).with_name('casos_informes.json')
CABECERA = ('Rol', 'Estado', 'Evidencia')
FILAS = (
    'Caso de uso asociado', 'Objetivo', 'Tipo de prueba', 'Entorno', 'Precondiciones',
    'Datos de entrada', 'Pasos', 'Resultado esperado', 'Resultado real', 'Incidencias',
)
ENTORNOS = {
    'HU': (
        ('Sistema operativo', 'Windows', 'Ejecución local de las comprobaciones'),
        ('Interfaz web', 'React, TypeScript y Vite', 'Pantalla de acceso y panel'),
        ('API', 'FastAPI y Uvicorn', 'Salud, protección de rutas y CORS'),
        ('Base de datos', 'Supabase REST y Storage', 'Listados en la sesión de prueba'),
        ('Navegador', 'Microsoft Edge y Playwright', 'Comprobaciones navegables registradas'),
    ),
    'CN': (
        ('Sistema operativo', 'Windows', 'Ejecución local de formularios y contratos'),
        ('Interfaz web', 'React, TypeScript y Vite', 'Validación de formularios'),
        ('API', 'FastAPI y pruebas ASGI', 'Contratos de contexto, carga y lectura'),
        ('Base de datos', 'Supabase Auth y dobles de almacenamiento', 'Autenticación o registro de escritura según la ficha'),
        ('Navegador', 'Microsoft Edge y Playwright', 'Entradas de formularios y observación del tráfico'),
    ),
    'UB': (
        ('Sistema operativo', 'Windows', 'Ejecución de las suites registradas'),
        ('Python', 'pytest, TestClient y Coverage.py', 'Unidades, contratos y cobertura de ramas'),
        ('Node.js / npm', 'Vitest y jsdom', 'Pruebas de componentes y servicios de frontend'),
        ('Aislamiento', 'Dobles de servicios y entradas de prueba', 'Comprobaciones por selección'),
    ),
    'EF': (
        ('Navegador', 'Edge, Playwright y alta manual', 'Acceso, recorridos y persistencia'),
        ('Aplicación local', 'Vite y FastAPI', 'Proyectos, Datos, chat, corrección y resultados'),
        ('Servicios', 'Supabase y Terra según la ficha', 'Sesión, Storage y resultados verificados'),
    ),
    'IT': (
        ('Servicios locales', 'FastAPI y PGlite', 'Validación de sesión, migraciones y políticas'),
        ('Servicios conectados', 'Supabase Auth, REST, Storage y Terra', 'Aislamiento y manifiestos de Code Interpreter'),
        ('Registro', 'Fichas, consolas y turnos.jsonl', 'Conciliación de resultados persistidos'),
    ),
    'CA': (
        ('Equipo', 'Windows 11 · 8 procesadores lógicos · 15,9 GiB', 'Medición local'),
        ('Procesos', 'Python 3.12.10, ingesta y Uvicorn', 'Derivación, lectura y memoria RSS'),
        ('Cliente', 'HTTPX y navegador en ejecución local', 'Concurrencia y descarga del original'),
    ),
}
FUENTES = {
    'HU': ('pruebas/vivo.py', 'pruebas/taller_ampliacion.py', 'pruebas/taller_navegador.py', 'backend/app/main.py'),
    'CN': ('pruebas/bordes.py', 'pruebas/taller_caja_negra.py', 'pruebas/taller_navegador.py', 'frontend/src/pages/AuthPage.tsx'),
    'UB': ('backend/tests/', 'frontend/src/test/', 'pruebas/taller_caja_blanca.py', 'pruebas/caja-blanca/3.1/lectores.py'),
    'EF': ('pruebas/vivo.py', 'pruebas/taller_chat2.py', 'pruebas/taller_chat3.py'),
    'IT': ('pruebas/taller_chat2.py', 'pruebas/taller_chat3.py', 'pruebas/turnos.jsonl'),
    'CA': ('pruebas/carga/4.3/medicion-repetida.txt', 'pruebas/carga/4.3/aviso-y-descarga.txt',
           'pruebas/carga/4.3/limpieza-verificada.txt', 'pruebas/taller_chat2.py'),
}


def cargar_detalles(casos):
    detalles = json.loads(leer(DETALLES))
    for caso in casos:
        anterior = caso['anterior']
        detalle = detalles.get(anterior)
        if not detalle or any(
            not detalle.get(campo) for campo in ('rol', 'entorno', 'precondiciones', 'pasos', 'objetivo', 'datos')
        ):
            raise ValueError(f'Faltan datos documentales del caso {anterior}.')
        if caso['estado'] != 'PASE' and not detalle.get('incidencias'):
            raise ValueError(f'Falta documentar la incidencia del caso {anterior}.')
        privado(' '.join([detalle['rol'], detalle['entorno'], detalle['precondiciones'], *detalle['pasos']]), anterior)
    return detalles


def seleccionar(casos, informe):
    return [caso for caso in casos if caso['informe'] == informe]


def codigo_evidencia(caso):
    return 'EV-' + caso['id_informe'].split('-')[1]


def titulo_caso(caso):
    return f'{caso["id_informe"]}. {caso["titulo"]}'


def tabla_caso(doc, filas, anchos, fondos):
    resultado = doc.add_table(rows=0, cols=len(anchos))
    resultado.style = 'Table Grid'
    resultado.autofit = False
    seccion = doc.sections[0]
    disponible = (seccion.page_width - seccion.left_margin - seccion.right_margin) / Pt(1)
    proporcion = min(1, disponible / sum(anchos))
    anchos = [ancho * proporcion for ancho in anchos]
    for columna, ancho in zip(resultado.columns, anchos):
        columna.width = Pt(ancho)
    for i, valores in enumerate(filas):
        fila = resultado.add_row()
        fila._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for j, (celda, valor, ancho) in enumerate(zip(fila.cells, valores, anchos)):
            celda.width = Pt(ancho)
            p = celda.paragraphs[0]
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.keep_with_next = i < len(filas) - 1
            r = p.add_run(valor)
            r.font.size = Pt(9.5)
            if len(filas) == 1:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.keep_with_next = True
                r.bold = True
                sombrear(celda, fondos[j])
            elif j == 0:
                r.bold = True
                r.font.color.rgb = color('1F4D78')
                sombrear(celda, fondos[j])
    return resultado


def separador(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = Pt(7)
    p.paragraph_format.keep_with_next = True


def ficha(doc, caso, detalle, imagenes, numero, nueva_pagina):
    titulo = doc.add_heading(titulo_caso(caso), 3)
    titulo.paragraph_format.page_break_before = nueva_pagina
    estado = caso['estado']
    tabla_caso(doc, [[f'{campo}\n{valor}' for campo, valor in zip(
        CABECERA, (detalle['rol'], estado, codigo_evidencia(caso))
    )]], (260, 90, 118), ('E8EEF5', 'E2F0D9' if estado == 'PASE' else 'FFF2CC', 'E8EEF5'))
    separador(doc)
    pasos = '\n'.join(f'{i}) {paso}' for i, paso in enumerate(detalle['pasos'], 1))
    valores = (
        caso['area'] + ' · ' + caso['titulo'], detalle['objetivo'],
        caso['clase'], detalle['entorno'], detalle['precondiciones'],
        detalle['datos'], pasos, caso['esperado'], caso['real'],
        detalle.get('incidencias', 'Ninguna.'),
    )
    privado('\n'.join(valores), caso['id_informe'])
    tabla_caso(doc, list(zip(FILAS, valores)), (111.6, 356.4), ('E8EEF5', 'FFFFFF'))
    origen = origenes(caso, detalle)
    for indice, archivo in enumerate(origen, 1):
        ruta = imagen_local(imagenes, caso, indice)
        if not ruta.is_file():
            raise ValueError(f'Falta la imagen revisada de {caso["id_informe"]}: {ruta.name}')
        numero += 1
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        with Image.open(ruta) as imagen:
            razon = imagen.width / imagen.height
        altura = detalle.get('altura_imagen', 3.35 if len(origen) == 1 else 2.30)
        seccion = doc.sections[0]
        maximo = (seccion.page_width - seccion.left_margin - seccion.right_margin) / Inches(1)
        ancho = min(maximo, 6.48, altura * razon)
        figura = p.add_run().add_picture(str(ruta), width=Inches(ancho))
        leyenda = leyenda_evidencia(archivo)
        figura._inline.docPr.set('descr', f'{caso["id_informe"]}. {leyenda}')
        caption = doc.add_paragraph(f'Evidencia {numero}. {leyenda}', 'Caption')
        caption.paragraph_format.keep_with_next = True
        caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fuente = doc.add_paragraph(
            f'Fuente: elaboración propia a partir de la ejecución verificada de Statia '
            f'({caso["id_informe"]}, {archivo.name}).', 'Fuente de evidencia'
        )
        fuente.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if caso['tipo'] == 'agentes':
        bloque(doc, 'Traza de la conversación', nivel=4)
        tabla(doc, CABECERA_TERRA, traza_terra(caso['anterior']), [.20, .47, .33], entera=True)
    if caso['tipo'] == 'carga':
        bloque(doc, 'Métricas registradas', nivel=4)
        tabla(doc, CABECERA_CARGA, carga(caso['anterior']), [.22, .13, .10, .15, .24, .16],
              carga=True, entera=True)
    return numero


def leyenda_evidencia(archivo):
    return {
        'acceso-local': 'Pantalla de acceso tras abrir una ruta privada',
        'acceso': 'Formulario de acceso tras el redireccionamiento desde Datos',
        'panel-enmascarado': 'Panel de proyectos después del inicio de sesión',
        'validacion-local': 'Mensaje de validación local del formulario',
        'credencial-rechazada': 'Rechazo de la credencial en la pantalla de acceso',
        'validacion-enmascarada': 'Validación local de contraseña vacía',
        'contraseñas-discrepantes': 'Mensaje al confirmar una contraseña diferente',
        'nombre-vacio': 'Validación de longitud de nombre de proyecto',
        'longitud-limite': 'Formulario de proyecto con el campo en el límite',
        'consola': 'Extracto de la consola de ejecución',
        'suite-completa': 'Resultado de la ejecución única de la suite de backend',
        'suite-estabilizada': 'Consolidado de la suite de backend por módulos aislados',
        'diagnostico-repeticion': 'Selecciones de diagnóstico posteriores al barrido completo',
        'cobertura-lectores': 'Medición de cobertura del proceso lector',
    }.get(archivo.stem, archivo.stem.replace('-', ' ').replace('_', ' ').capitalize())


def bloque(doc, titulo, texto=None, nivel=1, pagina=False):
    parrafo = doc.add_heading(titulo, nivel)
    if pagina:
        parrafo.paragraph_format.page_break_before = True
    if texto:
        doc.add_paragraph(texto)


def franja(doc, cifras, colores):
    tabla = tabla_caso(doc, [['\n'.join(map(str, par)) for par in cifras]], (156, 156, 156), colores)
    for celda, (numero, etiqueta) in zip(tabla.rows[0].cells, cifras):
        p = celda.paragraphs[0]
        p.clear()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(f'{numero}\n')
        r.bold, r.font.size, r.font.color.rgb = True, Pt(17), color(OSCURO)
        p.add_run(etiqueta).font.size = Pt(9)


def estilo(doc, nombre, codigo):
    configurar(doc, nombre, codigo)
    seccion = doc.sections[0]
    seccion.header_distance = seccion.footer_distance = Pt(35.4)
    if codigo == 'HU':
        seccion.footer.paragraphs[0].clear()
    else:
        pie = seccion.footer.paragraphs[0]
        pie.runs[0].text = f'{doc.core_properties.author}  |  Página '
    estilos = doc.styles
    estilos['Normal'].paragraph_format.line_spacing = 1.10
    for nivel in (1, 2, 3):
        estilo = estilos[f'Heading {nivel}']
        estilo.font.color.rgb = color(AZUL)
        estilo.font.size = Pt(16 if nivel != 2 else 13)
    caption = estilos['Caption']
    caption.font.color.rgb = color('1F4D78')
    caption.font.bold = True
    caption.paragraph_format.space_after = Pt(1)
    indice = estilos.add_style('Título del índice', WD_STYLE_TYPE.PARAGRAPH)
    indice.base_style = estilos['Normal']
    indice.font.size, indice.font.bold, indice.font.color.rgb = Pt(16), True, color(AZUL)
    indice.paragraph_format.space_after = Pt(8)
    indice.paragraph_format.page_break_before = True
    fuente = estilos.add_style('Fuente de evidencia', WD_STYLE_TYPE.PARAGRAPH)
    fuente.base_style = estilos['Normal']
    fuente.font.size = Pt(8)
    fuente.font.color.rgb = color(GRIS)


def portada(doc, nombre, codigo, meta, casos, detalles):
    pases, observados, _, _, total = contar(casos)
    subtitulos = {
        'HU': 'Arranque y disponibilidad de servicios',
        'UB': 'Unidades de frontend y backend y cobertura de ramas',
        'CN': 'Clases de equivalencia y valores límite',
    }
    titulos = {'HU': 'PRUEBAS DE\nHUMO', 'UB': 'PRUEBAS UNITARIAS\nY CAJA BLANCA', 'CN': 'PRUEBAS DE\nCAJA NEGRA'}
    encabezados = (
        ('INFORME TÉCNICO DE CALIDAD', 10, AZUL, True, 102, 12),
        (titulos.get(codigo, f'PRUEBAS DE {nombre.upper()}'), 28, OSCURO, True, 0, 8),
        ('Statia Platform', 20, AZUL, True, 0, 10),
        (subtitulos.get(codigo, 'Taller integrador'), 13, GRIS, False, 0, 27),
    )
    for texto, puntos, rgb, negrita, antes, despues in encabezados:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(antes)
        p.paragraph_format.space_after = Pt(despues)
        r = p.add_run(texto)
        r.font.size, r.font.color.rgb, r.bold = Pt(puntos), color(rgb), negrita
    cifras = [(total, 'casos ejecutados'), (pases, 'con estado PASE'), (observados, 'con estado OBSERVADO')]
    if codigo == 'CN':
        figuras = sum(len(origenes(caso, detalles[caso['anterior']])) for caso in casos)
        cifras = [(total, 'casos del plan trazados'), (pases, 'escenarios aprobados'), (figuras, 'evidencias incorporadas')]
    franja(doc, cifras, ('E8EEF5', 'E2F0D9', 'FFF2CC' if observados else 'E8EEF5'))
    p = doc.add_paragraph(
        f'Responsable: {meta["responsable"]}\nVersión: {"2.1" if codigo == "UB" else "2.0"}\n'
        f'Fecha del plan: {meta["fecha"]}'
    )
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(32)


def preliminares(doc, nombre, codigo, casos, perfil, meta):
    bloque(doc, 'Control del documento', pagina=True)
    campos = [
        ('Documento', f'Pruebas de {nombre} Statia'), ('Proyecto', 'Statia Platform'),
        ('Código documental', f'ST-{codigo}'), ('Versión', '2.1' if codigo == 'UB' else '2.0'), ('Estado', 'Final'),
        ('Responsable', meta['responsable']), ('Fecha', meta['fecha']),
    ]
    if codigo != 'CN':
        campos.append(('Repositorio evaluado', f'Agape-exe/statia-platform · {meta["rama"]}'))
    if codigo != 'UB':
        campos.append(('Alcance', perfil['alcance']))
    tabla(doc, ['Campo', 'Detalle'], campos, [.28, .72])
    bloque(doc, 'Historial de revisiones', nivel=2)
    revisiones = [
        ('1.0', meta['fecha'], meta['responsable'], 'Emisión del informe del taller.'),
        ('2.0', meta['fecha_repeticion'], meta['responsable'],
         'Formato de fichas con evidencias integradas. Resultados actualizados según la matriz del taller.'),
    ]
    if codigo == 'UB':
        revisiones.append(('2.1', meta['fecha_estabilizacion'], meta['responsable'],
                           'Pase de la suite completa en procesos aislados por módulo.'))
    tabla(doc, ['Versión', 'Fecha', 'Responsable', 'Descripción'], revisiones, [.12, .23, .22, .43])
    bloque(doc, 'Resumen ejecutivo', pagina=codigo == 'HU')
    doc.add_paragraph(total_texto(contar(casos)) + '.')
    doc.add_paragraph(perfil['alcance'])
    doc.add_paragraph(conclusion(codigo, casos))
    doc.add_paragraph('Tabla de contenidos', 'Título del índice')
    p = doc.add_paragraph()
    campo = OxmlElement('w:fldSimple')
    campo.set(qn('w:instr'), r'TOC \o "1-1" \h \z \u')
    p._p.append(campo)
    actualizacion = OxmlElement('w:updateFields')
    actualizacion.set(qn('w:val'), 'true')
    doc.settings.element.append(actualizacion)


def introduccion(doc, codigo, perfil):
    titulo = '1. Introducción' if codigo == 'UB' else '1. Introducción y objetivo'
    bloque(doc, titulo, perfil['alcance'], pagina=True)
    if codigo == 'UB':
        bloque(doc, '1.1 Propósito', 'Comprobar las aserciones unitarias y registrar las rutas del código cubiertas en las selecciones medidas.', 2)
        bloque(doc, '1.2 Alcance', perfil['sistema'], 2)
        bloque(doc, '1.3 Fuera del alcance', 'Los recorridos completos con servicios reales y las pruebas de carga se documentan en sus propios informes.', 2)
    else:
        bloque(doc, '1.1 Alcance', perfil['alcance'], 2)
        fuera = {
            'HU': 'La cobertura funcional exhaustiva, las pruebas de carga y los análisis de Terra pertenecen a otras suites del taller.',
            'CN': 'La cobertura del código, las pruebas de carga y los recorridos integrales pertenecen a otros informes del taller.',
        }
        bloque(doc, '1.2 Fuera del alcance', perfil.get('fuera_alcance', fuera.get(codigo)), 2)
        bloque(doc, '1.3 Criterio de aprobación', perfil['criterio'], 2)
    if codigo == 'HU':
        bloque(doc, '1.4 Cómo leer la evidencia', 'La cabecera vincula el ID del caso con EV-nn. El inventario indica la figura y los archivos de respaldo.', 2)
    bloque(doc, '2. Sistema bajo prueba', perfil['sistema'])
    tabla(doc, ['Componente', 'Responsabilidad verificada', 'Tecnología'], [
        ('Interfaz de Statia', 'Acceso, proyectos y presentación de resultados según el alcance.', 'React y TypeScript'),
        ('Backend de Statia', 'Salud, rutas y servicios de lectura o exportación incluidos en la selección.', 'FastAPI'),
        ('Persistencia y sesión', 'Autenticación y listados, o respuestas controladas en las pruebas aisladas.', 'Supabase y dobles'),
    ], [.24, .54, .22])
    bloque(doc, '3. Entorno y herramientas' if codigo == 'UB' else '3. Entorno de pruebas')
    tabla(doc, ['Elemento', 'Configuración utilizada', 'Propósito'], ENTORNOS[codigo], [.22, .38, .40])


def acceso(doc, titulo, casos, detalles):
    bloque(doc, titulo, 'Las cuentas de pruebas se identifican por su rol. Las capturas conservan los datos de acceso enmascarados.', 2)
    filas = sorted({
        (detalles[c['anterior']]['rol'], c['login']) for c in casos if c['login'] != 'No aplica'
    })
    tabla(doc, ['Rol', 'Acceso utilizado'], filas, [.53, .47])


def indice_casos(doc, casos):
    tabla(doc, ['ID', 'Caso', 'Estado', 'Evidencia'], [
        (c['id_informe'], c['titulo'], c['estado'], codigo_evidencia(c)) for c in casos
    ], [.13, .53, .18, .16])


def casos_detallados(doc, titulo, casos, detalles, imagenes, grupos=(), pagina=True):
    bloque(doc, titulo, 'Cada ficha recoge el escenario ejecutado, la salida observada y su evidencia.', pagina=pagina)
    grupos = grupos or [(None, None)]
    numero = 0
    for grupo, (subtitulo, tipo) in enumerate(grupos):
        if subtitulo:
            bloque(doc, subtitulo, nivel=2, pagina=grupo > 0)
        seleccion = [caso for caso in casos if tipo is None or caso['tipo'] == tipo]
        for posicion, caso in enumerate(seleccion):
            numero = ficha(doc, caso, detalles[caso['anterior']], imagenes, numero, posicion > 0)
    return numero


def consolidado(doc, casos, campo):
    encabezado = ['Ámbito', 'Ejecutados', 'PASE', 'OBSERVADO', 'FALLA', 'NO EJECUTADO']
    grupos = dict.fromkeys(c[campo] for c in casos)
    filas = []
    for grupo in grupos:
        pases, observados, fallas, omitidos, total = contar([c for c in casos if c[campo] == grupo])
        filas.append((grupo, total, pases, observados, fallas, omitidos))
    pases, observados, fallas, omitidos, total = contar(casos)
    filas.append(('Total', total, pases, observados, fallas, omitidos))
    tabla(doc, encabezado, filas, [.30, .13, .11, .15, .10, .21], entera=True)
    doc.add_paragraph(total_texto(contar(casos)) + '.')


def conclusion(codigo, casos):
    hallazgos = [c['id_informe'] for c in casos if c['estado'] == 'OBSERVADO']
    if hallazgos and codigo == 'UB':
        return (
            f'La ejecución completa de backend conserva el estado OBSERVADO ({", ".join(hallazgos)}). '
            'Las selecciones unitarias y las mediciones de cobertura se interpretan por separado.'
        )
    return PERFILES[codigo]['cierre']


def observaciones(doc, titulo, casos, detalles):
    bloque(doc, titulo, nivel=2)
    filas = [
        (c['id_informe'], detalles[c['anterior']]['incidencias'], c['estado'])
        for c in casos if c['estado'] == 'OBSERVADO'
    ]
    if filas:
        tabla(doc, ['ID', 'Observación', 'Estado'], filas, [.14, .67, .19])
    else:
        doc.add_paragraph('Las fichas de este informe no registran incidencias. Los rechazos previstos en cada escenario se contabilizan como PASE.')


def traza(doc, casos):
    tabla(doc, ['ID del informe', 'ID en Excel', 'ID de matriz', 'Ficha de ejecución'], [
        (c['id_informe'], c['cp'], c['anterior'], f'{c["ruta"]}/README.md') for c in casos
    ], [.17, .16, .16, .51])


def inventario(doc, casos, detalles, tipos=()):
    ordenados = sorted(casos, key=lambda c: tipos.index(c['tipo'])) if tipos else casos
    figuras = {}
    siguiente = 1
    for caso in ordenados:
        archivos = origenes(caso, detalles[caso['anterior']])
        figuras[caso['id_informe']] = ', '.join(str(n) for n in range(siguiente, siguiente + len(archivos)))
        siguiente += len(archivos)
    tabla(doc, ['ID', 'Figuras', 'Archivos de evidencia', 'Estado'], [
        (codigo_evidencia(c), figuras[c['id_informe']], '\n'.join(c['evidencias']), c['estado'])
        for c in ordenados
    ], [.15, .14, .51, .20])


def reproduccion(doc, codigo):
    for ruta in FUENTES[codigo]:
        doc.add_paragraph(ruta, 'List Bullet')
    doc.add_paragraph(
        'Desde la raíz, consultar los requisitos en pruebas/README.md. Para repetir una ficha, usar '
        'backend/.venv/Scripts/python.exe pruebas/<tipo>/<id>/ejecutar.py y revisar las condiciones '
        'del escenario antes de ejecutarlo. Los resultados de esta entrega proceden de las ejecuciones registradas.'
    )


def cuerpo_humo(doc, casos, detalles, imagenes):
    bloque(doc, '4. Método de prueba', PERFILES['HU']['metodo'])
    acceso(doc, '4.1 Datos de acceso utilizados', casos, detalles)
    casos_detallados(doc, '5. Escenarios ejecutados', casos, detalles, imagenes)
    bloque(doc, '6. Resultado consolidado', pagina=True)
    consolidado(doc, casos, 'area')
    observaciones(doc, '6.1 Observaciones de consistencia', casos, detalles)
    bloque(doc, '7. Conclusiones', conclusion('HU', casos))
    bloque(doc, 'Anexo A. Matriz de trazabilidad', pagina=True)
    traza(doc, casos)
    bloque(doc, 'Anexo B. Inventario de evidencias')
    inventario(doc, casos, detalles)
    bloque(doc, 'Anexo C. Registro de consola del recorrido', pagina=True)
    tabla(doc, ['Caso', 'Registro', 'Resultado consignado'], [
        (c['id_informe'], 'consola.txt', c['real']) for c in casos
    ], [.15, .20, .65])
    bloque(doc, 'Anexo D. Fuentes técnicas revisadas')
    reproduccion(doc, 'HU')
    bloque(doc, 'Anexo E. Hallazgos del recorrido', 'Los escenarios de humo se completaron con estado PASE. La respuesta de acceso sin sesión y el rechazo del origen ajeno eran condiciones esperadas.')


def cuerpo_negra(doc, casos, detalles, imagenes):
    bloque(doc, '4. Casos de uso bajo prueba')
    indice_casos(doc, casos)
    bloque(doc, '5. Método de prueba', PERFILES['CN']['metodo'])
    acceso(doc, '5.1 Datos de acceso utilizados', casos, detalles)
    bloque(doc, '5.2 Verificación complementaria de la API',
           'Las fichas de contexto, carga e ingesta contrastan la salida del contrato y, cuando corresponde, la revisión guardada o la entrada original.', 2)
    casos_detallados(doc, '6. Escenarios ejecutados', casos, detalles, imagenes, pagina=False)
    bloque(doc, '7. Resultado consolidado', pagina=True)
    consolidado(doc, casos, 'area')
    observaciones(doc, '7.1 Observaciones de consistencia', casos, detalles)
    bloque(doc, '8. Conclusiones', conclusion('CN', casos))
    bloque(doc, 'Anexo A. Matriz de trazabilidad', pagina=True)
    bloque(doc, 'A.1 Casos de interfaz y de contrato', nivel=2)
    traza(doc, casos)
    bloque(doc, 'Anexo B. Inventario de evidencias')
    inventario(doc, casos, detalles)
    bloque(doc, 'Anexo C. Verificaciones técnicas complementarias')
    particiones(doc, casos)
    bloque(doc, 'Anexo D. Fuentes técnicas revisadas')
    reproduccion(doc, 'CN')


def cuerpo_unitarias(doc, casos, detalles, imagenes):
    bloque(doc, '4. Estrategia de pruebas unitarias', PERFILES['UB']['metodo'])
    bloque(doc, '4.1 Enfoque de caja blanca', 'Las selecciones instrumentadas registran líneas y ramas por archivo. Las fichas conservan la referencia base cuando se comparó con una selección ampliada.', 2)
    bloque(doc, '4.2 Patrón de ejecución', 'Preparar los datos y dobles, ejecutar la unidad o selección instrumentada y revisar las aserciones y la salida registrada.', 2)
    bloque(doc, '4.3 Dobles y mecanismos de aislamiento', 'jsdom, dobles de transporte y persistencia, TestClient en ASGI y entradas de prueba temporales según la selección.', 2)
    bloque(doc, '5. Inventario de suites')
    unitarias = [c for c in casos if c['tipo'] == 'unitaria']
    grupos = ('Backend', 'Frontend')
    for i, entorno in enumerate(grupos, 1):
        bloque(doc, f'5.{i} {entorno} - pruebas unitarias', nivel=2)
        indice_casos(doc, [c for c in unitarias if entorno.lower() in detalles[c['anterior']]['rol'].lower()
                           or (entorno == 'Backend' and detalles[c['anterior']]['rol'] == 'Sistema / API')])
    bloque(doc, '5.3 Resumen cuantitativo', nivel=2)
    consolidado(doc, casos, 'clase')
    bloque(doc, '6. Cobertura funcional verificada',
           'La cobertura funcional corresponde a las áreas representadas por las fichas. Las cifras de líneas y ramas se indican en las mediciones instrumentadas.')
    for i, area in enumerate(dict.fromkeys(c['area'] for c in casos), 1):
        bloque(doc, f'6.{i} {area}', ', '.join(c['id_informe'] for c in casos if c['area'] == area) + '.', 2)
    bloque(doc, '7. Ejecución y resultados')
    bloque(doc, '7.1 Comandos utilizados',
           'Los registros se obtuvieron con pytest, Vitest y Coverage.py según la ficha. El anexo C reúne las rutas para repetir la ejecución.', 2)
    for i, (titulo, anterior) in enumerate((('backend', '3'), ('frontend', '2')), 2):
        caso = next(c for c in casos if c['anterior'] == anterior)
        bloque(doc, f'7.{i} Resultado del {titulo}', f'{caso["id_informe"]} · {caso["estado"]}. {caso["real"]}', 2)
    bloque(doc, '7.4 Inventario de resultados', nivel=2, pagina=True)
    indice_casos(doc, casos)
    casos_detallados(doc, '8. Casos detallados y evidencia de ejecución', casos, detalles, imagenes, (
        ('8.1 Pruebas unitarias', 'unitaria'), ('8.2 Pruebas de caja blanca', 'caja-blanca'),
    ))
    bloque(doc, '9. Hallazgos y limitaciones', pagina=True)
    observaciones(doc, '9.1 Hallazgos verificables', casos, detalles)
    doc.add_paragraph(
        'La estabilización restauró la configuración de Matplotlib y cerró las figuras al terminar cada caso. '
        'Los procesos secuenciales por módulo y la recolección de ciclos redujeron el RSS acumulado que cuenta '
        'hacia la barrera del ejecutor estadístico. La ficha UB-02 conserva el diagnóstico de la ejecución anterior.'
    )
    bloque(doc, '9.2 Limitaciones documentadas', nivel=2)
    tabla(doc, ['Límite', 'Alcance'], [
        ('Entorno', 'El barrido completo registrado corresponde a Windows.'),
        ('Cobertura', 'Las mediciones corresponden a las selecciones de código y se leen con su denominador.'),
        ('Solapamiento', 'Las unidades seleccionadas pueden ser parte de la suite completa y sus recuentos no se suman.'),
        ('Evidencia privada', 'La omisión declarada en la suite completa se explica en UB-02.'),
    ], [.27, .73])
    bloque(doc, '10. Conclusiones', conclusion('UB', casos))
    bloque(doc, 'Anexo A. Suites de integración separadas', pagina=True)
    doc.add_paragraph('Las fichas de integración se conservan bajo pruebas/integracion/ y se informan en su documento. Su estado no se suma a las unidades ni a la cobertura de caja blanca.')
    bloque(doc, 'Anexo B. Trazabilidad de evidencias')
    bloque(doc, 'B.1 Correspondencia de casos y fichas', nivel=2)
    traza(doc, casos)
    bloque(doc, 'B.2 Inventario de figuras y registros', nivel=2, pagina=True)
    inventario(doc, casos, detalles, ('unitaria', 'caja-blanca'))
    bloque(doc, 'Anexo C. Rutas revisadas', pagina=True)
    reproduccion(doc, 'UB')


def anexos_detallados(doc, codigo, casos, detalles, tipos=()):
    bloque(doc, 'Anexo A. Matriz de trazabilidad', pagina=True)
    traza(doc, casos)
    bloque(doc, 'Anexo B. Inventario de evidencias')
    inventario(doc, casos, detalles, tipos)
    bloque(doc, 'Anexo C. Fuentes técnicas revisadas')
    reproduccion(doc, codigo)


def cuerpo_e2e(doc, casos, detalles, imagenes):
    bloque(doc, '4. Método de prueba', PERFILES['EF']['metodo'])
    acceso(doc, '4.1 Datos de acceso utilizados', casos, detalles)
    bloque(doc, '4.2 Datos utilizados en los escenarios',
           'Los recorridos usan proyectos temporales y archivos de prueba. Las fichas identifican '
           'los turnos, las respuestas interceptadas y los datos de resultados reutilizados.', 2)
    bloque(doc, 'Índice de casos', nivel=2)
    indice_casos(doc, casos)
    casos_detallados(doc, '5. Escenarios ejecutados', casos, detalles, imagenes, (
        ('5.1 Pruebas de extremo a extremo', 'e2e'), ('5.2 Pruebas funcionales', 'funcional'),
    ))
    bloque(doc, '6. Resultado consolidado', pagina=True)
    consolidado(doc, casos, 'clase')
    for anterior, seccion in (('1.4', 'Hallazgo de configuración'), ('4.12', 'Hallazgo del selector')):
        caso = next(c for c in casos if c['anterior'] == anterior)
        bloque(doc, f'{seccion} · {caso["id_informe"]}', caso['notas'][seccion], 2)
    bloque(doc, '7. Conclusiones', conclusion('EF', casos))
    anexos_detallados(doc, 'EF', casos, detalles, ('e2e', 'funcional'))


def cuerpo_integracion(doc, casos, detalles, imagenes):
    bloque(doc, '4. Método de prueba', PERFILES['IT']['metodo'])
    acceso(doc, '4.1 Datos de acceso utilizados', casos, detalles)
    bloque(doc, '4.2 Lectura de las trazas',
           'El registro de turnos cuenta envíos por caso. La consola describe las solicitudes internas '
           'al proveedor. Los manifiestos y listados de la ficha acreditan los resultados guardados. '
           'En las ejecuciones históricas con evidencia parcial se indican los envíos registrados y el alcance de la traza.', 2)
    bloque(doc, 'Índice de casos', nivel=2)
    indice_casos(doc, casos)
    casos_detallados(doc, '5. Escenarios ejecutados', casos, detalles, imagenes, (
        ('5.1 Pruebas de integración', 'integracion'), ('5.2 Pruebas de agentes', 'agentes'),
    ))
    bloque(doc, '6. Resultado consolidado', pagina=True)
    consolidado(doc, casos, 'clase')
    bloque(doc, '7. Conclusiones', conclusion('IT', casos))
    anexos_detallados(doc, 'IT', casos, detalles, ('integracion', 'agentes'))


def cuerpo_carga(doc, casos, detalles, imagenes):
    bloque(doc, '4. Diseño y criterios de aceptación', PERFILES['CA']['metodo'], pagina=True)
    indice_casos(doc, casos)
    bloque(doc, '4.1 Interpretación de las métricas',
           'Las tablas muestran el tiempo de ingesta o la latencia de consulta según el escenario. '
           'RSS indica el pico combinado cuando el registro lo mide, o el RSS muestreado de Uvicorn en CA-02. '
           'El guion indica una métrica sin registro para ese escenario.', 2)
    casos_detallados(doc, '5. Resultados por escenario', casos, detalles, imagenes)
    bloque(doc, '6. Comparación consolidada', pagina=True)
    consolidado(doc, casos, 'clase')
    bloque(doc, '6.1 Tablas anchas',
           'Con 300 y 500 columnas, Datos generó perfil, registros y exploración. Con 1.000 columnas, '
           'Datos mostró el aviso de tabla demasiado ancha y descargó los 10.044.001 bytes originales '
           'sin cambios. El listado vacío y el GET con URL única confirmaron la limpieza posterior en Storage.', 2)
    bloque(doc, '7. Conclusiones', conclusion('CA', casos))
    bloque(doc, '8. Limitaciones', 'Las mediciones corresponden a Windows y FastAPI local. El plan carece de un SLA externo.')
    anexos_detallados(doc, 'CA', casos, detalles)


CUERPOS = {
    'HU': cuerpo_humo, 'UB': cuerpo_unitarias, 'CN': cuerpo_negra,
    'EF': cuerpo_e2e, 'IT': cuerpo_integracion, 'CA': cuerpo_carga,
}


def informe(carpeta, nombre, codigo, casos, meta, detalles, imagenes):
    doc = Document()
    doc.core_properties.author = doc.core_properties.last_modified_by = meta['responsable']
    estilo(doc, nombre, codigo)
    perfil = PERFILES[codigo]
    portada(doc, nombre, codigo, meta, casos, detalles)
    preliminares(doc, nombre, codigo, casos, perfil, meta)
    introduccion(doc, codigo, perfil)
    if codigo == 'HU':
        bloque(doc, 'Índice de casos', nivel=2)
        indice_casos(doc, casos)
    CUERPOS[codigo](doc, casos, detalles, imagenes)
    doc.save(carpeta / f'Pruebas de {nombre} Statia.docx')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('salida', type=Path)
    cli.add_argument('--imagenes', type=Path, required=True)
    cli.add_argument('--informes', nargs='+', choices=CUERPOS, default=list(CUERPOS))
    cli.add_argument('--preparar-imagenes', action='store_true')
    args = cli.parse_args()
    for destino in (args.salida, args.imagenes):
        if destino.resolve().is_relative_to(PRUEBAS.parent):
            cli.error('Los documentos y las imágenes deben guardarse fuera del repositorio.')
    informes = [(nombre, codigo) for nombre, codigo, _ in INFORMES if codigo in args.informes]
    casos = cargar_casos()
    seleccion = [c for nombre, _ in informes for c in seleccionar(casos, nombre)]
    detalles = cargar_detalles(seleccion)
    if args.preparar_imagenes:
        preparar_imagenes(args.imagenes, seleccion, detalles)
        return
    args.salida.mkdir(parents=True, exist_ok=True)
    meta = metadatos()
    for nombre, codigo in informes:
        informe(args.salida, nombre, codigo, seleccionar(casos, nombre), meta, detalles, args.imagenes)
    resumen(args.salida, casos, meta)


if __name__ == '__main__':
    main()
