"""Construye los archivos editables y los datos temporales para Excel."""

import argparse
import json
from pathlib import Path

from fuentes import AREAS, INFORMES_INICIALES, PRUEBAS, cargar_casos, contar, metadatos
from informes import informe, resumen


def main():
    opciones = argparse.ArgumentParser(description=__doc__)
    opciones.add_argument('salida', type=Path)
    opciones.add_argument('datos_excel', type=Path)
    args = opciones.parse_args()
    for ruta in (args.salida, args.datos_excel):
        if ruta.resolve().is_relative_to(PRUEBAS.parent):
            opciones.error('La salida y los datos temporales deben quedar fuera del repositorio.')
    args.salida.mkdir(parents=True, exist_ok=True)
    casos = cargar_casos(INFORMES_INICIALES)
    meta = metadatos()
    for nombre, codigo, _ in INFORMES_INICIALES:
        informe(args.salida, nombre, codigo, [c for c in casos if c['informe'] == nombre], meta)
    resumen(args.salida, casos, meta, INFORMES_INICIALES)
    args.datos_excel.write_text(json.dumps({
        'casos': casos, 'areas': AREAS, 'metadatos': meta, 'totales': contar(casos),
    }, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
