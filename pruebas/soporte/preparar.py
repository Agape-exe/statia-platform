"""Deja las fichas de la campaña en NO EJECUTADO y deriva el índice. No toca casos ya ejecutados.

La evidencia anterior queda en la revisión histórica enlazada desde cada ficha.
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from soporte.casos import CASOS
from soporte.registro import (
    CAMPANA,
    REPO,
    carpeta,
    escribir_ficha,
    guardar,
    indice,
    leer,
)

EJECUTOR = '''"""Ejecutar desde la raíz con backend/.venv/Scripts/python.exe."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from soporte.ejecutar import main  # noqa: E402

if __name__ == "__main__":
    main("{}")
'''


def main():
    for caso, ficha in CASOS.items():
        destino = carpeta(caso)
        destino.mkdir(parents=True, exist_ok=True)
        (destino / "ejecutar.py").write_text(EJECUTOR.format(caso), encoding="utf-8", newline="\n")
        actual = leer(caso)
        if actual and actual.get("campaña") == CAMPANA["id"]:
            escribir_ficha(caso)
            continue
        # Solo archivos versionados: su contenido ya consta en Git.
        versionados = subprocess.run(["git", "ls-files", "-z", str(destino)], cwd=REPO, capture_output=True,
                                     text=True, encoding="utf-8", check=True).stdout.split("\0")
        for nombre in filter(None, versionados):
            archivo = REPO / nombre
            if archivo.name != "ejecutar.py":
                archivo.unlink(missing_ok=True)
        guardar(caso, "NO EJECUTADO", "Sin ejecución en esta campaña.",
                limpieza="Sin recursos creados.", entorno=ficha["entorno"])
    indice()
    print(f"{len(CASOS)} fichas preparadas para {CAMPANA['id']}.")


if __name__ == "__main__":
    main()
