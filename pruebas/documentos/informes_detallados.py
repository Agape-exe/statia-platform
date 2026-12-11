
"""Genera Word con las fichas de ensayo y las imágenes revisadas."""

import argparse
import json
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from evidencias_informes import imagen_local, origenes, preparar_imagenes, privado
from fuentes import (
    INFORMES,
    PRUEBAS,
    cargar_casos,
    contar,
    leer,
    metadatos,
    titulo_informe,
)
from informes import (
    AZUL,
    GRIS,
    OSCURO,
    color,
    configurar,
    particiones,
    resumen,
    sombrear,
    tabla,
    total_texto,
)
from informes import (
    PERFILES as PERFILES_COMUNES,
)
from mediciones_informes import CABECERA_CARGA, CABECERA_TERRA, carga, traza_terra
from PIL import Image

DETALLES = Path(__file__).with_name('casos_informes.json')
CABECERA = ('Rol', 'Estado', 'Evidencia')
FILAS = (
    'Caso de uso asociado', 'Objetivo', 'Tipo de prueba', 'Entorno', 'Precondiciones',
    'Datos de entrada', 'Pasos', 'Resultado esperado', 'Resultado real', 'Incidencias',
)
PERFILES = {
    **PERFILES_COMUNES,
    'UN': {
        'alcance': 'Verificar unidades de frontend y backend, desde componentes y servicios hasta contratos de FastAPI.',
        'sistema': 'Componentes, páginas y servicios de React y TypeScript, contratos ASGI y servicios Python de perfilado, instrumentos y exportación.',
        'metodo': 'Vitest y pytest ejecutan selecciones aisladas con jsdom y dobles. En Windows, la suite completa del backend corrió en procesos secuenciales por módulo.',
        'criterio': 'Cada selección cumple sus aserciones. La suite completa contabiliza las 1.048 pruebas de referencia, con la omisión declarada por falta de STATIA_WELCH_CSV.',
        'cierre': 'La suite de backend completó 49 módulos en procesos aislados. Pasaron 1.047 pruebas, con cero fallos, cero errores y una omisión declarada. Vitest aprobó las 131 pruebas de la suite del frontend.',
        'hallazgos': (
            ('3', 'Estabilización de la suite', 'La estabilización restauró la configuración de Matplotlib y cerró las figuras al terminar cada caso. Los procesos secuenciales por módulo y la recolección de ciclos redujeron el RSS acumulado que cuenta hacia la barrera del ejecutor estadístico. La ficha conserva el diagnóstico de la ejecución anterior. Las selecciones unitarias pueden formar parte de las suites completas, por lo que sus recuentos no se suman.'),
        ),
    },
    'CB': {
        'alcance': 'Registrar la cobertura instrumentada de líneas y ramas en autenticación, configuración, contexto, lectura, ingesta, perfilado, instrumentos y servicios del backend.',
        'sistema': 'Módulos Python de FastAPI, servicios de Statia y proceso lector de ingesta.',
        'metodo': 'Coverage.py mide las selecciones registradas. Las fichas conservan la base de comparación donde está disponible y distinguen la medición directa del proceso lector.',
        'criterio': 'Cada ficha registra los valores observados con el denominador de la selección correspondiente.',
        'cierre': 'Las diez fichas registran la cobertura de sus selecciones. La medición del lector de ingesta usa su propio conjunto de módulos.',
        'hallazgos': (
            ('3.1', 'Mediciones de cobertura', 'La selección de pytest registró 39% de líneas y ramas. La medición directa del proceso lector registró 64% entre perfilado y lectura, con un denominador limitado a esos dos módulos.'),
        ),
    },
    'E2E': {
        'alcance': 'Documentar recorridos completos de alta, reingreso, trabajo con archivos, chat y recuperación de resultados.',
        'sistema': 'La interfaz web enlaza los recorridos con Supabase Auth, FastAPI, Storage y los resultados de Terra según el escenario.',
        'metodo': 'Los recorridos automatizados comprueban pantallas, respuestas y recuperación de datos. En el alta manual se abrió el enlace de confirmación recibido en el buzón.',
        'criterio': 'El recorrido alcanza la salida registrada y confirma la persistencia, descarga o integridad del original donde lo exige la ficha.',
        'cierre': 'El alta llegó al panel tras incorporar el destino local a Redirect URLs. La conversión generó una copia XLSX y conservó el SAV original.',
        'hallazgos': (('1.4', 'Hallazgo de configuración', None),),
    },
    'FU': {
        'alcance': 'Verificar acceso, proyectos y contexto, asociación de archivos, consulta y corrección de Datos, y comportamiento de Resultados.',
        'sistema': 'Formularios, vistas y acciones del frontend de Statia y sus respuestas observables.',
        'metodo': 'Se comprueban controles, validaciones y persistencia en la interfaz. La ficha del reintento identifica la respuesta 503 inyectada y el GET real posterior.',
        'criterio': 'Cada función cumple el comportamiento esperado de su ficha. La corrección explícita genera una copia y conserva íntegro el original.',
        'cierre': 'Se verificaron las acciones y los estados esperados de los 16 escenarios. El filtro por identificador recuperó el análisis y abrió la conversación de origen.',
        'hallazgos': (
            ('4.12', 'Hallazgo del selector', None),
            ('4.1', 'Texto de la lista de cambios', 'La copia se descargó y el original quedó intacto. La lista de cambios mostró «1 celdas» para una sola celda.'),
        ),
    },
    'IN': {
        'alcance': 'Comprobar los contratos entre FastAPI, Supabase Auth, REST, Storage, PostgreSQL y Code Interpreter en los casos de integración.',
        'sistema': 'FastAPI valida la sesión y coordina el acceso a datos, archivos y resultados. PostgreSQL aplica las migraciones y las políticas de aislamiento.',
        'metodo': 'Comparar acceso propio, ajeno y anónimo, cotejar migraciones y políticas locales y recuperar los objetos y manifiestos registrados.',
        'criterio': 'Cada servicio responde según su contrato, se mantiene el aislamiento y el manifiesto verificado se puede recuperar en los escenarios correspondientes.',
        'cierre': 'El aislamiento se verificó en ambos sentidos. La credencial inválida recibió HTTP 401 y FastAPI recuperó los manifiestos verificados.',
        'hallazgos': (('1.20', 'Validación de la sesión', 'La repetición corrigió el HTTP 403 inicial. La credencial inválida recibió HTTP 401 y la sesión válida recibió HTTP 200.'),),
    },
    'AG': {
        'alcance': 'Verificar el comportamiento de Terra ante adjuntos, instrumentos, pedidos de análisis, ambigüedad y gráficos.',
        'sistema': 'Terra usa Code Interpreter. Statia muestra las respuestas y los resultados verificados que FastAPI recupera para la conversación.',
        'metodo': 'Cotejar la respuesta visible, el registro de turnos, las solicitudes al proveedor y los manifiestos o listados de cada conversación.',
        'criterio': 'La respuesta cumple las condiciones de aclaración, descripción, instrumento, lectura o gráfico establecidas en cada ficha.',
        'cierre': 'Terra pidió aclarar la comparación ambigua y quedaron cero análisis guardados. Los casos con resultados verificaron las salidas persistidas según sus fichas.',
        'hallazgos': (
            ('5.1', 'Observación operativa', None),
            ('5.7', 'Aclaración de una petición ambigua', 'En la repetición, Terra pidió aclarar qué comparar. La traza registró una solicitud de decisión y FastAPI devolvió cero análisis guardados.'),
        ),
    },
}
PREFIJOS_COMPARTIDOS = {'UN': 'UB', 'CB': 'UB', 'E2E': 'EF', 'FU': 'EF', 'IN': 'IT', 'AG': 'IT'}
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
    'UN': (
        ('Sistema operativo', 'Windows', 'Ejecución de las suites registradas'),
        ('Python', 'pytest y TestClient', 'Unidades y contratos'),
        ('Node.js / npm', 'Vitest y jsdom', 'Pruebas de componentes y servicios de frontend'),
        ('Aislamiento', 'Dobles de servicios y entradas de prueba', 'Comprobaciones por selección'),
    ),
    'CB': (
        ('Sistema operativo', 'Windows', 'Ejecución de las selecciones registradas'),
        ('Instrumentación', 'pytest y Coverage.py', 'Cobertura de líneas y ramas'),
        ('Proceso hijo', 'Lector de ingesta', 'Medición directa del lector'),
    ),
    'E2E': (
        ('Navegador', 'Edge, Playwright y alta manual', 'Acceso, recorridos y persistencia'),
        ('Aplicación local', 'Vite y FastAPI', 'Proyectos, Datos, chat, corrección y resultados'),
        ('Servicios', 'Supabase y Terra según la ficha', 'Sesión, Storage y resultados verificados'),
    ),
    'FU': (
        ('Navegador', 'Edge y Playwright', 'Controles y estados de la interfaz'),
        ('Aplicación local', 'Vite y FastAPI', 'Proyectos, Datos y Resultados'),
        ('Servicios', 'Supabase y Terra según la ficha', 'Sesión y persistencia'),
    ),
    'IN': (
        ('Servicios locales', 'FastAPI y PGlite', 'Validación de sesión, migraciones y políticas'),
        ('Servicios conectados', 'Supabase Auth, REST, Storage y Terra', 'Aislamiento y manifiestos de Code Interpreter'),
        ('Registro', 'Fichas y consolas', 'Conciliación de servicios y resultados persistidos'),
    ),
    'AG': (
        ('Aplicación local', 'Vite y FastAPI', 'Interfaz de chat y resultados de la conversación'),
        ('Agente', 'Terra y Code Interpreter', 'Respuestas y manifiestos registrados'),
        ('Registro', 'Fichas, consolas y turnos.jsonl', 'Trazas por conversación'),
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
    'UN': ('backend/tests/', 'frontend/src/test/', 'pruebas/unitaria/3/suite-estabilizada.txt'),
    'CB': ('pruebas/taller_caja_blanca.py', 'pruebas/caja-blanca/3.1/lectores.py'),
    'E2E': ('pruebas/e2e/', 'pruebas/vivo.py', 'pruebas/taller_chat2.py'),
    'FU': ('pruebas/funcional/', 'pruebas/vivo.py', 'pruebas/taller_chat2.py'),
    'IN': ('pruebas/integracion/', 'pruebas/taller_chat2.py'),
    'AG': ('pruebas/agentes/', 'pruebas/taller_chat2.py', 'pruebas/taller_chat3.py', 'pruebas/turnos.jsonl'),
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
    return f'EV-{caso["numero_evidencia"]:02}'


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


def insertar_figura(doc, ruta, altura, numero, leyenda, id_caso, archivos):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    with Image.open(ruta) as imagen:
        razon = imagen.width / imagen.height
    seccion = doc.sections[0]
    maximo = (seccion.page_width - seccion.left_margin - seccion.right_margin) / Inches(1)
    ancho = min(maximo, 6.48, altura * razon)
    figura = p.add_run().add_picture(str(ruta) if isinstance(ruta, Path) else ruta, width=Inches(ancho))
    figura._inline.docPr.set('descr', f'{id_caso}. {leyenda}')
    caption = doc.add_paragraph(f'Evidencia {numero}. {leyenda}', 'Caption')
    caption.paragraph_format.keep_with_next = True
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fuente = doc.add_paragraph(
        f'Fuente: elaboración propia a partir de la ejecución verificada de Statia '
        f'({id_caso}, {", ".join(archivos)}).', 'Fuente de evidencia'
    )
    fuente.alignment = WD_ALIGN_PARAGRAPH.CENTER


def figura_compuesta(rutas):
    paneles = []
    for ruta in rutas:
        with Image.open(ruta) as imagen:
            paneles.append(imagen.convert('RGB'))
    ancho = max(panel.width for panel in paneles)
    separacion = 14
    altura = sum(panel.height for panel in paneles) + separacion * (len(paneles) - 1)
    conjunto = Image.new('RGB', (ancho, altura), 'white')
    y = 0
    for panel in paneles:
        conjunto.paste(panel, ((ancho - panel.width) // 2, y))
        y += panel.height + separacion
    datos = BytesIO()
    conjunto.save(datos, format='PNG')
    datos.seek(0)
    return datos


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
    if caso['tipo'] == 'agentes':
        bloque(doc, 'Traza de la conversación', nivel=4)
        tabla(doc, CABECERA_TERRA, traza_terra(caso['anterior']), [.20, .47, .33], entera=True)
    origen = origenes(caso, detalle)
    rutas = [imagen_local(imagenes, caso, indice) for indice in range(1, len(origen) + 1)]
    for ruta in rutas:
        if not ruta.is_file():
            raise ValueError(f'Falta la imagen revisada de {caso["id_informe"]}: {ruta.name}')
    numero += 1
    if len(rutas) == 1:
        ruta = rutas[0]
        altura = detalle.get('altura_imagen', 3.35)
        if caso['tipo'] == 'agentes':
            altura = min(altura, 2.65)
    else:
        ruta = figura_compuesta(rutas)
        altura = 7.5
    leyenda = ' / '.join(leyenda_evidencia(archivo) for archivo in origen)
    insertar_figura(doc, ruta, altura, numero, leyenda, caso['id_informe'], [a.name for a in origen])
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


def portada(doc, nombre, codigo, meta, casos):
    pases, observados, _, _, total = contar(casos)
    subtitulos = {
        'HU': 'Arranque y disponibilidad de servicios',
        'UN': 'Unidades de frontend y backend',
        'CN': 'Clases de equivalencia y valores límite',
    }
    titulos = {'HU': 'PRUEBAS DE\nHUMO', 'CN': 'PRUEBAS DE\nCAJA NEGRA'}
    encabezados = (
        ('INFORME TÉCNICO DE CALIDAD', 10, AZUL, True, 102, 12),
        (titulos.get(codigo, titulo_informe(nombre).removesuffix(' Statia').upper()), 28, OSCURO, True, 0, 8),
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
        cifras = [(total, 'casos del plan trazados'), (pases, 'escenarios aprobados'), (total, 'figuras incorporadas')]
    franja(doc, cifras, ('E8EEF5', 'E2F0D9', 'FFF2CC' if observados else 'E8EEF5'))
    p = doc.add_paragraph(
        f'Responsable: {meta["responsable"]}\nVersión: {"2.1" if codigo == "UN" else "2.0"}\n'
        f'Fecha del plan: {meta["fecha"]}'
    )
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(32)


def preliminares(doc, nombre, codigo, casos, perfil, meta):
    bloque(doc, 'Control del documento', pagina=True)
    campos = [
        ('Documento', titulo_informe(nombre)), ('Proyecto', 'Statia Platform'),
        ('Código documental', f'ST-{codigo}'), ('Versión', '2.1' if codigo == 'UN' else '2.0'), ('Estado', 'Final'),
        ('Responsable', meta['responsable']), ('Fecha', meta['fecha']),
    ]
    if codigo != 'CN':
        campos.append(('Repositorio evaluado', f'Agape-exe/statia-platform · {meta["rama"]}'))
    campos.append(('Alcance', perfil['alcance']))
    tabla(doc, ['Campo', 'Detalle'], campos, [.28, .72])
    bloque(doc, 'Historial de revisiones', nivel=2)
    revisiones = [
        ('1.0', meta['fecha'], meta['responsable'], 'Emisión del informe del taller.'),
        ('2.0', meta['fecha_repeticion'], meta['responsable'],
         'Formato de fichas con evidencias integradas. Resultados actualizados según la matriz del taller.'),
    ]
    if codigo == 'UN':
        revisiones.append(('2.1', meta['fecha_estabilizacion'], meta['responsable'],
                           'Pase de la suite completa en procesos aislados por módulo.'))
    tabla(doc, ['Versión', 'Fecha', 'Responsable', 'Descripción'], revisiones, [.12, .23, .22, .43])
    bloque(doc, 'Resumen ejecutivo', pagina=codigo == 'HU')
    doc.add_paragraph(total_texto(contar(casos)) + '.')
    doc.add_paragraph(perfil['alcance'])
    doc.add_paragraph(perfil['cierre'])
    doc.add_paragraph('Tabla de contenidos', 'Título del índice')
    p = doc.add_paragraph()
    campo = OxmlElement('w:fldSimple')
    campo.set(qn('w:instr'), r'TOC \o "1-1" \h \z \u')
    p._p.append(campo)
    actualizacion = OxmlElement('w:updateFields')
    actualizacion.set(qn('w:val'), 'true')
    doc.settings.element.append(actualizacion)


def introduccion(doc, codigo, perfil):
    bloque(doc, '1. Introducción y objetivo', perfil['alcance'], pagina=True)
    bloque(doc, '1.1 Alcance', perfil['alcance'], 2)
    fuera = {
        'HU': 'La cobertura funcional exhaustiva, las pruebas de carga y los análisis de Terra pertenecen a otras suites del taller.',
        'CN': 'La cobertura del código, las pruebas de carga y los recorridos integrales pertenecen a otros informes del taller.',
    }
    if codigo not in PREFIJOS_COMPARTIDOS:
        bloque(doc, '1.2 Fuera del alcance', fuera.get(codigo), 2)
    bloque(doc, '1.3 Criterio de aprobación' if codigo not in PREFIJOS_COMPARTIDOS
           else '1.2 Criterio de aprobación', perfil['criterio'], 2)
    if codigo == 'HU':
        bloque(doc, '1.4 Cómo leer la evidencia', 'La cabecera vincula el ID del caso con EV-nn. El inventario indica la figura y los archivos de respaldo.', 2)
    bloque(doc, '2. Sistema bajo prueba', perfil['sistema'])
    if codigo not in PREFIJOS_COMPARTIDOS:
        componentes(doc)
    bloque(doc, '3. Entorno de pruebas')
    tabla(doc, ['Elemento', 'Configuración utilizada', 'Propósito'], ENTORNOS[codigo], [.22, .38, .40])


def componentes(doc):
    tabla(doc, ['Componente', 'Responsabilidad verificada', 'Tecnología'], [
        ('Interfaz de Statia', 'Acceso, proyectos y presentación de resultados según el alcance.', 'React y TypeScript'),
        ('Backend de Statia', 'Salud, rutas y servicios de lectura o exportación incluidos en la selección.', 'FastAPI'),
        ('Persistencia y sesión', 'Autenticación y listados, o respuestas controladas en las pruebas aisladas.', 'Supabase y dobles'),
    ], [.24, .54, .22])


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


def casos_detallados(doc, titulo, casos, detalles, imagenes, pagina=True):
    bloque(doc, titulo, 'Cada ficha recoge el escenario ejecutado, la salida observada y su evidencia.', pagina=pagina)
    numero = 0
    for posicion, caso in enumerate(casos):
        numero = ficha(doc, caso, detalles[caso['anterior']], imagenes, numero, posicion > 0)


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


def inventario(doc, casos):
    tabla(doc, ['ID', 'Figuras', 'Archivos de evidencia', 'Estado'], [
        (codigo_evidencia(c), str(c['numero_evidencia']), '\n'.join(c['evidencias']), c['estado'])
        for c in casos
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
    bloque(doc, '7. Conclusiones', PERFILES['HU']['cierre'])
    bloque(doc, 'Anexo A. Matriz de trazabilidad', pagina=True)
    traza(doc, casos)
    bloque(doc, 'Anexo B. Inventario de evidencias')
    inventario(doc, casos)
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
    bloque(doc, '8. Conclusiones', PERFILES['CN']['cierre'])
    bloque(doc, 'Anexo A. Matriz de trazabilidad', pagina=True)
    bloque(doc, 'A.1 Casos de interfaz y de contrato', nivel=2)
    traza(doc, casos)
    bloque(doc, 'Anexo B. Inventario de evidencias')
    inventario(doc, casos)
    bloque(doc, 'Anexo C. Verificaciones técnicas complementarias')
    particiones(doc, casos)
    bloque(doc, 'Anexo D. Fuentes técnicas revisadas')
    reproduccion(doc, 'CN')


def anexos_detallados(doc, codigo, casos):
    bloque(doc, 'Anexo A. Matriz de trazabilidad', pagina=True)
    traza(doc, casos)
    bloque(doc, 'Anexo B. Inventario de evidencias', pagina=codigo in PREFIJOS_COMPARTIDOS)
    inventario(doc, casos)
    bloque(doc, 'Anexo C. Fuentes técnicas revisadas')
    reproduccion(doc, codigo)


def cuerpo_individual(doc, codigo, casos, detalles, imagenes):
    perfil = PERFILES[codigo]
    bloque(doc, '4. Método de prueba', perfil['metodo'])
    doc.add_paragraph(
        f'El prefijo {PREFIJOS_COMPARTIDOS[codigo]} se comparte entre dos tipos de prueba por '
        'trazabilidad histórica. Este informe conserva los IDs del plan y numera sus evidencias desde 1.'
    )
    if codigo in ('E2E', 'FU', 'IN', 'AG'):
        acceso(doc, '4.1 Datos de acceso utilizados', casos, detalles)
    if codigo == 'AG':
        bloque(doc, '4.2 Lectura de las trazas',
               'El registro de turnos cuenta envíos por caso. La consola describe las solicitudes internas '
               'al proveedor. Los manifiestos y listados acreditan los resultados guardados. En las '
               'ejecuciones históricas se indica el alcance de la traza disponible.', 2)
    bloque(doc, 'Índice de casos', nivel=2)
    indice_casos(doc, casos)
    casos_detallados(doc, '5. Escenarios ejecutados', casos, detalles, imagenes)
    bloque(doc, '6. Resultado consolidado', pagina=True)
    consolidado(doc, casos, 'area')
    bloque(doc, '7. Hallazgos')
    por_id = {c['anterior']: c for c in casos}
    for anterior, seccion, texto in perfil['hallazgos']:
        caso = por_id[anterior]
        bloque(doc, f'{seccion} · {caso["id_informe"]}', texto or caso['notas'][seccion], 2)
    bloque(doc, '8. Conclusiones', perfil['cierre'])
    anexos_detallados(doc, codigo, casos)


def numerar_tablas(doc):
    for numero, estructura in enumerate(doc.tables, 1):
        parrafo = doc.add_paragraph(f'Tabla {numero}.', 'Caption')
        parrafo.paragraph_format.keep_with_next = True
        estructura._tbl.addprevious(parrafo._p)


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
    bloque(doc, '7. Conclusiones', PERFILES['CA']['cierre'])
    bloque(doc, '8. Limitaciones', 'Las mediciones corresponden a Windows y FastAPI local. El plan carece de un SLA externo.')
    anexos_detallados(doc, 'CA', casos)


CUERPOS = {'HU': cuerpo_humo, 'CN': cuerpo_negra, 'CA': cuerpo_carga}
CODIGOS = [codigo for _, codigo, _ in INFORMES]


def informe(carpeta, nombre, codigo, casos, meta, detalles, imagenes):
    doc = Document()
    doc.core_properties.author = doc.core_properties.last_modified_by = meta['responsable']
    estilo(doc, nombre, codigo)
    perfil = PERFILES[codigo]
    portada(doc, nombre, codigo, meta, casos)
    preliminares(doc, nombre, codigo, casos, perfil, meta)
    introduccion(doc, codigo, perfil)
    if codigo == 'HU':
        bloque(doc, 'Índice de casos', nivel=2)
        indice_casos(doc, casos)
    if codigo in CUERPOS:
        CUERPOS[codigo](doc, casos, detalles, imagenes)
    else:
        cuerpo_individual(doc, codigo, casos, detalles, imagenes)
        numerar_tablas(doc)
    doc.save(carpeta / f'{titulo_informe(nombre)}.docx')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('salida', type=Path)
    cli.add_argument('--imagenes', type=Path, required=True)
    cli.add_argument('--informes', nargs='+', choices=CODIGOS, default=CODIGOS)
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
