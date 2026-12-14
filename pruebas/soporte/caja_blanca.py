"""Ramas adicionales de los módulos de la ampliación. Sin acceso a proveedores."""

import asyncio
import hashlib
import json
from datetime import time
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import httpx
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from openpyxl import Workbook
from pydantic import ValidationError

from app.core import auth
from app.core.config import Settings
from app.models.research_context import ResearchContext
from app.services import (
    analysis_exports,
    chat_exports,
    ingestion,
    ingestion_worker,
    instruments,
    profiling,
    statfiles,
    text_tables,
)
from app.services.formats import DATASETS, check_format
from app.services.research_context import current_context


@pytest.mark.parametrize(
    ("data", "encoding"),
    [
        ("código,valor\n1,2\n".encode("utf-16-be"), "utf-16-be"),
        ("código,valor\n1,2\n".encode("utf-16-le"), "utf-16-le"),
        (b"grupo,a\nA,\x81\n", "latin-1"),
    ],
)
def test_text_encoding_without_bom(tmp_path, data, encoding):
    source = tmp_path / "datos.csv"
    source.write_bytes(data)
    assert text_tables.text_encoding(source) == encoding


def test_delimiter_ignores_incomplete_sample_line(tmp_path):
    source = tmp_path / "datos.csv"
    source.write_text("x|y\n" * 20_000 + "incompleta", encoding="utf-8")
    with source.open(encoding="utf-8") as handle:
        assert text_tables.csv_delimiter(handle) == "|"


@pytest.mark.parametrize(
    ("name", "expected", "message"),
    [
        ("encuesta.SAV", "sav", None),
        ("encuesta.DTA", "dta", None),
        ("encuesta.zsav", None, "SPSS como SAV"),
        ("encuesta.por", None, "SPSS como SAV"),
        ("encuesta.arff", None, "Stata (DTA)"),
    ],
)
def test_statistical_dispatch(name, expected, message):
    if expected:
        assert check_format(name, DATASETS) == expected
    else:
        with pytest.raises(HTTPException) as error:
            check_format(name, DATASETS)
        assert error.value.status_code == 422 and message in error.value.detail


def test_statistical_values_and_damaged_read(tmp_path):
    assert statfiles.plain(float("inf"), True) is None
    assert statfiles.plain("a", True) == ".a"
    assert statfiles.plain("a", False) == "a"
    assert statfiles.plain(time(7, 20), False) == "07:20:00"
    damaged = tmp_path / "datos.dta"
    damaged.write_bytes(b"VARIANTE NO VALIDA")
    with pytest.raises(HTTPException, match="Stata") as error:
        statfiles.read(damaged, "dta", metadataonly=True)
    assert error.value.status_code == 422


def test_ingestion_states_and_progress(tmp_path):
    active = {"id": "archivo", "metadata": {"ingestion": {"status": "pendiente", "updated_at": None}}}
    assert ingestion.visible(active, {"archivo": object()}) is active
    assert ingestion.status({"id": "otro"}, {}) is None
    assert ingestion.visible(active, {})["metadata"]["ingestion"]["stale"] is True
    assert active["metadata"]["ingestion"]["status"] == "pendiente"
    progress = tmp_path / "progress.json"
    assert ingestion_worker.read_progress(tmp_path) is None
    progress.write_text("dañado", encoding="utf-8")
    assert ingestion_worker.read_progress(tmp_path) is None
    update = ingestion_worker.Progress(progress)
    update(2.5)
    assert ingestion_worker.read_progress(tmp_path) == 1.0


def test_ingestion_worker_reports_limit_error(tmp_path):
    source = tmp_path / "datos.csv"
    source.write_bytes(b"grupo,valor\nA,1\nB,2\n")
    with pytest.raises(HTTPException, match="demasiadas filas") as error:
        ingestion_worker.inspect_in_child(source.name, source, Settings(_env_file=None, max_rows=1), tmp_path)
    assert error.value.status_code == 422


@pytest.mark.parametrize(("value", "expected"), [(True, None), (float("nan"), None), ("-1.5", -1.5), ("x", None)])
def test_profile_numeric_conversion(value, expected):
    assert profiling.numeric(value) == expected


def test_profile_empty_and_duplicate_groups():
    profile = profiling.table_profile(
        ["codigo", "muestra", "vacia"], [["A", 10, None], ["A", 10, None], ["B", 20, None]],
        Settings(_env_file=None),
    )
    assert profile["duplicate_rows"] == 1
    assert profile["missing_count"] == 3
    assert profile["columns"][2]["name"] == "vacia"


def test_instrument_dispatch_public_error(monkeypatch):
    def unexpected_error(*args):
        raise RuntimeError("fallo local del extractor")

    monkeypatch.setattr(instruments, "extract_pdf", unexpected_error)
    with pytest.raises(HTTPException) as failure:
        instruments.extract_instrument("pdf", b"%PDF-1.7", Settings(_env_file=None))
    assert failure.value.status_code == 422 and "interpretar el PDF" in failure.value.detail


def test_instrument_workbook_dispatch_reads_labels():
    workbook = Workbook()
    workbook.active.title = "Instrumento"
    workbook.active.append(["Código", "Pregunta"])
    workbook.active.append(["A1", "¿El indicador es claro?"])
    with BytesIO() as source:
        workbook.save(source)
        result = instruments.extract_instrument("xlsx", source.getvalue(), Settings(_env_file=None))
    assert result["sheets"] == ["Instrumento"]
    assert "¿El indicador es claro?" in str(result)


@pytest.mark.parametrize(("revision", "expected"), [(None, None), (2, 2), (True, 422)])
def test_context_normalizes_valid_and_invalid_saved_documents(revision, expected):
    class Store:
        async def rows(self, table, filters, *, limit):
            assert (table, filters, limit) == ("research_contexts", {"project_id": "local"}, 1)
            return [] if revision is None else [{"document": {"research_title": "Efectos"}, "revision": revision}]

    store = Store()
    assert asyncio.run(current_context(store, {"id": "local", "project_type": "general"})) is None
    pending = current_context(store, {"id": "local", "project_type": "thesis"})
    if expected == 422:
        with pytest.raises(HTTPException) as error:
            asyncio.run(pending)
        assert error.value.status_code == expected
    else:
        result = asyncio.run(pending)
        if expected is None:
            assert result is None
        else:
            assert result["document"]["research_title"] == "Efectos" and result["revision"] == expected


def test_context_version_is_strict():
    for version in (True, "1"):
        with pytest.raises(ValidationError):
            ResearchContext(schema_version=version)


def test_export_rounding_escaping_and_zip():
    manifest = {
        "datos": [{"archivo": "datos.csv", "hoja": None}],
        "variables": ["a"], "filtros": [], "metodo": "Prueba local",
        "n_usado": 2, "n_excluido": 0, "exclusiones": [], "limitaciones": ["a|b"],
        "tablas": [{"titulo": "#", "columnas": ["p", "grupo", "valor"], "filas": [[0.00001, True, None], [0.012345, False, 1.0]]}],
        "graficos": [],
    }
    result = {"manifest": manifest, "title": "Local", "analysis_type": "otro", "created_at": "2026-12-09"}
    with ZipFile(BytesIO(chat_exports.build_zip(result, "local", []))) as archive:
        assert set(archive.namelist()) == {"resumen.md", "tablas/01_resultado.csv"}
        markdown = archive.read("resumen.md").decode()
        assert "| < 0.001 | Sí | — |" in markdown
        assert "| 0.0123 | No | 1 |" in markdown
        assert r"a\|b" in markdown
        assert "0.012345" in archive.read("tablas/01_resultado.csv").decode("utf-8-sig")


def test_export_historical_resources_keep_hashes_and_full_precision():
    table = {"title": "Medidas", "columns": ["p", "grupo"], "rows": [
        {"p": 0.00001, "grupo": "A|B"}, {"p": None, "grupo": "=dato"},
    ]}
    item = {
        "title": "Cálculo local", "status": "completado", "scope": {}, "interpretation": "Prueba.",
        "error": None, "sample": {}, "assumptions": [], "warnings": [], "tables": [table], "charts": [],
        "method": "prueba",
    }
    result = {
        "title": "Resultados", "run_id": "local", "created_at": "2026-12-09", "status": "completado",
        "summary": "Prueba local.", "components": [item], "files": [], "dependencies": {},
        "specification": {}, "plan_snapshot": {},
    }
    resources = analysis_exports.build_exports(result, {})
    with ZipFile(BytesIO(resources["resultados_analisis.zip"][0])) as archive:
        manifest = json.loads(archive.read("manifiesto.json"))
        csv_data = archive.read("tablas/componente_1_tabla_1.csv")
        csv_entry = next(entry for entry in manifest["resources"] if entry["name"].endswith(".csv"))
        assert csv_entry["sha256"] == hashlib.sha256(csv_data).hexdigest()
        assert "1e-05" in csv_data.decode("utf-8-sig")
        assert "'=dato" in csv_data.decode("utf-8-sig")
        summary = archive.read("resumen.md").decode()
        assert "< 0.001" in summary and r"A\|B" in summary and "No disponible" in summary


@pytest.mark.parametrize(("mode", "status"), [("sin sesión", 401), ("sin configuración", 503), ("red", 503), ("sesión", None)])
def test_auth_dependency_releases_store(monkeypatch, mode, status):
    events = []

    class Store:
        def __init__(self, settings, token):
            events.append("creado")

        async def user(self):
            if mode == "red":
                raise httpx.ConnectError("doble local")
            return {"id": "cuenta-sintética"}

        async def close(self):
            events.append("cerrado")

    monkeypatch.setattr(auth, "SupabaseStore", Store)
    settings = Settings(_env_file=None, supabase_url="https://example.invalid", supabase_publishable_key="publica-ficticia")
    if mode == "sin configuración":
        settings.supabase_url = ""
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=settings)))
    credentials = None if mode == "sin sesión" else HTTPAuthorizationCredentials(scheme="Bearer", credentials="ficticia")

    async def verify():
        session = auth.authenticated(request, credentials)
        if status:
            with pytest.raises(HTTPException) as error:
                await anext(session)
            assert error.value.status_code == status
        else:
            assert (await anext(session)).user_id == "cuenta-sintética"
            await session.aclose()

    asyncio.run(verify())
    assert events == ([] if mode in {"sin sesión", "sin configuración"} else ["creado", "cerrado"])


@pytest.mark.parametrize("origin", ["https://persona:clave@example.invalid", "https://example.invalid?q=1", "https://example.invalid#x"])
def test_settings_rejects_origin_credentials_query_and_fragment(origin):
    with pytest.raises(ValidationError, match="orígenes HTTP"):
        Settings(_env_file=None, allowed_origins=origin)


def test_settings_from_process(monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", " http://127.0.0.1:5184, , https://example.invalid ")
    monkeypatch.setenv("MAX_ROWS", "300")
    settings = Settings(_env_file=None)
    assert settings.origins == ["http://127.0.0.1:5184", "https://example.invalid"]
    assert settings.max_rows == 300
