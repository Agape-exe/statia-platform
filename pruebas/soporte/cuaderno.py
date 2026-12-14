"""Notebooks: descarga el .ipynb del análisis de 4.2 y lo ejecuta en un contenedor desechable (4.22 y 4.20).

El contenedor solo ve una carpeta temporal con el notebook y el CSV sintético: sin backend/.env, sin sesión y sin
el repositorio. Necesita Docker en marcha y red para instalar las versiones que el notebook declara.
"""

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from soporte.despliegue import PREFIJO, Campana, cliente
from soporte.local import resultado

IMAGEN = "python:3.12-slim"
CONVERSACION = "Media e histograma del puntaje"
CSV = b"id,puntaje\n1,10\n2,20\n3,30\n4,40\n5,60\n6,80\n"

EJECUTOR = r'''
import json, shutil, sys, zipfile
from pathlib import Path
import nbformat
from nbclient import NotebookClient

base = Path("/trabajo")
salida = {}
for caso, nombre, datos in [("original", "descriptivo.csv", "descriptivo.csv"),
                            ("renombrado", "otro_nombre (1).csv", "descriptivo.csv"),
                            ("alterado", "descriptivo.csv", "alterado.csv")]:
    carpeta = Path("/tmp") / caso
    carpeta.mkdir()
    shutil.copy(base / datos, carpeta / nombre)
    libro = nbformat.read(base / "notebook.ipynb", as_version=4)
    cliente = NotebookClient(libro, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(carpeta)}})
    error = ""
    try:
        cliente.execute()
    except Exception as fallo:
        error = str(fallo)[-600:]
    textos = [o.get("text", "") for c in libro.cells if c.cell_type == "code" for o in c.get("outputs", [])]
    hecho = {"error": error, "salida": "".join(textos)[-900:], "zip": (carpeta / "resultados.zip").is_file()}
    if hecho["zip"]:
        shutil.copy(carpeta / "resultados.zip", base / f"{caso}.zip")
    versiones = sorted((carpeta / "statia_archivos" / "entornos").glob("*/statia.json"))
    hecho["versiones"] = [json.loads(v.read_text()) for v in versiones]
    salida[caso] = hecho
(base / "salida.json").write_text(json.dumps(salida))
'''


def proyecto_de_agentes(ctx):
    filas = ctx.rest("GET", params={"name": f"eq.{PREFIJO}agentes", "select": "id"}).json()
    if len(filas) != 1:
        raise RuntimeError("No está el proyecto sintético de los casos con agente.")
    pid = filas[0]["id"]
    listado = ctx.api("GET", f"/projects/{pid}/notebooks").json()["items"]
    cid = next(i["conversation_id"] for i in listado if i["title"] == CONVERSACION)
    return pid, cid, listado


def leer_zip(ruta):
    with zipfile.ZipFile(ruta) as z:
        return {n: z.read(n) for n in z.namelist()}


def ejecutar_fuera(ctx):
    """Descarga y ejecuta una vez; 4.20 y 4.22 leen el mismo resultado."""
    pid, cid, listado = proyecto_de_agentes(ctx)
    r = ctx.api("GET", f"/projects/{pid}/notebooks/{cid}/download", etiqueta="descarga del notebook")
    if r.status_code != 200:
        raise RuntimeError(f"No se descargó el notebook ({r.status_code}).")
    ctx.anota(f"Notebook: {len(r.content)} bytes, SHA-256 {hashlib.sha256(r.content).hexdigest()}")
    with TemporaryDirectory(prefix="statia-cuaderno-") as temporal:
        raiz = Path(temporal)
        (raiz / "notebook.ipynb").write_bytes(r.content)
        (raiz / "descriptivo.csv").write_bytes(CSV)
        (raiz / "alterado.csv").write_bytes(CSV.replace(b"2,20", b"2,21"))
        (raiz / "ejecutar.py").write_text(EJECUTOR, encoding="utf-8")
        orden = "pip install -q nbclient nbformat ipykernel && python /trabajo/ejecutar.py"
        hecho = subprocess.run(["docker", "run", "--rm", "-v", f"{raiz}:/trabajo", IMAGEN, "sh", "-c", orden],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=2400,
                               check=False)
        if hecho.returncode:
            raise RuntimeError(f"El contenedor terminó con error: {hecho.stderr[-600:]}")
        salida = json.loads((raiz / "salida.json").read_text(encoding="utf-8"))
        zips = {c: leer_zip(raiz / f"{c}.zip") for c in salida if salida[c]["zip"]}
    return pid, listado, salida, zips


def comprobar(zips, caso):
    archivos = zips.get(caso, {})
    tablas = [v.decode("utf-8-sig").replace("\r", "") for n, v in archivos.items() if n.endswith(".csv")]
    celdas = [fila.split(",") for t in tablas for fila in t.split("\n")]
    medias = [float(f[1]) for f in celdas if len(f) == 2 and f[0].startswith("Media")]
    ns = [float(f[1]) for f in celdas if len(f) == 2 and f[0].startswith("Número")]
    pngs = [v for n, v in archivos.items() if n.endswith(".png")]
    return {"media": medias[:1], "n": ns[:1], "png": bool(pngs) and pngs[0][:8] == b"\x89PNG\r\n\x1a\n",
            "archivos": sorted(archivos)}


def caso_del_csv_al_notebook(ctx, salida, zips):
    hallado = comprobar(zips, "original")
    ctx.anota(f"Ejecución con el original: error «{salida['original']['error'] or 'ninguno'}»; {hallado}")
    ctx.anota(f"Entorno: imagen {IMAGEN}; versiones {salida['original']['versiones']}")
    ctx.exige("El notebook termina fuera de Statia sin credenciales",
              not salida["original"]["error"] and salida["original"]["zip"])
    ctx.exige("n = 4 y media 25 (tolerancia 1e-8)",
              hallado["n"] == [4.0] and bool(hallado["media"]) and abs(hallado["media"][0] - 25) < 1e-8)
    ctx.exige("Genera un histograma PNG válido y un ZIP recalculado", hallado["png"])
    return (f"El notebook se ejecutó en un contenedor {IMAGEN} desechable: media {hallado['media']}, "
            f"n {hallado['n']}, PNG válido {hallado['png']}.")


def caso_del_original_exigido(ctx, salida, zips, pid, listado):
    renombrado, alterado = salida["renombrado"], salida["alterado"]
    ctx.anota(f"Renombrado: error «{renombrado['error'] or 'ninguno'}»")
    ctx.anota(f"Alterado: salida {alterado['salida']!r}; error «{alterado['error'][-300:]}»")
    ctx.exige("El original exacto se admite aunque cambie de nombre",
              not renombrado["error"] and comprobar(zips, "renombrado")["media"] == [25.0])
    ctx.exige("La copia alterada detiene la ejecución sin resultados",
              bool(alterado["error"]) and not alterado["zip"] and "No se acepta" in alterado["salida"] + alterado["error"]
              or bool(alterado["error"]) and not alterado["zip"] and "Falta" in alterado["error"])
    todas = ctx.api("GET", f"/projects/{pid}/conversations").json()
    todas = todas if isinstance(todas, list) else todas.get("items", [])
    con_analisis = {i["conversation_id"] for i in listado}
    vacia = next(c["id"] for c in todas if c["id"] not in con_analisis and c["title"] == "Nueva conversación")
    r = ctx.api("GET", f"/projects/{pid}/notebooks/{vacia}/download", etiqueta="descarga sin análisis")
    ctx.exige("La conversación sin análisis no se lista y su descarga devuelve 404",
              vacia not in con_analisis and r.status_code == 404)
    return "El original renombrado se admitió, la copia alterada detuvo la ejecución y sin análisis la descarga dio 404."


def ambos():
    """Ejecuta el notebook una sola vez y devuelve los resultados de 4.22 y 4.20."""
    with cliente() as http:
        ctx = Campana("4.22", http)
        ctx.token()
        pid, listado, salida, zips = ejecutar_fuera(ctx)
        cierre = "La carpeta temporal se eliminó; el proyecto de los casos con agente se borra al cerrar la campaña."
        texto = caso_del_csv_al_notebook(ctx, salida, zips)
        primero = resultado(ctx.criterios, texto, "\n".join(ctx.lineas), limpieza=cierre)
        desde = len(ctx.lineas)
        ctx.criterios = []
        texto = caso_del_original_exigido(ctx, salida, zips, pid, listado)
        segundo = resultado(ctx.criterios, texto, "\n".join(ctx.lineas[desde:]), limpieza=cierre)
    return primero, segundo


if __name__ == "__main__":
    from soporte.registro import ahora, guardar, indice, pendiente

    if not (pendiente("4.22") and pendiente("4.20")):
        sys.exit("4.20 o 4.22 ya tienen resultado en esta campaña.")
    inicio = ahora()
    for caso, hecho in zip(("4.22", "4.20"), ambos(), strict=True):
        guardar(caso, hecho["estado"], hecho["obtenido"], criterios=hecho["criterios"], consola=hecho["consola"],
                limpieza=hecho["limpieza"], inicio=inicio)
        print(f"{caso} {hecho['estado']} · {hecho['obtenido']}")
    indice()
