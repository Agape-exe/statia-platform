"""Archivos ficticios y deterministas. Ningún dato procede de personas ni de usuarios."""

from pathlib import Path


def tabla_csv(ruta: Path, filas: int, separador=",", codificacion="utf-8"):
    lineas = [separador.join(("id", "grupo", "puntaje"))]
    lineas += [separador.join((str(i), "AB"[i % 2], str(10 + i % 71))) for i in range(1, filas + 1)]
    ruta.write_bytes(("\n".join(lineas) + "\n").encode(codificacion))
    return ruta


def libro_xls(ruta: Path, hojas=2, filas=30):
    import xlwt

    libro = xlwt.Workbook()
    for numero in range(1, hojas + 1):
        hoja = libro.add_sheet(f"Hoja{numero}")
        for columna, nombre in enumerate(("id", "grupo", "puntaje")):
            hoja.write(0, columna, nombre)
        for i in range(1, filas + 1):
            for columna, valor in enumerate((i, "AB"[i % 2], 10 * numero + i % 7)):
                hoja.write(i, columna, valor)
    libro.save(str(ruta))
    return ruta
