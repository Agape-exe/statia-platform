"""Descriptores deterministas de la forma de cada gráfico.

Solo guardan agregados (rangos, conteos, cuantiles, coeficientes y límites). Nunca
conservan coordenadas ni filas individuales. Se calculan con todos los casos válidos,
aunque la imagen de dispersión represente una muestra visual.
"""

import math

import numpy as np
from scipy import stats

from app.services.statistics.common import SKEW_SYMMETRIC

VERSION = 1
# Umbrales documentados en docs/STATISTICAL_ENGINE.md. Son señales descriptivas,
# no pruebas formales ni criterios para elegir un método.
TREND_MIN_R = 0.1
SPEARMAN_GAP = 0.1
CURVATURE_GAIN = 0.05
RESIDUAL_Z = 3.0
DISCRETE_RATIO = 0.1
GRID = 4
MIN_BIN_SUMMARY = 3


def number(value):
    value = float(value)
    return float(f"{value:.4g}") if math.isfinite(value) else None


def iqr_summary(values):
    q1, q3 = np.quantile(values, [0.25, 0.75])
    low, high = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    return {
        "count": int(np.sum((values < low) | (values > high))),
        "lower_fence": number(low),
        "upper_fence": number(high),
    }


def discretization(values):
    distinct = len(np.unique(values))
    return {
        "distinct_values": distinct,
        "integer_values": bool(np.all(np.mod(values, 1) == 0)),
        "repeated": distinct <= 12 or distinct / len(values) <= DISCRETE_RATIO,
    }


def scatter_shape(x, y):
    """Forma de la nube con todos los pares válidos: tendencia, densidad, atípicos y superposición."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n = len(x)
    # Cada pareja como un complejo: conteo exacto de posiciones sin 200 000 tuplas en memoria.
    positions = np.unique(x + 1j * y, return_counts=True)[1]
    shape = {
        "version": VERSION,
        "n": n,
        "x_range": [number(x.min()), number(x.max())],
        "y_range": [number(y.min()), number(y.max())],
        "x_discretization": discretization(x),
        "y_discretization": discretization(y),
        "overlapping_points": n - len(positions),
        "max_points_same_position": int(positions.max()),
        "x_outliers_iqr": iqr_summary(x),
        "y_outliers_iqr": iqr_summary(y),
    }
    notes = []
    if n < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        shape["trend"] = "no calculable"
        notes.append("Menos de tres pares o una variable constante: no se describe tendencia.")
        shape["notes"] = notes
        return shape
    slope, intercept = np.polyfit(x, y, 1)
    r = float(stats.pearsonr(x, y).statistic)
    rho = float(stats.spearmanr(x, y).statistic)
    residuals = y - (slope * x + intercept)
    spread = float(np.std(residuals, ddof=2)) if n > 2 else 0.0
    residual_outliers = int(np.sum(np.abs(residuals) > RESIDUAL_Z * spread)) if spread > 0 else 0
    trend = "creciente" if r >= TREND_MIN_R else "decreciente" if r <= -TREND_MIN_R else "sin tendencia lineal clara"
    shape.update(
        trend=trend,
        slope=number(slope),
        intercept=number(intercept),
        pearson_r=number(r),
        spearman_rho=number(rho),
        linear_r2=number(r * r),
        residual_outliers=residual_outliers,
    )
    gap = abs(rho - r) >= SPEARMAN_GAP
    curvature = False
    if n >= 5 and shape["x_discretization"]["distinct_values"] >= 3:
        z = (x - x.mean()) / x.std()
        fitted = np.polyval(np.polyfit(z, y, 2), z)
        total = float(np.sum((y - y.mean()) ** 2))
        quadratic = 1 - float(np.sum((y - fitted) ** 2)) / total
        shape["quadratic_r2"] = number(quadratic)
        curvature = quadratic - r * r >= CURVATURE_GAIN
    shape["nonlinearity_signals"] = {"pearson_spearman_gap": gap, "curvature": curvature}
    # Densidad en una cuadrícula de igual ancho: filas de Y (menor a mayor) por columnas de X.
    grid, _, _ = np.histogram2d(y, x, bins=GRID, range=[[y.min(), y.max()], [x.min(), x.max()]])
    shape["density_grid"] = {
        "rows": "Y de menor a mayor",
        "columns": "X de menor a mayor",
        "counts": grid.astype(int).tolist(),
    }
    shape["y_by_x_bins"] = x_bins(x, y)
    notes.append(f"Tendencia lineal {trend} en {n} pares válidos.")
    if gap:
        notes.append(
            "Pearson y Spearman difieren en al menos 0.1: posible relación monótona no lineal o influencia de atípicos."
        )
    if curvature:
        notes.append("Un ajuste cuadrático explica al menos 0.05 más de variación que el lineal: posible curvatura.")
    if not gap and not curvature:
        notes.append("Sin señales de no linealidad según la comparación Pearson/Spearman y el ajuste cuadrático.")
    if residual_outliers:
        notes.append(f"{residual_outliers} pares con residuo lineal mayor que 3 desviaciones: posibles atípicos.")
    repeated = [axis for axis in ("x", "y") if shape[f"{axis}_discretization"]["repeated"]]
    if repeated:
        notes.append(
            "Pocos valores distintos en "
            + " y ".join(axis.upper() for axis in repeated)
            + ": los puntos se superponen en filas o columnas (discretización o redondeo)."
        )
    shape["notes"] = notes
    return shape


def x_bins(x, y):
    """Medias y medianas de Y por tramos de X; omite resúmenes de tramos con menos de tres casos."""
    if len(x) < 10:
        return []
    distinct = np.unique(x)
    if len(distinct) <= 5:
        bounds = [(value, value) for value in distinct]
    else:
        edges = np.unique(np.quantile(x, np.linspace(0, 1, 6)))
        bounds = list(zip(edges[:-1], edges[1:]))
    bins = []
    for i, (low, high) in enumerate(bounds):
        mask = (x >= low) & ((x <= high) if i == len(bounds) - 1 or low == high else (x < high))
        count = int(mask.sum())
        item = {"x_from": number(low), "x_to": number(high), "n": count}
        if count >= MIN_BIN_SUMMARY:
            item.update(y_mean=number(np.mean(y[mask])), y_median=number(np.median(y[mask])))
        bins.append(item)
    return bins


def distribution_shape(values, counts, edges):
    values = np.asarray(values, dtype=float)
    n = len(values)
    shape = {
        "version": VERSION,
        "n": n,
        "outliers_iqr": iqr_summary(values),
        "discretization": discretization(values),
        "empty_bins": int(np.sum(np.asarray(counts) == 0)),
    }
    peak = int(np.argmax(counts))
    shape["modal_interval"] = [number(edges[peak]), number(edges[peak + 1])]
    padded = np.concatenate([[0], counts, [0]])
    shape["peaks"] = int(
        sum(
            padded[i] > padded[i - 1] and padded[i] >= padded[i + 1] and padded[i] >= 0.25 * max(counts)
            for i in range(1, len(padded) - 1)
        )
    )
    notes = []
    if n >= 3 and np.ptp(values) > 0:
        skewness = float(stats.skew(values, bias=False))
        shape["skewness"] = number(skewness)
        side = "positiva (cola a la derecha)" if skewness > 0 else "negativa (cola a la izquierda)"
        notes.append(
            f"Distribución aproximadamente simétrica (|asimetría| < {SKEW_SYMMETRIC})."
            if abs(skewness) < SKEW_SYMMETRIC
            else f"Asimetría {'moderada' if abs(skewness) < 1 else 'marcada'} {side}."
        )
    if shape["peaks"] >= 2:
        notes.append("Más de un intervalo con máximo local relevante: posible distribución multimodal.")
    if shape["outliers_iqr"]["count"]:
        notes.append(f"{shape['outliers_iqr']['count']} valores fuera de 1.5 RIC: posibles atípicos, conservados.")
    if shape["discretization"]["repeated"]:
        notes.append("Pocos valores distintos: la distribución es discreta o está redondeada.")
    shape["notes"] = notes
    return shape


def box_group_shape(values):
    values = np.asarray(values, dtype=float)
    return {"n": len(values), "outliers_iqr": iqr_summary(values)}


def bar_shape(counts):
    total = sum(counts.values())
    label, top = max(counts.items(), key=lambda item: item[1])
    return {
        "version": VERSION,
        "n": int(total),
        "categories": len(counts),
        "most_frequent": str(label),
        "most_frequent_share_percent": number(top / total * 100) if total else None,
    }


def table_shape():
    return {"version": VERSION, "notes": ["Los valores representados están en la tabla del mismo componente."]}
