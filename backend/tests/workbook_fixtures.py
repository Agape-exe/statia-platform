"""Libros de Excel sintéticos y pequeños, generados por código (sin datos reales)."""

import io
import random

from openpyxl import Workbook


def save(book):
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def sheet(book, title, rows, first=False):
    tab = book.active if first else book.create_sheet(title)
    tab.title = title
    for row in rows:
        tab.append(list(row))
    return tab


def independent():
    """(a) Hojas sin relación: inventario y clima."""
    rnd = random.Random(1)
    book = Workbook()
    sheet(
        book,
        "Inventario",
        [("producto", "categoria", "stock")]
        + [(f"P{i:03d}", rnd.choice(["A", "B", "C"]), rnd.randint(0, 90)) for i in range(40)],
        first=True,
    )
    sheet(
        book,
        "Clima",
        [("fecha_registro", "temperatura", "lluvia_mm")]
        + [(f"dia {i}", round(15 + rnd.random() * 10, 2), round(rnd.random() * 30, 1)) for i in range(30)],
    )
    return save(book)


def stackable(rows_per_sheet=30):
    """(b) Misma encuesta en tres años: columnas y tipos idénticos."""
    rnd = random.Random(2)
    book = Workbook()
    for index, year in enumerate((2021, 2022, 2023)):
        sheet(
            book,
            str(year),
            [("edad", "sexo", "satisfaccion_total")]
            + [
                (rnd.randint(18, 70), rnd.choice(["F", "M"]), round(40 + rnd.random() * 50 + index * 3, 2))
                for _ in range(rows_per_sheet)
            ],
            first=index == 0,
        )
    return save(book)


def relational(patients=40, visits=3, rnd_seed=3):
    """(c) Pacientes (1) y Mediciones (N) por id_paciente."""
    rnd = random.Random(rnd_seed)
    book = Workbook()
    sheet(
        book,
        "Pacientes",
        [("id_paciente", "sexo", "edad")]
        + [(f"PA{i:03d}", rnd.choice(["F", "M"]), rnd.randint(20, 80)) for i in range(patients)],
        first=True,
    )
    sheet(
        book,
        "Mediciones",
        [("id_paciente", "visita", "presion_sistolica")]
        + [
            (f"PA{i:03d}", v + 1, round(110 + rnd.random() * 30 + (6 if i % 2 else 0), 1))
            for i in range(patients)
            for v in range(visits)
        ],
    )
    return save(book)


def paired(n=30):
    """(d) Pre y Post con las mismas columnas e identificadores."""
    rnd = random.Random(4)
    book = Workbook()
    base = [round(50 + rnd.random() * 20, 2) for _ in range(n)]
    sheet(book, "Pre", [("id", "puntaje")] + [(i + 1, base[i]) for i in range(n)], first=True)
    sheet(book, "Post", [("id", "puntaje")] + [(i + 1, round(base[i] + 2 + rnd.random() * 4, 2)) for i in range(n)])
    return save(book)


def sections_pre_post(n=23):
    """(j) Dos secciones con pretest y postest: 4 hojas, mismas columnas por tipo de hoja.

    Réplica estructural sintética de un libro de notas real: nombre (ficticio), tres cuadernos, una
    columna vacía y promedios; las hojas Pretest incluyen además el promedio posterior y la ganancia.
    """
    rnd = random.Random(9)
    book = Workbook()
    first = True
    for section in ("2°A", "2°B"):
        names = [f"Estudiante {section} {i:02d}" for i in range(n)]
        pre = [[rnd.randint(13, 19) for _ in range(3)] for _ in range(n)]
        post = [[min(20, v + rnd.randint(-1, 3)) for v in row] for row in pre]
        rows = []
        for name, a, b in zip(names, pre, post):
            before, after = sum(a) / 3, sum(b) / 3
            rows.append((name, *a, None, before, after, after - before))
        sheet(
            book,
            f"{section} Pretest",
            [
                (
                    "NOMBRES Y APELLIDOS",
                    "CUADERNO 1",
                    "CUADERNO 2",
                    "CUADERNO 3",
                    None,
                    "Promedio Pretest",
                    "Promedio Posttest",
                    "Ganancia",
                )
            ]
            + rows,
            first=first,
        )
        first = False
        sheet(
            book,
            f"{section} Postest",
            [("NOMBRES Y APELLIDOS", "CUADERNO 1", "CUADERNO 2", "CUADERNO 3", None, "Promedio")]
            + [(name, *b, None, sum(b) / 3) for name, b in zip(names, post)],
        )
    return save(book)


def with_dictionary():
    """(e) Datos más un diccionario de variables y unas instrucciones."""
    rnd = random.Random(5)
    book = Workbook()
    sheet(
        book,
        "Datos",
        [("id_participante", "edad", "ingreso_mensual", "region")]
        + [
            (i + 1, rnd.randint(18, 65), round(800 + rnd.random() * 2000, 2), rnd.choice(["Norte", "Sur"]))
            for i in range(40)
        ],
        first=True,
    )
    sheet(
        book,
        "Diccionario",
        [
            ("variable", "descripcion", "unidad"),
            ("id_participante", "Código del participante", ""),
            ("edad", "Edad cumplida", "años"),
            ("ingreso_mensual", "Ingreso del hogar", "soles"),
            ("region", "Región de residencia", ""),
        ],
    )
    sheet(
        book,
        "Instrucciones",
        [("Este libro contiene la encuesta de hogares.",), ("Las cifras se recogieron en 2024.",)],
    )
    return save(book)


def messy():
    """(f) Título sobre la tabla, encabezado vacío y repetido, combinada y fila de totales."""
    rnd = random.Random(6)
    book = Workbook()
    tab = book.active
    tab.title = "Ventas"
    tab.append(["Reporte de ventas 2024", None, None, None, None])
    tab.append([None, None, None, None, None])
    tab.append(["tienda", "mes", None, "monto", "monto"])
    values = []
    for i in range(24):
        monto = round(100 + rnd.random() * 900, 2)
        values.append(monto)
        tab.append([rnd.choice(["Lima", "Cusco"]), (i % 12) + 1, rnd.randint(1, 5), monto, round(monto * 1.18, 2)])
    tab.append(["Total", None, None, round(sum(values), 2), None])
    tab.append(["Nota: montos en soles, fuente interna del área comercial.", None, None, None, None])
    tab.merge_cells("A1:E1")
    return save(book)


def low_match():
    """(g) Clave con duplicados en el lado «uno» y baja coincidencia."""
    book = Workbook()
    sheet(
        book,
        "Clientes",
        [("codigo", "segmento")] + [(f"C{i}", "A" if i % 2 else "B") for i in range(20)] + [("C1", "A")],
        first=True,
    )
    sheet(
        book,
        "Compras",
        [("codigo", "importe")] + [(f"X{i}", 10 + i) for i in range(30)] + [(f"C{i}", 20 + i) for i in range(5)],
    )
    return save(book)


def many_to_many():
    """(h) Claves repetidas en ambos lados: la unión multiplicaría filas."""
    book = Workbook()
    sheet(book, "Cursos", [("id_grupo", "curso")] + [(f"G{i % 4}", f"Curso {i}") for i in range(40)], first=True)
    sheet(book, "Alumnos", [("id_grupo", "nota")] + [(f"G{i % 4}", 10 + (i % 10)) for i in range(60)])
    return save(book)


def single_sheet():
    """(i) Libro de una sola hoja, igual que el comportamiento actual."""
    book = Workbook()
    sheet(book, "Hoja1", [("x", "grupo")] + [(i * 1.5, "a" if i % 2 else "b") for i in range(25)], first=True)
    return save(book)


def relational_large(rows=20000):
    """Libro en el límite vigente: 20 000 mediciones y 4000 pacientes."""
    rnd = random.Random(7)
    patients = rows // 5
    book = Workbook(write_only=True)
    first = book.create_sheet("Pacientes")
    first.append(["id_paciente", "sexo", "edad", "peso_kg"])
    for i in range(patients):
        first.append([f"PA{i:05d}", rnd.choice(["F", "M"]), rnd.randint(20, 80), round(50 + rnd.random() * 40, 1)])
    second = book.create_sheet("Mediciones")
    second.append(["id_paciente", "visita", "presion_sistolica", "glucosa", "colesterol"])
    for i in range(rows):
        second.append(
            [
                f"PA{i // 5:05d}",
                i % 5 + 1,
                round(100 + rnd.random() * 50, 1),
                round(70 + rnd.random() * 60, 1),
                round(150 + rnd.random() * 100, 1),
            ]
        )
    return save(book)


def stackable_large(rows=20000, sheets=2):
    rnd = random.Random(8)
    book = Workbook(write_only=True)
    per = rows // sheets
    for s in range(sheets):
        tab = book.create_sheet(f"Anio{2020 + s}")
        tab.append(["edad", "sexo", "puntaje_total", "ingreso_mensual"])
        for _ in range(per):
            tab.append(
                [
                    rnd.randint(18, 70),
                    rnd.choice(["F", "M"]),
                    round(rnd.random() * 100, 2),
                    round(800 + rnd.random() * 3000, 2),
                ]
            )
    return save(book)
