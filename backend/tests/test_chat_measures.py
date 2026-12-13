"""El texto debe nombrar cada cifra como la medida que es, sin rechazar redacciones correctas."""

import pytest

from app.services.chat_measures import mislabeled


def manifest(*tables, variables=("ingreso", "edad")):
    keys = ("titulo", "columnas", "filas")
    return {"variables": list(variables), "tablas": [dict(zip(keys, table)) for table in tables]}


HEADS = ["Variable", "n", "Ausentes", "Media", "Desviación estándar", "Mínimo", "Q1", "Mediana", "Q3", "Máximo"]
SUMMARY = (
    "Resumen numérico",
    HEADS,
    [["ingreso", 52, 3, 1840.5, 610.2, 400, 1300, 1500, 2300, 5200], ["edad", 55, 0, 34.2, 9.8, 18, 27, 33, 41, 70]],
)
MEASURES = (
    "Comparación",
    ["Medida", "Valor"],
    [["Diferencia de medias (F − M)", 12.5], ["Mediana de F", 48], ["Media de F", 51.3], ["p", 0.02], ["n", 48]],
)
COUNTRIES = ("Ingreso medio por país", ["País", "Ingreso"], [["Perú", 2100], ["Chile", 3200], ["Cuba", 900]])
MEDIANS = ("Medianas por país", ["País", "Mediana"], [["Perú", 2000], ["Chile", 3100], ["Cuba", 800]])
LEVELS = ("Ansiedad", ["Nivel", "Mediana"], [["Baja", 11], ["Media", 22], ["Alta", 33]])
ALL = [manifest(SUMMARY, MEASURES, COUNTRIES, MEDIANS)]

WRONG = [
    ("La media de ingreso es 1500.", "1500 no es la media, sino la mediana"),
    ("El ingreso promedio fue de 1 500 soles.", "la mediana"),
    ("**Media:** 1500", "la mediana"),
    ("- Media: 1500\n- Mediana: 1500", "no es la media"),
    ("La mediana del ingreso fue 1840,5.", "la media"),
    ("En promedio, las personas ganan 1,500 soles.", "la mediana"),
    ("La media (1500) resume el ingreso.", "la mediana"),
    ("Ganan 1500 soles de media.", "la mediana"),
    ("El valor central es 1500 (media).", "la mediana"),
    ("El mínimo es 5200 y el máximo 400.", "no es el mínimo, sino el máximo"),
    ("La media y la mediana son 1500 y 1840.5, respectivamente.", "1500 no es la media"),
    ("La edad va de un mínimo de 27 a un máximo de 70.", "el primer cuartil"),
    ("La desviación estándar es 34.2.", "la media"),
    ("La media (DE) fue 34.2 y el tercer cuartil 33.", "33 no es el tercer cuartil"),
    ("La media de los 52 casos es 1500.", "la mediana"),
    ("La media del grupo F es 48.", "la mediana"),
    ("Las medias son 3200, 2000 y 900.", "2000 no es la media"),
    ("El percentil 25 de la edad es 33.", "no es el primer cuartil"),
]
RIGHT = [
    "La media de ingreso es 1840.5 y la mediana, 1500.",
    "La mediana (1500) es menor que la media (1840.5).",
    "La media es mayor que la mediana (1840.5 frente a 1500).",
    "La media y la mediana son 1840.5 y 1500.",
    "Ganan 1840.5 soles de media y 1500 de mediana.",
    "En promedio ganan 1 840,5 soles; la mitad gana menos de 1500.",
    "La media de los 52 casos es 1840.5 (DE = 610.2).",
    "La edad va de un mínimo de 18 a un máximo de 70, con una media de 34.2 ± 9.8.",
    "Media ± DE: 34.2 ± 9.8.",
    "La media redondeada es 34 y la mediana 33.",
    # Máximo entre grupos: Chile tiene la mayor media.
    "El máximo entre los países fue 3200, en Chile, y el mínimo 900, en Cuba.",
    "La diferencia de medias fue 12.5 (p = 0.02).",
    "La diferencia entre la media y la mediana de la edad es pequeña: 34.2 y 33.",
    "El IC 95 % de la media va de 18 a 70.",
    "La escala va de 18 a 70, con 70 como máximo posible.",
    "El puntaje máximo posible es 41.",
    "La clase media tiene 33 casos.",
    "Hay como mínimo 33 personas.",
    "La media fue similar en los 33 grupos.",
    "El primer cuartil es 27 y el percentil 75 es 41.",
    "La media supera 33.",
    # Cifras que no constan con ningún nombre: las rechaza la otra comprobación.
    "La media es 777.",
]


@pytest.mark.parametrize(("text", "reason"), WRONG)
def test_a_figure_with_the_wrong_name_is_rejected(text, reason):
    assert reason in "; ".join(mislabeled(text, ALL, []))


@pytest.mark.parametrize("text", RIGHT)
def test_correct_wording_is_accepted(text):
    assert mislabeled(text, ALL, []) == []


def test_unknown_labels_variables_levels_and_statements_are_respected():
    # Un rótulo sin medida reconocible no contradice nada.
    assert not mislabeled("La media es 45.", [manifest(("R", ["País", "Ingreso"], [["Perú", 45]]))], [])
    # La variable se llama «promedio_final»: 14 es su mediana y 12 su media.
    grades = manifest(
        ("R", ["Medida", "promedio_final"], [["Mediana", 14], ["Media", 12]]), variables=["promedio_final"]
    )
    assert not mislabeled("La mediana de promedio_final es 14 y su media es 12.", [grades], [])
    assert mislabeled("La media de promedio_final es 14.", [grades], [])
    # «Media» como nivel de una escala no es un promedio.
    assert not mislabeled("En ansiedad media es 22.", [manifest(LEVELS)], [])
    assert mislabeled("El promedio es 22.", [manifest(LEVELS)], [])
    # «Tiempo (min)» son minutos.
    minutes = manifest(("Medias", ["Grupo", "Tiempo (min)"], [["A", 45], ["B", 50]]))
    assert not mislabeled("La media de A es 45.", [minutes], [])
    # Columnas de pandas.describe().
    described = manifest(("Resumen", ["Fila", "edad"], [["mean", 12], ["50%", 14], ["min", 2], ["max", 20]]))
    assert not mislabeled("Media 12, mediana 14, mínimo 2 y máximo 20.", [described], [])
    assert mislabeled("La media es 14.", [described], [])
    # Lo que afirma la persona se puede repetir.
    assert not mislabeled("Dices que la media es 1500.", ALL, ["Mi asesor dice que la media es 1500, ¿es cierto?"])


GROUPS = manifest(
    (
        "Grupos",
        ["sexo", *HEADS[1:]],
        [["F", 30, 1, 62.1, 4.5, 52, 58, 61, 66, 73], ["M", 28, 0, 71.4, 5.1, 60, 68, 72, 75, 84]],
    ),
    (
        "Comparación",
        ["Medida", "Valor"],
        [
            ["Diferencia de medias (F − M)", -9.3],
            ["IC 95 % inferior", -11.9],
            ["IC 95 % superior", -6.7],
            ["p", 0.0001],
        ],
    ),
    ("Gasto por mes", ["Mes", "Gasto total"], [["Enero", 1200], ["Febrero", 900], ["Marzo", 1500]]),
    variables=("peso", "sexo"),
)
LEVEL_COUNTS = (
    "Satisfacción",
    ["Satisfacción", "Frecuencia", "Porcentaje válido"],
    [["Baja", 12, 20], ["Media", 30, 50], ["Alta", 18, 30]],
)
# La misma prosa con una variable cuyo nivel se llama «Media».
BOTH = [GROUPS, {**GROUPS, "tablas": [*GROUPS["tablas"], manifest(LEVEL_COUNTS)["tablas"][0]]}]
PROSE = [
    "Las mujeres pesan en promedio 62.1 kg y los hombres 71.4 kg.",
    "Las mujeres pesan 62.1 kg en promedio, frente a 71.4 kg de los hombres.",
    "El peso medio fue de 62,1 kg en mujeres (mediana: 61) y 71,4 kg en hombres (mediana: 72).",
    "Las medias fueron 62.1 y 71.4 kg, con medianas de 61 y 72.",
    "La mediana de los hombres (72) supera a la de las mujeres (61).",
    "En los hombres la media fue 71.4 (DE 5.1; mediana 72; rango 60–84).",
    "En las mujeres, la media fue 62.1 (DE 4.5), y el rango va de 52 a 73.",
    "El peso mínimo fue 52 kg y el máximo 84 kg.",
    "El menor peso medio es 62.1 y el mayor, 71.4.",
    "La mitad central va de 58 a 66 en mujeres.",
    "Los hombres pesan en promedio 9.3 kg más, con un IC del 95 % de 6.7 a 11.9.",
    "La media de los hombres es 71.4 kg, 9.3 kg más que la de las mujeres.",
    "El gasto máximo fue en marzo, con 1500, y el mínimo en febrero, con 900.",
    "El gasto máximo fue 1500 y el mínimo 900.",
    "Con una satisfacción media hay 30 personas (50 %).",
    "La mediana y los cuartiles: 61 (58 a 66).",
    "La media, 62.1 kg, y la mediana, 61 kg, son parecidas.",
    "La media es 62.1 kg; su mediana, 61 kg.",
    "Media de 62.1 (mediana de 61).",
    "El peso tuvo una media de 62.1, una desviación estándar de 4.5, un mínimo de 52 y un máximo de 73.",
    "Mínimo, mediana y máximo: 52, 61 y 73.",
    "Mínimo–máximo: 52–73; media: 62.1.",
    "Los valores mínimo y máximo fueron 52 y 73.",
    "La mediana en mujeres es 61 y en hombres 72.",
    "Q1 = 58, mediana = 61, Q3 = 66.",
    "La media de 62.1 kg está cerca de la mediana de 61 kg.",
    "La mediana está por debajo de la media: 61 frente a 62.1.",
    "La media y la desviación estándar fueron 62.1 y 4.5 en mujeres, y 71.4 y 5.1 en hombres.",
    "El valor máximo entre mujeres, 73, está por debajo del tercer cuartil masculino, 75.",
    "De media, los hombres pesan 71.4.",
    "Con 30 mujeres de media edad.",
    "La media de peso (n = 30) es 62.1.",
    "La distancia entre media y mediana es pequeña (62.1 y 61).",
    "El promedio subió de 62.1 a 71.4.",
    "Hay 12 personas con satisfacción baja, 30 con media y 18 con alta.",
    "El máximo de la media por sexo es 71.4.",
    "El mayor promedio es 71.4 y el menor 62.1.",
]
SWAPPED = [
    "Las mujeres pesan en promedio 61 kg y los hombres 72 kg.",
    "Las medias fueron 61 y 72 kg.",
    "La media fue de 61 kg en mujeres (mediana: 62.1).",
    "El peso medio fue de 61 kg.",
    "Las mujeres tienen una media de 61 y los hombres una media de 72.",
    "En mujeres la media fue 61 (DE 4.5).",
    "La media del peso de los hombres es aproximadamente 72 kg.",
    "Las mujeres pesan 61 kg en promedio.",
    "La media de hombres es 72, 10 más.",
    "La mediana es de 71.4 kg.",
]
# Redacciones que no se detectan: se documentan para no darlas por cubiertas.
NOT_COVERED = [
    # 75 es el mayor tercer cuartil entre los grupos: podría ser un máximo legítimo de la comparación.
    "El peso máximo es 75 kg.",
    "Las mujeres registran un promedio menor: 61 kg.",
    "La media de mujeres es 62.1 y la de hombres 72.",
]


@pytest.mark.parametrize("found", BOTH, ids=["sin_niveles", "con_nivel_media"])
def test_usual_prose(found):
    assert {text: mislabeled(text, [found], []) for text in PROSE} == {text: [] for text in PROSE}
    assert [text for text in SWAPPED if not mislabeled(text, [found], [])] == []
    assert [text for text in NOT_COVERED if mislabeled(text, [found], [])] == []
