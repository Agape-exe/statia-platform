
"""Prepara copias de evidencia para revisar antes de incorporarlas al informe."""

import os
import re
from pathlib import Path
from textwrap import wrap

from fuentes import ASEGURAR_PRIVACIDAD, PRUEBAS, leer
from PIL import Image, ImageChops, ImageDraw, ImageFont

EXTENSIONES = {'.png', '.jpg', '.jpeg'}
SECRETOS = re.compile(
    r'\bBearer\s+[\w./+=-]{16,}'
    r'|(?i:(?:access_token|refresh_token|token|apikey|api_key|password|contraseña|secret|signature)'
    r'\s*[=:]\s*["\x27]?)[\w./%+=-]{8,}'
    r'|https?://[^\s"<>]+[?#][^\s"<>]+'
    r'|\b(?:gh[pousr]_|github_pat_|sb_secret_)[A-Za-z0-9_-]{12,}'
)
DIRECTORIO_PERSONAL = re.compile(r'(?i)\b[A-Z]:[/\\]Users[/\\][^/\\\s]+')
RESULTADO = re.compile(
    r'\b\d+ (?:passed|failed|errors?|skipped)\b|(?:Test Files|^\s*Tests\s+)\s*'
    r'|\b(?:TOTAL|HTTP|PASSED|SKIPPED)\b|Salida \d|[Rr]echaz|[Aa]probadas|líneas \d|→|422:'
    r'|original intacto|AttributeError.*PathPatch|RSS|latencias|\bfilas\b|\bpolítica\b|^ℹ (?:tests|pass|fail)'
)
RESULTADO_PRINCIPAL = re.compile(r'\b\d+ (?:passed|failed|errors?|skipped)\b|^\s*TOTAL\b|líneas \d|HTTP 413')


def privado(texto, campo):
    if ASEGURAR_PRIVACIDAD.search(texto) or SECRETOS.search(texto) or DIRECTORIO_PERSONAL.search(texto):
        raise ValueError(f'{campo} contiene texto que requiere enmascaramiento.')


def origenes(caso, detalle):
    carpeta = PRUEBAS.parent / caso['ruta']
    if 'figuras' in detalle:
        archivos = detalle['figuras']
        if not archivos or any(nombre not in caso['evidencias'] for nombre in archivos):
            raise ValueError(f'{caso["id_informe"]} tiene una figura sin evidencia registrada.')
        return [carpeta / nombre for nombre in archivos]
    capturas = [
        carpeta / nombre for nombre in caso['evidencias']
        if Path(nombre).suffix.lower() in EXTENSIONES
    ]
    capturas += sorted(
        archivo for archivo in carpeta.iterdir()
        if archivo.suffix.lower() in EXTENSIONES and archivo.is_file() and archivo not in capturas
    )
    if capturas:
        return capturas
    consolas = detalle.get('consolas', ['consola.txt'])
    if not consolas or any(nombre not in caso['evidencias'] for nombre in consolas):
        raise ValueError(f'{caso["id_informe"]} no tiene una consola registrada para reproducir.')
    return [carpeta / nombre for nombre in consolas]


def imagen_local(carpeta, caso, indice):
    return carpeta / caso['id_informe'] / f'{indice:02}.png'


def copiar_captura(origen, destino, recorte):
    with Image.open(origen) as captura:
        imagen = captura.convert('RGB')
    # Las fichas del taller aplicaron esta máscara opaca al registrar los PNG.
    magenta = Image.new('RGB', imagen.size, '#ff00ff')
    canales = ImageChops.difference(imagen, magenta).split()
    mascara = ImageChops.lighter(ImageChops.lighter(canales[0], canales[1]), canales[2])
    imagen.paste('#151515', mask=mascara.point(lambda valor: 255 if valor == 0 else 0))
    if recorte:
        x1, y1, x2, y2 = recorte
        imagen = imagen.crop((
            round(x1 * imagen.width), round(y1 * imagen.height),
            round(x2 * imagen.width), round(y2 * imagen.height),
        ))
    imagen.save(destino)


def extracto(origen):
    lineas = [linea.rstrip() for linea in leer(origen).expandtabs(4).splitlines() if linea.strip()]
    if origen.name == 'suite-estabilizada.txt':
        lineas = lineas[-2:]
    elif len(lineas) > 10 or any(len(linea) > 240 for linea in lineas):
        comandos = [i for i, linea in enumerate(lineas) if re.match(r'^(?:\$ |> (?:npm|vitest)\b)', linea)][:2]
        registros = [i for i, linea in enumerate(lineas) if RESULTADO.search(linea) and len(linea) <= 240]
        principales = [i for i in registros if RESULTADO_PRINCIPAL.search(lineas[i])][-5:]
        if not registros and not comandos:
            registros = [i for i, linea in enumerate(lineas) if len(linea) <= 240]
        indices = set(comandos + registros[:4] + principales + registros[-3:])
        if origen.name == 'diagnostico-repeticion.txt':
            for i in principales:
                if lineas[i].startswith('La segunda prueba'):
                    indices.update(range(i + 1, min(i + 3, len(lineas))))
        if not indices:
            raise ValueError(f'{origen.name} requiere seleccionar líneas de evidencia.')
        lineas = [lineas[i] for i in sorted(indices)]
    limpias = []
    for linea in lineas:
        linea = linea.replace('ℹ ', 'INFO ').replace('✔ ', 'OK ')
        linea = DIRECTORIO_PERSONAL.sub('[usuario local]', linea)
        linea = ASEGURAR_PRIVACIDAD.sub('[dato enmascarado]', linea)
        linea = SECRETOS.sub('[dato enmascarado]', linea)
        privado(linea, origen.name)
        limpias.append(linea)
    return limpias


def panel_consola(origen, destino, caso):
    fuente = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    mono = ImageFont.truetype(str(fuente / 'consola.ttf'), 25)
    negrita = ImageFont.truetype(str(fuente / 'consolab.ttf'), 26)
    titulo = f'{caso["titulo"]} · {caso["estado"]}'
    privado(titulo, caso['id_informe'])
    ancho = 1320
    columnas = 88
    titulos = wrap(titulo, columnas)
    lineas = [
        segmento
        for linea in extracto(origen)
        for segmento in wrap(linea, columnas, subsequent_indent='  ', drop_whitespace=False)
    ]
    if not lineas:
        raise ValueError(f'Consola vacía en {caso["id_informe"]}.')
    cabecera = 30 + 32 * len(titulos)
    imagen = Image.new('RGB', (ancho, cabecera + 34 * len(lineas) + 43), '#101825')
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rectangle((0, 0, ancho, cabecera), fill='#22324a')
    for i, renglon in enumerate(titulos):
        dibujo.text((26, 13 + 32 * i), renglon, font=negrita, fill='#f8fafc')
    for i, renglon in enumerate(lineas):
        dibujo.text((26, cabecera + 21 + 34 * i), renglon, font=mono, fill='#e2e8f0')
    imagen.save(destino)


def preparar_imagenes(carpeta, casos, detalles):
    for caso in casos:
        detalle = detalles[caso['anterior']]
        for i, origen in enumerate(origenes(caso, detalle), 1):
            destino = imagen_local(carpeta, caso, i)
            destino.parent.mkdir(parents=True, exist_ok=True)
            if origen.suffix.lower() in EXTENSIONES:
                recorte = detalle.get('recortes', {}).get(origen.name, detalle.get('recorte'))
                copiar_captura(origen, destino, recorte)
            else:
                panel_consola(origen, destino, caso)
