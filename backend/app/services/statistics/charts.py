"""PNG con Agg sin interfaz gráfica; figuras liberadas tras cada exportación."""

import io
import textwrap

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from app.services.statistics.chart_shape import (
    bar_shape,
    box_group_shape,
    distribution_shape,
    scatter_shape,
    table_shape,
)


class Charts:
    def __init__(self, prefix):
        self.prefix = prefix
        self.resources = {}
        self.details = {}

    def make(self, title, xlabel, ylabel, draw, **details):
        if len(self.resources) >= 8:
            return None
        figure = Figure(figsize=(7.2, 4.8), dpi=130, layout="constrained")
        FigureCanvasAgg(figure)
        ax = figure.add_subplot()
        try:
            ax.set_title(textwrap.fill(title, 65), wrap=True)
            ax.set_xlabel(textwrap.fill(xlabel, 50))
            ax.set_ylabel(textwrap.fill(ylabel, 50))
            ax.spines[["top", "right"]].set_visible(False)
            plotted = draw(ax)
            output = io.BytesIO()
            figure.savefig(output, format="png")
            name = f"graficos/{self.prefix}_{len(self.resources) + 1}.png"
            self.resources[name] = output.getvalue()
            if details["kind"] == "histograma":
                counts, edges, _ = plotted
                details.update(counts=counts.astype(int).tolist(), edges=edges.tolist())
                details["shape"] = distribution_shape(details.pop("values"), counts.astype(int).tolist(), edges)
            self.details[name] = dict(title=title, x=xlabel, y=ylabel, **details)
            return name
        finally:
            figure.clear()

    def histogram(self, values, label):
        # Con listas, Matplotlib crea un objeto por valor (~35 MiB en 200 000 filas).
        values = np.asarray(values, dtype=float)
        return self.make(
            f"Distribución de {label}",
            label,
            "Frecuencia",
            lambda ax: ax.hist(
                values, bins=min(30, max(1, int(np.sqrt(len(values))))), color="#386b87", edgecolor="white"
            ),
            kind="histograma",
            values=values,
        )

    def frequencies(self, counts, label):
        return self.make(
            f"Frecuencias de {label}",
            label,
            "Observaciones válidas",
            lambda ax: (
                ax.bar([str(c) for c in counts], list(counts.values()), color="#386b87"),
                ax.tick_params(axis="x", labelrotation=35),
            ),
            kind="barras",
            categories=[{"label": str(key), "count": int(value)} for key, value in counts.items()],
            shape=bar_shape(counts),
        )

    def box(self, arrays, labels, label):
        arrays = [np.asarray(values, dtype=float) for values in arrays]

        def draw(ax):
            artists = ax.boxplot(arrays, tick_labels=labels, showmeans=True)
            for i, label_name in enumerate(labels):
                box = artists["boxes"][i].get_ydata()
                summaries.append(
                    dict(
                        group=str(label_name),
                        q1=float(box[0]),
                        q3=float(box[2]),
                        median=float(artists["medians"][i].get_ydata()[0]),
                        mean=float(artists["means"][i].get_ydata()[0]),
                        **box_group_shape(arrays[i]),
                    )
                )
            ax.legend(
                handles=[
                    Line2D([], [], marker="^", color="green", linestyle="none", label="Media"),
                    Line2D([], [], color="#ff7f0e", label="Mediana"),
                ],
                loc="best",
            )

        summaries = []
        return self.make(
            f"Diagrama de caja de {label}",
            "Grupo" if len(arrays) > 1 else "Observaciones",
            label,
            draw,
            kind="caja",
            groups=summaries,
            legend="Triángulo verde: media. Línea naranja: mediana.",
            shape={"version": 1, "notes": ["Cuartiles, media, mediana, N y atípicos 1.5 RIC por grupo en groups."]},
        )

    def scatter(self, x, y, xlabel, ylabel, shape=None):
        indexes = np.linspace(0, len(x) - 1, min(2000, len(x)), dtype=int)
        suffix = " (muestra visual uniforme de 2000 parejas)" if len(x) > 2000 else ""
        return self.make(
            f"{xlabel} y {ylabel}{suffix}",
            xlabel,
            ylabel,
            lambda ax: ax.scatter(np.asarray(x)[indexes], np.asarray(y)[indexes], alpha=0.5, s=12, color="#386b87"),
            kind="dispersión",
            displayed=len(indexes),
            shape=shape or scatter_shape(x, y),
        )

    def matrix(self, matrix, labels):
        def draw(ax):
            im = ax.imshow(matrix, vmin=-1, vmax=1, cmap="RdBu_r")
            ax.set_xticks(range(len(labels)), labels, rotation=35, ha="right")
            ax.set_yticks(range(len(labels)), labels)
            ax.figure.colorbar(im, ax=ax, label="Coeficiente")

        return self.make(
            "Matriz de correlaciones (N por pareja en tabla)",
            "",
            "",
            draw,
            kind="matriz de correlaciones",
            axes=list(labels),
            shape=table_shape(),
        )

    def contingency(self, observed, rows, columns, row_label, column_label):
        def draw(ax):
            im = ax.imshow(observed, vmin=0, cmap="Blues")
            ax.set_xticks(range(len(columns)), columns, rotation=35, ha="right")
            ax.set_yticks(range(len(rows)), rows)
            ax.figure.colorbar(im, ax=ax, label="Frecuencia observada")

        return self.make(
            "Tabla de contingencia observada",
            column_label,
            row_label,
            draw,
            kind="mapa de frecuencias",
            shape=table_shape(),
        )
