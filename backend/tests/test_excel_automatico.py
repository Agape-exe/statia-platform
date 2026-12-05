"""Hoja principal automática, hojas de texto auxiliares y correcciones del libro por chat."""

from uuid import uuid4

import workbook_fixtures as wf
from openpyxl import Workbook
from test_chat_api import new, reply, turn
from test_session6 import local as local
from test_session6 import upload

from app.core.config import Settings
from app.services.profiling import inspect_file
from app.services.workbook import principal_sheet

SETTINGS = Settings(_env_file=None)


def data_and_citation():
    book = Workbook()
    wf.sheet(
        book,
        "Datos",
        [("id", "edad", "grupo")] + [(i, 20 + i % 30, "AB"[i % 2]) for i in range(30)],
        first=True,
    )
    wf.sheet(
        book,
        "Cita",
        [("Si usa estos datos, cite: Autoría (2024). Encuesta de ejemplo.",)],
    )
    return wf.save(book)


def last_message(client, path):
    return client.get(path).json()["messages"][-1]["content"]


def test_single_data_sheet_is_selected_and_text_sheet_is_auxiliary():
    meta = inspect_file("libro.xlsx", data_and_citation(), "dataset", SETTINGS)
    assert meta["selected_sheet"] == "Datos" and not meta["needs_sheet_selection"]
    citation = next(e for e in meta["sheet_profiles"] if e["sheet"] == "Cita")
    assert citation["role"] == "auxiliar" and "texto" in citation["role_reason"]
    assert citation["warnings"] == []


def test_several_data_sheets_choose_most_records_then_book_order():
    relational = inspect_file("r.xlsx", wf.relational(), "dataset", SETTINGS)
    assert relational["selected_sheet"] == "Mediciones"
    stacked = inspect_file("s.xlsx", wf.stackable(), "dataset", SETTINGS)
    assert stacked["selected_sheet"] == "2021"
    # Auxiliares e ilegibles no cuentan; sin hojas de datos no hay hoja principal.
    entries = [
        {
            "sheet": "Notas",
            "status": "available",
            "role": "auxiliar",
            "profile": {"row_count": 900},
        },
        {"sheet": "Vacía", "status": "unavailable", "role": "ilegible"},
    ]
    assert principal_sheet(entries) is None


def test_pending_book_is_resolved_on_its_next_turn(local):
    client, store, provider = local
    path = new(client, store)
    turn(client, path, action="instrument_no")
    file = upload(client, path, "libro.xlsx", wf.relational())
    stored = next(f for f in store.data["project_files"] if f["id"] == file["id"])
    for key in ("profile", "layout"):
        stored["metadata"].pop(key, None)
    stored["metadata"].update(selected_sheet=None, needs_sheet_selection=True)
    provider.replies = [reply(response="El libro tiene pacientes y mediciones.")]
    assert turn(client, path, action="files_ready").status_code == 200
    # La hoja interna se fija por compatibilidad, pero el proveedor ve todas las hojas por igual.
    assert stored["metadata"]["selected_sheet"] == "Mediciones" and stored["metadata"]["profile"]
    sent = provider.contexts[0][0]["files"][0]
    assert "selected_sheet" not in sent and sent["data_sheets"] == ["Pacientes", "Mediciones"]


def test_use_sheet_focuses_proposals_without_changing_global_state(local):
    client, store, provider = local
    path = new(client, store)
    turn(client, path, action="instrument_no")
    file = upload(client, path, "libro.xlsx", wf.independent())
    stored = next(f for f in store.data["project_files"] if f["id"] == file["id"])
    before = stored["metadata"]["selected_sheet"]
    provider.replies = [reply(response="Puedo proponerte análisis sobre `temperatura` y `lluvia_mm` en Clima.")] * 2
    assert turn(client, path, content="Usa la hoja Clima como principal.").status_code == 200
    # No cambia ningún estado global: el turno llega al asistente con la hoja enfocada.
    assert stored["metadata"]["selected_sheet"] == before
    assert provider.contexts[-1][0]["focus_sheets"] == [{"file_id": file["id"], "sheet": "Clima"}]
    store.data.setdefault("analysis_runs", []).append({"id": str(uuid4()), "project_id": store.project_id})
    assert turn(client, path, content="enfócate en la hoja Clima").status_code == 200
    assert stored["metadata"]["selected_sheet"] == before and len(provider.contexts) == 2


def test_header_row_corrected_by_text_without_provider(local):
    client, store, provider = local
    path = new(client, store)
    turn(client, path, action="instrument_no")
    book = Workbook()
    wf.sheet(
        book,
        "Ventas",
        [("Reporte de ventas 2024",), (), ("producto", "monto")] + [(f"P{i}", i * 10) for i in range(20)],
        first=True,
    )
    file = upload(client, path, "ventas.xlsx", wf.save(book))
    stored = next(f for f in store.data["project_files"] if f["id"] == file["id"])
    assert stored["metadata"]["layout"]["header_row"] == 3
    assert turn(client, path, content="El encabezado de la hoja Ventas está en la fila 1.").status_code == 200
    assert stored["metadata"]["header_overrides"] == {"Ventas": 1}
    assert "Reporte de ventas 2024" in [c["name"] for c in stored["metadata"]["profile"]["columns"]]
    assert "fila 1" in last_message(client, path) and not provider.contexts
    # Con ejecuciones la hoja principal queda congelada y se explica en una frase.
    store.data.setdefault("analysis_runs", []).append({"id": str(uuid4()), "project_id": store.project_id})
    assert turn(client, path, content="la tabla empieza en la fila 3").status_code == 200
    assert stored["metadata"]["header_overrides"] == {"Ventas": 1}
    assert "congelada" in last_message(client, path)
