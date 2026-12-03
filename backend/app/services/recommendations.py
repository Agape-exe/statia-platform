"""Candidatos por hoja. La viabilidad final se revalida contra el original."""

from app.services.statistics.catalog import CATALOG


def candidates_for(profile):
    usable = [
        c
        for c in profile["columns"]
        if not c["possible_identifier"]
        and not c["possible_temporal"]
        and c["unique"] >= 2
        and not c.get("ambiguous_missing")
    ]
    measures = [c["name"] for c in usable if c["statistical_type"] == "quantitative" and c.get("min") != c.get("max")]
    groups = [
        c for c in usable if c["statistical_type"] in ("categorical", "categorical_or_ordinal") and c["unique"] <= 20
    ]
    candidates = {"descriptive": {"measures": measures, "categories": [c["name"] for c in groups]}}
    if len(measures) >= 2 and profile["row_count"] >= 3:
        candidates["pearson"] = {"measures": measures}
    for code, binary in [("welch_t", True), ("welch_anova", False)]:
        names = [
            c["name"]
            for c in groups
            if (c["unique"] == 2) == binary
            and profile["row_count"] >= 2 * c["unique"]
            and all(level.get("count", 2) >= 2 for level in c.get("distribution", []))
        ]
        if measures and names and profile["row_count"] >= (4 if binary else 6):
            candidates[code] = {"outcome": measures, "group": names}
    if len(groups) >= 2 and profile["row_count"] >= 20:
        candidates["chi_square"] = {
            "categories": [c["name"] for c in groups],
            "condition": "Comprobar frecuencias esperadas",
        }
    suggested = {
        "descriptive": (["global"] if measures else []) + (["frequencies"] if groups else []),
        "pearson": ["correlation_coefficient"],
        "welch_t": ["mean_difference", "difference_interval", "p_value"],
        "welch_anova": ["global_test"],
        "chi_square": ["chi2_statistic"],
    }
    return {
        code: {**roles, "products_by_role": [p for p in suggested[code] if p in CATALOG[code].output_products]}
        for code, roles in candidates.items()
        if code in CATALOG
    }
