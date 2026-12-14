"""Gráfico del Capstone: casos por tipo y estado. Requiere matplotlib (entorno del backend).

    backend/.venv/Scripts/python.exe pruebas/documentos/grafico.py <salida.png>
"""

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from fuentes import INFORMES, cargar_casos, contar
from matplotlib.ticker import MultipleLocator

COLORES = (("PASE", "#7B2D63"), ("OBSERVADO", "#B7791F"), ("FALLA", "#C0392B"), ("NO EJECUTADO", "#9AA0A6"))


def main(salida):
    casos = cargar_casos()
    nombres = [nombre.removesuffix(" Statia").removeprefix("Pruebas ").removeprefix("de ").replace(" (Terra)", "")
               for _, nombre, _ in INFORMES]
    cuentas = [contar([c for c in casos if c["tipo"] == tipo]) for _, _, tipo in INFORMES]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, eje = plt.subplots(figsize=(7.2, 3.5))
    base = [0] * len(nombres)
    for i, (estado, color) in enumerate(COLORES):
        valores = [c[i] for c in cuentas]
        if not any(valores):
            continue
        eje.bar(nombres, valores, bottom=base, color=color, label=estado, edgecolor="white", linewidth=0.8)
        base = [b + v for b, v in zip(base, valores)]
    for i, cuenta in enumerate(cuentas):
        pase, total = cuenta[0], cuenta[4]
        eje.text(i, total + 0.3, f"{pase}/{total}", ha="center", fontsize=8)
    eje.set_ylim(0, 22)
    eje.yaxis.set_major_locator(MultipleLocator(5))
    eje.set_ylabel("Casos (la cifra indica PASE/total)")
    eje.legend(frameon=False, fontsize=7.5, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.12))
    plt.xticks(rotation=20, fontsize=8)
    fig.savefig(salida, dpi=200, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    main(sys.argv[1])
