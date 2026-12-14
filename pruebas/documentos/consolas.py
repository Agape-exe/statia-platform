"""Dibuja consola.txt como imagen, con su texto tal cual.

Solo se parten las líneas que no caben. Si la consola es más larga que una página, se omiten líneas y se dice cuántas,
en otro color para distinguir el aviso del texto original.
"""

import os
import re
from io import BytesIO
from pathlib import Path
from textwrap import wrap

from fuentes import REPO, leer, privado
from PIL import Image, ImageDraw, ImageFont

ANCHO, COLUMNAS, MAXIMO, LARGA = 1320, 88, 38, 440
FONDO, CABECERA, TEXTO, AVISO = "#101825", "#22324a", "#e2e8f0", "#f5c26b"
FUENTES = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
SIMBOLOS = "✔✘ℹ"  # Consolas no los tiene
RESULTADO = re.compile(
    r"CUMPLE|Oráculo|\b\d+ (?:passed|failed)|líneas \d|Test Files|^\s*Tests\s|resúmenes|aprobadas|^\d+ usuarios"
    r"|^ℹ (?:pass|fail)|RSS|Observación en el navegador"
)


def _partes(linea):
    """Renglones de una línea de la consola, con la marca de aviso."""
    partes = [(linea[:LARGA], False)]
    if len(linea) > LARGA:
        partes.append((f"[… {len(linea) - LARGA} caracteres omitidos de esta línea]", True))
    return [(renglon, aviso) for texto, aviso in partes
            for renglon in (wrap(texto, COLUMNAS, subsequent_indent="  ", drop_whitespace=False) or [""])]


def renglones(texto):
    lineas = [_partes(linea) for linea in texto.expandtabs(4).strip().splitlines()]
    if sum(map(len, lineas)) <= MAXIMO:
        return [renglon for linea in lineas for renglon in linea]
    elegidas, usadas = set(), 0
    indices = [i for i, linea in enumerate(lineas) if linea[0][0].strip()]
    resultados = [i for i in indices if RESULTADO.search(lineas[i][0][0])]
    for i in [*indices[:5], *indices[-2:], *resultados, *indices]:
        if i not in elegidas and usadas + len(lineas[i]) <= MAXIMO - 6:
            elegidas.add(i)
            usadas += len(lineas[i])
    salida, omitidas = [], 0
    for i in [*indices, None]:
        if i is not None and i not in elegidas:
            omitidas += 1
            continue
        if omitidas:
            plural = "línea omitida" if omitidas == 1 else "líneas omitidas"
            salida.append((f"[… {omitidas} {plural}; ver consola.txt]", True))
            omitidas = 0
        salida += lineas[i] if i is not None else []
    return salida


def panel(caso):
    """PNG de la consola del caso."""
    texto = privado(leer(REPO / caso["ruta"] / "consola.txt"), caso["id"])
    lineas = renglones(texto)
    mono = ImageFont.truetype(str(FUENTES / "consola.ttf"), 25)
    negrita = ImageFont.truetype(str(FUENTES / "consolab.ttf"), 26)
    simbolo = ImageFont.truetype(str(FUENTES / "seguisym.ttf"), 22)
    paso = mono.getlength("0")
    titulos = wrap(f"{caso['titulo']} · {caso['estado']}", COLUMNAS)
    cabecera = 30 + 32 * len(titulos)
    imagen = Image.new("RGB", (ANCHO, cabecera + 34 * len(lineas) + 43), FONDO)
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rectangle((0, 0, ANCHO, cabecera), fill=CABECERA)
    for i, titulo in enumerate(titulos):
        dibujo.text((26, 13 + 32 * i), titulo, font=negrita, fill="#f8fafc")
    for i, (renglon, aviso) in enumerate(lineas):
        y = cabecera + 21 + 34 * i
        visible = "".join(" " if letra in SIMBOLOS else letra for letra in renglon)
        dibujo.text((26, y), visible, font=mono, fill=AVISO if aviso else TEXTO)
        for j, letra in enumerate(renglon):
            if letra in SIMBOLOS:
                dibujo.text((26 + paso * j - 2, y), letra, font=simbolo, fill=TEXTO)
    salida = BytesIO()
    imagen.save(salida, "PNG")
    salida.seek(0)
    return salida
