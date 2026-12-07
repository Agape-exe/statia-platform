"""Exploración de Datos: cifras conocidas sobre todos los registros, sin IA ni cambios guardados."""

import asyncio
import copy
import io
import statistics
from uuid import uuid4

import pytest
from openpyxl import Workbook
from test_chat_api import new
from test_session6 import local as local
from test_session6 import upload

from app.services import exploration

CSV = (
    "id,edad,grupo,fecha,fijo,nota\n"
    "1,10,A,2024-01-01,x,1.5\n"
    "2,20,A,2024-01-05,x,2.5\n"
    "3,30,B,2024-01-10,x,NA\n"
    "4,40,,2024-01-10,x,4.5\n"
    "5,1000,A,,x,5.5\n"
    "5,1000,A,,x,5.5\n"
).encode()


@pytest.fixture(autouse=True)
def private_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(exploration, "CACHE", tmp_path / "exploraciones")


def url_for(store, file):
    return f"/projects/{store.project_id}/files/{file['id']}/exploration"


def by_name(table):
    return {column["name"]: column for column in table["variables"]}


def check_known_values(body):
    table = body["table"]
    assert (table["rows"], table["columns"], table["cells"]) == (6, 6, 36)
    assert table["missing"] == 4 and table["duplicate_rows"] == 1
    assert table["constant_columns"] == ["fijo"] and table["possible_identifiers"] == ["id"]
    columns = by_name(table)
    ages = [10, 20, 30, 40, 1000, 1000]
    q1, median, q3 = statistics.quantiles(ages, n=4, method="inclusive")
    numbers = columns["edad"]["numeric"]
    assert numbers["mean"] == pytest.approx(statistics.fmean(ages))
    assert numbers["std"] == pytest.approx(statistics.stdev(ages))
    assert (numbers["q1"], numbers["median"], numbers["q3"]) == pytest.approx((q1, median, q3))
    assert (numbers["min"], numbers["max"], numbers["outliers"]) == (10, 1000, 0)
    assert sum(item["count"] for item in columns["edad"]["histogram"]) == 6
    # «NA» en una columna numérica cuenta como nulo y no entra en las cifras.
    assert (columns["nota"]["present"], columns["nota"]["missing"]) == (5, 1)
    assert columns["nota"]["numeric"]["mean"] == pytest.approx(3.9)
    assert columns["grupo"]["missing"] == 1 and columns["grupo"]["distinct"] == 2
    assert columns["grupo"]["categories"] == [
        {"value": "A", "count": 4},
        {"value": "B", "count": 1},
    ]
    assert columns["fecha"]["type"] == "fecha o periodo"
    assert columns["fecha"]["range"] == {"first": "2024-01-01", "last": "2024-01-10"}
    assert columns["fecha"]["histogram"][-1] == {
        "from": "2024-01-10",
        "to": "2024-01-10",
        "count": 2,
    }
    assert columns["id"]["type"] == "identificador" and "numeric" not in columns["id"]


def test_known_values_permissions_and_no_ai(local):
    client, store, provider = local
    file = upload(client, new(client, store), "datos.csv", CSV)
    url = url_for(store, file)
    snapshot, calls = copy.deepcopy(store.data), len(provider.contexts)
    response = client.get(url)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    check_known_values(response.json())
    assert client.get(url).json() == response.json()  # Segunda lectura desde la caché local.
    assert store.data == snapshot and len(provider.contexts) == calls
    assert client.get(url, params={"sheet": "otra"}).status_code == 422
    # La caché nunca evita la autorización.
    assert client.get(url.replace(store.project_id, str(uuid4()))).status_code == 404
    store.data["projects"][0]["user_id"] = str(uuid4())
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("old_profile", [False, True])
def test_historical_file_is_explored_from_its_original(local, old_profile):
    client, store, _ = local
    file = upload(client, new(client, store), "datos.csv", CSV)
    record = next(f for f in store.data["project_files"] if f["id"] == file["id"])
    for field in ("derived", "ingestion", "content_sha256"):
        record["metadata"].pop(field, None)
    if old_profile:
        record["metadata"]["profile"] = {
            "row_count": 6,
            "column_count": 6,
            "columns": [],
        }
    snapshot = copy.deepcopy(store.data)
    response = client.get(url_for(store, file))
    assert response.status_code == 200, response.text
    check_known_values(response.json())
    assert store.data == snapshot


def test_each_sheet_is_explored_and_auxiliary_sheets_are_listed(local):
    client, store, _ = local
    book = Workbook()
    first = book.active
    first.title = "Pretest"
    second, notes = book.create_sheet("Postest"), book.create_sheet("Diccionario")
    for sheet, shift in ((first, 0), (second, 100)):
        sheet.append(["puntos", "sede"])
        for i in range(30):
            sheet.append([i + shift + 0.5 if i else None, "Norte" if i % 3 else "Sur"])
    for row in (["variable", "descripcion"], ["puntos", "Total"], ["sede", "Lugar"]):
        notes.append(row)
    stream = io.BytesIO()
    book.save(stream)
    url = url_for(store, upload(client, new(client, store), "libro.xlsx", stream.getvalue()))
    body = client.get(url).json()
    assert body["sheet"] == "Pretest"
    assert [(s["sheet"], s["role"]) for s in body["sheets"]] == [
        ("Pretest", "datos"),
        ("Postest", "datos"),
        ("Diccionario", "auxiliar"),
    ]
    other = client.get(url, params={"sheet": "Postest"}).json()
    assert by_name(body["table"])["puntos"]["numeric"]["mean"] == pytest.approx(15.5)
    assert by_name(other["table"])["puntos"]["numeric"]["mean"] == pytest.approx(115.5)
    assert by_name(other["table"])["puntos"]["missing"] == 1
    assert by_name(other["table"])["sede"]["categories"][0] == {
        "value": "Norte",
        "count": 20,
    }
    assert client.get(url, params={"sheet": "No existe"}).status_code == 422


def test_processing_dataset_and_instrument_are_rejected(local):
    client, store, _ = local
    file = upload(client, new(client, store), "datos.csv", CSV)
    record = next(f for f in store.data["project_files"] if f["id"] == file["id"])
    record["metadata"]["ingestion"]["status"] = "fallido"
    assert client.get(url_for(store, file)).status_code == 409
    asyncio.run(store.update("project_files", {"id": file["id"]}, {"file_role": "instrument"}))
    assert client.get(url_for(store, file)).status_code == 422


def test_quantities_keep_precision_and_outliers_are_counted():
    pairs = [(1234567.25, 1), (1234568.25, 2), (1234569.25, 1), (9999999.0, 1)]
    details = exploration.numeric_details(pairs, 5)
    assert details["median"] == 1234568.25 and details["outliers"] == 1
    assert exploration.numeric_details([(3.0, 1)], 1)["std"] is None
    assert exploration.histogram([(3.0, 4)], 4, True) is None
