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


def descriptivo(ruta):
    ruta.write_bytes(b"id,puntaje\n1,10\n2,20\n3,30\n4,40\n5,60\n6,80\n")
    return ruta


def sin_instrumento(ruta):
    ruta.write_bytes(b"id,puntaje\n1,10\n2,20\n3,30\n")
    return ruta


def encuesta(ruta):
    """60 filas, seis categorías TSV y 58 edades válidas (suma 2579)."""
    import pandas as pd
    import pyreadstat

    distritos = ["Arequipa; sur"] * 22 + ["Lima, centro"] * 20 + ["Cusco"] * 15 + [" cusco", "NA", "CUSCO"]
    edades = [44] * 57 + [71, 99, 99]
    tabla = pd.DataFrame({"id": list(range(1, 61)), "distrito": distritos, "edad": edades,
                          "sexo": [1, 2] * 30, "satisfaccion": [1, 2, 3, 4, 5, -1] * 10})
    if ruta.suffix == ".tsv":
        tabla.to_csv(ruta, sep="\t", index=False)
    else:
        tabla.loc[22, "distrito"] = "Arequipa; sur"
        pyreadstat.write_sav(tabla, str(ruta),
                             variable_value_labels={"sexo": {1: "F", 2: "M", 9: "Perdido"},
                                                    "edad": {99: "Perdido"},
                                                    "satisfaccion": {-1: "Perdido"}},
                             missing_ranges={"edad": [99], "sexo": [9], "satisfaccion": [-1]})
    return ruta
