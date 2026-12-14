"""Mide el perfilado y la lectura al ejecutar directamente el proceso hijo real."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ejecutar import BACKEND, ENV_AISLADO, PYTHON, comando

ENTRADAS = {
    "normal.csv": b"id,peso,grupo\n007,60.5,A\n012,61.1,B\n021,NA,A\n",
    "utf16.csv": "Encuesta\n\nid;peso;\n007;60,5;\n012;NA;\n021;65,5;\n".encode("utf-16"),
    "legado.tsv": "lugar\tpeso\nBreña\t61\nJesús\t63\n".encode("cp1252"),
    "anidado.json": b'{"casos":[{"persona":{"codigo":"007"},"peso":62.5},{"persona":{"codigo":"012"},"peso":null}]}',
}
OBJETIVOS = ["app/services/profiling.py", "app/services/text_tables.py"]


def main():
    sys.path.insert(0, str(BACKEND))
    from app.core.config import Settings
    from app.services.ingestion_worker import limits

    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(errors="backslashreplace")
    with TemporaryDirectory(prefix="statia-cobertura-lectores-") as tmp:
        raiz = Path(tmp)
        entorno = {**ENV_AISLADO, "COVERAGE_FILE": str(raiz / ".coverage")}
        for i, (nombre, datos) in enumerate(ENTRADAS.items(), 1):
            carpeta = raiz / str(i)
            carpeta.mkdir()
            fuente = carpeta / nombre
            fuente.write_bytes(datos)
            entrada = {"name": nombre, "path": str(fuente), "workdir": str(carpeta),
                       "limits": limits(Settings(_env_file=None))}
            medicion = subprocess.run(
                [PYTHON, "-m", "coverage", "run", "--branch", "--append",
                 "--include=" + ",".join("*/" + f for f in OBJETIVOS), "-m", "app.services.ingestion_worker"],
                cwd=BACKEND, env=entorno, input=json.dumps(entrada), capture_output=True, text=True,
                encoding="utf-8", check=True, timeout=90,
            )
            respuesta = json.loads(medicion.stdout)
            perfil = respuesta.get("metadata", {}).get("profile")
            assert perfil and respuesta["tables"], f"El proceso hijo no produjo una tabla para {nombre}."
            assert fuente.read_bytes() == datos, f"Cambió el archivo de entrada {nombre}."
            print(f"{nombre}: {perfil['row_count']} filas, {perfil['column_count']} columnas y original intacto.")
        codigo, reporte = comando([PYTHON, "-m", "coverage", "report", "-m", *OBJETIVOS], env=entorno)
        print(reporte.rstrip())
        return codigo


if __name__ == "__main__":
    sys.exit(main())
