"""Proyecta los registros de carga y las trazas de Terra para los informes."""

import json
import re

from fuentes import PRUEBAS, leer

CABECERA_CARGA = ('Escenario', 'Tamaño', 'Filas', 'Columnas', 'Tiempo', 'RSS')
CABECERA_TERRA = ('Turnos del registro', 'Interacción y herramientas', 'Resultados guardados')

TRAZAS = {
    '5.1': [
        ((2,), 'Descripción automática al adjuntar. La traza registra una solicitud al proveedor.', '0 análisis.'),
        ((3,), 'Descripción pedida por escrito. La traza registra una solicitud al proveedor.', '0 análisis.'),
    ],
    '5.2': [
        ((5,), 'En la conversación de 4.2, pidió el código. Una solicitud al proveedor, sin código en la respuesta.',
         'Se reutilizó el cálculo de Code Interpreter de 4.2 (media 25, n = 4).'),
    ],
    '5.3': [
        ((8, 11, 13), ('El registro reúne tres envíos. La consola conserva dos trazas de una solicitud: '
         'correspondencia de instrumento y, en otra conversación, discrepancia con clima.'),
         'La consola contiene las respuestas de correspondencia y discrepancia. No consigna un análisis nuevo.'),
    ],
    '5.4': [
        ((14,), 'En la conversación con el análisis previo, pidió una columna inexistente. Una solicitud al proveedor.',
         'La cantidad de análisis quedó igual.'),
    ],
    '5.5': [
        ((7, 9, 16, 18, 19), ('El registro reúne cinco envíos. La consola conserva una traza de una solicitud '
         'para explicar los ajustes de lectura.'), 'Se cotejó el original descargado. La consola no consigna un análisis guardado.'),
    ],
    '5.7': [
        ((23,), 'Primera petición ambigua. Dos solicitudes al proveedor y ejecución descriptiva.',
         '1 manifiesto de peso y talla (n = 10), con una tabla y sin gráficos.'),
        ((28,), 'Repetición: una solicitud de decisión al proveedor. Terra pidió aclarar la comparación.',
         'FastAPI devolvió 0 análisis para la conversación.'),
    ],
    '5.8': [
        ((24,), ('Dos solicitudes al proveedor según la traza. Code Interpreter calculó los descriptivos. '
         'La relectura consultó el detalle en FastAPI (HTTP 200).'), '1 manifiesto con tabla (n = 3, media 61,5), sin gráficos.'),
    ],
    '5.9': [
        ((25,), ('Dos solicitudes al proveedor según la traza. Code Interpreter calculó los descriptivos '
         'y produjo el histograma. La relectura abrió el PNG y el ZIP.'),
         '1 manifiesto con tabla (n = 3, media 61,5) y un histograma de peso.'),
    ],
}


def traza_terra(anterior):
    turnos = {
        turno['n']: turno for linea in leer(PRUEBAS / 'turnos.jsonl').splitlines()
        if linea.strip() and (turno := json.loads(linea))['caso'] == anterior
    }
    registros = TRAZAS[anterior]
    if set(turnos) != {n for numeros, _, _ in registros for n in numeros}:
        raise ValueError(f'La evidencia de turnos cambió para {anterior}.')
    return [
        (', '.join(f'#{n} ({turnos[n]["operación"]})' for n in numeros), operacion, guardado)
        for numeros, operacion, guardado in registros
    ]


def decimal(valor):
    return str(valor).replace('.', ',')


def carga(anterior):
    carpeta = PRUEBAS / 'carga' / anterior
    if anterior == '4.3':
        return [
            (m['escenario'], f'{decimal(m["csv_mib"])} MiB', f'{m["filas"]:,}'.replace(',', '.'), m['columnas'],
             f'{decimal(m["ingesta_s"])} s', f'{decimal(m["ingesta_pico_total_mib"])} MiB')
            for linea in leer(carpeta / 'medicion-repetida.txt').splitlines() if linea.strip()
            for m in [json.loads(linea)]
        ]
    consola = leer(carpeta / 'consola.txt')
    sin_dato = '—'
    if anterior == '4.15':
        return [
            (archivo, f'{tamano} B', sin_dato, sin_dato, f'{decimal(tiempo)} s', f'{decimal(rss)} MiB')
            for archivo, tamano, tiempo, rss in re.findall(
                r'^([\w.]+): (\d+) bytes, ([\d.]+) s, RSS hijo [\d.]+ MiB, combinado ([\d.]+) MiB\.',
                consola, re.MULTILINE,
            )
        ]
    if anterior == '4.18':
        tamano, tiempo, rss = re.search(r': (\d+) bytes, ([\d.]+) s, RSS hijo [\d.]+ MiB, combinado ([\d.]+)', consola).groups()
        return [('Ingesta XLS', f'{tamano} B', sin_dato, sin_dato, f'{decimal(tiempo)} s', f'{decimal(rss)} MiB')] + [
            (f'{hoja} · ronda {ronda}', f'{tamano} B', filas, columnas, f'{decimal(tiempo)} s', f'{decimal(rss)} MiB')
            for ronda, hoja, columnas, filas, tiempo, rss in re.findall(
                r'Ronda (\d+), hoja (\w+): (\d+) columnas, (\d+) filas, ([\d.]+) s, RSS hijo [\d.]+ MiB, combinado ([\d.]+)',
                consola,
            )
        ]
    if anterior == '4.17':
        primero, mediana, rss = re.search(r'Primera consulta ([\d.]+) ms, mediana de repetición ([\d.]+) ms y pico ([\d.]+)', consola).groups()
        return [('4 GET de exploración', sin_dato, sin_dato, sin_dato,
                 f'Inicial {decimal(primero)} ms\nMediana posterior {decimal(mediana)} ms', f'{decimal(rss)} MiB')]
    mediana, p95, rss = re.search(r'mediana ([\d.]+) ms, p95 ([\d.]+) ms(?:, RSS muestreado| y pico) ([\d.]+)', consola).groups()
    nombre, filas = ('30 GET · concurrencia 10', sin_dato) if anterior == '4.4' else ('8 GET · concurrencia 4', '20 por GET')
    return [(nombre, sin_dato, filas, sin_dato, f'Mediana {decimal(mediana)} ms\np95 {decimal(p95)} ms', f'{decimal(rss)} MiB')]
