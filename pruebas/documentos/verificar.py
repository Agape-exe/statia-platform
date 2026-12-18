"""Comprueba que Excel, informes, Capstone y resumen digan lo mismo que las fichas.

    python pruebas/documentos/verificar.py <carpeta de entregables>
"""

import argparse
import json
import re
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path

import openpyxl
from docx import Document
from docx.table import Table
from fuentes import ESTADOS, INFORMES, PRIVADO, REPO, cargar_casos, contar, total_excel, total_texto

# Marcas de redacción de bitácora o de instrumentación que no deben llegar a un documento final.
BITACORA = re.compile(r"arnés|bitácora|Análisis posterior|Corrección del registro|registro inicial lo dejó", re.I)


def textos(doc):
    for bloque in doc.iter_inner_content():
        if isinstance(bloque, Table):
            for fila in bloque.rows:
                yield " | ".join(celda.text for celda in fila.cells)
        else:
            yield bloque.text


def filas_con(doc, encabezado):
    for tabla in doc.tables:
        if [c.text for c in tabla.rows[0].cells][: len(encabezado)] == encabezado:
            return [[c.text for c in fila.cells] for fila in tabla.rows[1:]]
    raise ValueError(f"No está la tabla {encabezado}.")


def revisar(carpeta, solo_e2e=False):
    casos, fallos = cargar_casos(), []
    por_cp = {c["cp"]: c for c in casos}

    def exigir(condicion, mensaje):
        if not condicion:
            fallos.append(mensaje)

    libro = openpyxl.load_workbook(carpeta / "casos de prueba.xlsx", read_only=True)
    matriz = [f for f in libro["Matriz de Pruebas"].iter_rows(values_only=True)]
    filas = {f[0]: f for f in matriz if f[0] and str(f[0]).startswith("CP-")}
    exigir(set(filas) == set(por_cp), "Excel: la matriz no tiene exactamente los casos vigentes.")
    for cp, fila in filas.items():
        exigir(cp in por_cp and fila[3] == ESTADOS[por_cp[cp]["estado"]], f"Excel: estado distinto en {cp}.")
    exigir(any(f[1] == total_excel(casos) for f in matriz), "Excel: la fila de totales no coincide.")
    fichas = [f for f in libro["Casos de Prueba"].iter_rows(values_only=True) if f[0] == "Nro de Caso"]
    exigir([f[1] for f in fichas] == [c["cp"] for c in casos], "Excel: las fichas no siguen la matriz.")

    documentos = []
    for codigo, nombre, tipo in INFORMES:
        propios = [c for c in casos if c["tipo"] == tipo]
        doc = Document(carpeta / f"{nombre}.docx")
        documentos.append((nombre, doc))
        completo = "\n".join(textos(doc))
        exigir(total_texto(propios) in completo, f"{nombre}: falta «{total_texto(propios)}».")
        indice = filas_con(doc, ["ID", "Caso", "Estado", "Evidencia"])
        exigir({f[0]: f[2] for f in indice} == {c["informe_id"]: c["estado"] for c in propios},
               f"{nombre}: el índice de casos no coincide con las fichas.")
        matriz_anexo = filas_con(doc, ["ID del informe", "ID en Excel", "ID de matriz", "Campaña y revisión"])
        exigir({tuple(f[:4]) for f in matriz_anexo}
               == {(c["informe_id"], c["cp"], c["id"], f"{c['resultado']['campaña'][:2]} · {c['revision']}") for c in propios},
               f"{nombre}: la matriz de trazabilidad no coincide con las fichas.")
        exigir((carpeta / f"{nombre}.pdf").exists(), f"{nombre}: falta el PDF.")
        if codigo == "E2E":
            enlaces = [r.target_ref for r in doc.part.rels.values() if r.is_external]
            for caso in propios:
                if not caso["selenium"]:
                    continue
                evidencia = caso["ruta"] + "/evidencia/recorrido.mp4"
                video = REPO / evidencia
                exigir(video.is_file(), f"{caso['id']}: falta el video.")
                if not video.is_file():
                    continue
                exigir(video.stat().st_size == caso["resultado"]["métricas"].get("video_bytes"),
                       f"{caso['id']}: tamaño distinto al registro.")
                info = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                       "stream=codec_name,width,height,r_frame_rate", "-of", "json", str(video)],
                                      capture_output=True, text=True, check=True)
                flujo = json.loads(info.stdout)["streams"][0]
                exigir(flujo == {"codec_name": "h264", "width": 1280, "height": 720, "r_frame_rate": "8/1"},
                       f"{caso['id']}: formato de video inesperado.")
                patron = rf"https://github\.com/Agape-exe/statia-platform/blob/[a-f0-9]{{40}}/{re.escape(evidencia)}"
                exigir(any(re.fullmatch(patron, e) for e in enlaces), f"{caso['id']}: falta vínculo inmutable al MP4.")

    if not solo_e2e:
        resumen = (carpeta / "resumen_resultados.md").read_text(encoding="utf-8")
        exigir(total_texto(casos) in resumen, "Resumen: el total no coincide.")

        capstone = Document(carpeta / "Informe Capstone Statia.docx")
        documentos.append(("Informe Capstone Statia", capstone))
        anexo = {f[0]: f[4] for f in filas_con(capstone, ["Caso", "Tipo", "Módulo", "Título", "Estado"])}
        exigir(anexo == {c["id"]: c["estado"] for c in casos}, "Capstone: el anexo no coincide con las fichas.")
        pase, observado, falla, no_ejecutado, total = contar(casos)
        texto = "\n".join(textos(capstone))
        for frase in (f"De {total} casos de prueba", f"{pase} PASE, {falla} FALLA, {observado} OBSERVADO"):
            exigir(frase in texto, f"Capstone: falta «{frase}».")
        exigir(not re.search(r"96 de 96|96 of 96|matriz de 96", texto), "Capstone: quedan cifras anteriores.")

    estados = Counter(c["estado"] for c in casos)
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    for estado, cuantos in estados.items():
        filas_estado = re.findall(rf"^\| \[.*\| {estado} \| [12] \|", readme, re.M)
        exigir(len(filas_estado) == cuantos, f"pruebas/README.md: {estado} no coincide.")

    for nombre, doc in documentos:
        completo = "\n".join(textos(doc))
        exigir("Fallas abiertas" not in completo, f"{nombre}: queda la sección «Fallas abiertas».")
        exigir("Melissa" not in completo, f"{nombre}: el nombre no es el de los entregables.")
        exigir(not (hallado := BITACORA.search(completo)), f"{nombre}: redacción de bitácora ({hallado and hallado[0]}).")
    for archivo in [*carpeta.glob("*.docx"), carpeta / "casos de prueba.xlsx", carpeta / "resumen_resultados.md"]:
        if archivo.name.startswith(("Manual", "Project")):
            continue
        if archivo.suffix == ".md":
            partes = [archivo.read_text(encoding="utf-8")]
        else:
            with zipfile.ZipFile(archivo) as z:
                partes = [re.sub(r"<[^>]+>", " ", z.read(n).decode("utf-8", "ignore"))
                          for n in z.namelist() if n.endswith(".xml")]
        exigir(not any(PRIVADO.search(p) for p in partes), f"{archivo.name}: posible correo, clave o token.")
    return casos, fallos


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("carpeta", type=Path)
    cli.add_argument("--solo-e2e", action="store_true", help="Comprueba Excel y los nueve informes; Capstone y resumen conservan el corte histórico.")
    args = cli.parse_args()
    casos, fallos = revisar(args.carpeta, args.solo_e2e)
    print(total_excel(casos))
    print("\n".join(fallos) if fallos else
          ("Excel, informes y README coinciden. Capstone y resumen quedan en su corte histórico."
           if args.solo_e2e else "Excel, informes, Capstone, resumen y README coinciden."))
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
