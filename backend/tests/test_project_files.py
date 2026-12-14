"""Vaciado de Storage antes de eliminar un proyecto o una conversación, con un doble HTTP; sin servicios remotos."""

import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.auth import Identity, authenticated
from app.core.config import Settings
from app.main import create_app
from app.services.project_files import INCOMPLETE, INCOMPLETE_CONVERSATION
from app.services.supabase import SupabaseStore

PAGE = 2  # El doble recorta las páginas para exigir la paginación.


class FakeSupabase:
    def __init__(self):
        self.user_id, self.project_id = str(uuid4()), str(uuid4())
        self.projects = [{"id": self.project_id, "user_id": self.user_id}]
        self.project_files = []
        self.conversations, self.analysis_runs = [], []
        self.objects = {"project-files": set(), "analysis-results": set()}
        self.stuck = set()  # Storage responde 200 y los omite, como cuando RLS no permite borrarlos.
        self.delete_status = None
        self.deletes = 0

    def __call__(self, request):
        path = request.url.path
        if path.startswith("/rest/v1/"):
            filters = {k: v.removeprefix("eq.") for k, v in request.url.params.items() if v.startswith("eq.")}
            name = path.rsplit("/", 1)[1]
            matches = [r for r in getattr(self, name) if all(r.get(k) == v for k, v in filters.items())]
            if request.method == "DELETE":
                setattr(self, name, [r for r in getattr(self, name) if r not in matches])
                return httpx.Response(204)
            return httpx.Response(200, json=matches)
        body = json.loads(request.content)
        if path.startswith("/storage/v1/object/list/"):
            return self.list(path.rsplit("/", 1)[1], body)
        assert request.method == "DELETE"
        self.deletes += 1
        if self.delete_status:
            return httpx.Response(self.delete_status, json={"message": "fallo controlado"})
        bucket = path.rsplit("/", 1)[1]
        removed = [p for p in body["prefixes"] if p in self.objects[bucket] and p not in self.stuck]
        self.objects[bucket].difference_update(removed)
        return httpx.Response(200, json=[{"name": p} for p in removed])

    def list(self, bucket, body):
        folder = body["prefix"] + "/"
        entries = {}
        for path in self.objects[bucket]:
            if path.startswith(folder):
                name, _, rest = path.removeprefix(folder).partition("/")
                entries[name] = None if rest else str(uuid4())
        page = sorted(entries.items())[body["offset"] : body["offset"] + min(body["limit"], PAGE)]
        return httpx.Response(200, json=[{"name": name, "id": oid} for name, oid in page])

    def fill(self, project_id=None, user_id=None):
        base = f"{user_id or self.user_id}/{project_id or self.project_id}"
        for index in range(3):
            self.objects["project-files"] |= {
                f"{base}/archivo-{index}/datos.csv",
                f"{base}/archivo-{index}/statia-derivado-0.parquet",
            }
            self.objects["analysis-results"].add(f"{base}/conversacion/analisis-{index}.png")
        self.objects["analysis-results"].add(f"{base}/ejecucion/intento/graficos/barras.png")

    def everything(self):
        return {(bucket, path) for bucket, paths in self.objects.items() for path in paths}


@pytest.fixture
def context():
    fake = FakeSupabase()
    app = create_app(Settings(_env_file=None, supabase_url="http://supabase.test", supabase_publishable_key="publica"))

    async def identity():
        store = SupabaseStore(app.state.settings, "token-usuario")
        await store.client.aclose()
        store.client = httpx.AsyncClient(base_url="http://supabase.test", transport=httpx.MockTransport(fake))
        try:
            yield Identity(fake.user_id, store)
        finally:
            await store.close()

    app.dependency_overrides[authenticated] = identity
    with TestClient(app, base_url="https://testserver") as client:
        yield SimpleNamespace(app=app, fake=fake, client=client, url=f"/projects/{fake.project_id}/files")


def test_vacia_los_dos_buckets_sin_tocar_otros_proyectos(context):
    fake = context.fake
    fake.fill(project_id=str(uuid4()))
    fake.fill(user_id=str(uuid4()))
    foreign = fake.everything()
    fake.fill()

    assert context.client.delete(context.url).status_code == 204
    assert fake.everything() == foreign
    # La fila la elimina el navegador: la API solo vacía Storage.
    assert len(fake.projects) == 1


def test_un_proyecto_sin_archivos_no_pide_borrados(context):
    assert context.client.delete(context.url).status_code == 204
    assert context.fake.deletes == 0


def test_descarga_y_registros_dejan_de_tener_acceso_tras_vaciar_storage(context):
    fake = context.fake
    file_id = str(uuid4())
    original = f"{fake.user_id}/{fake.project_id}/{file_id}/datos.csv"
    fake.objects["project-files"].add(original)
    fake.project_files.append({"id": file_id, "project_id": fake.project_id, "storage_path": original})
    assert context.client.delete(context.url).status_code == 204
    assert context.client.get(f"{context.url}/{file_id}/download").status_code == 404
    assert context.client.get(f"{context.url}/{file_id}/rows").status_code == 404
    assert len(fake.projects) == 1


def test_storage_impide_cachear_subidas_y_pide_revalidacion_en_las_lecturas(tmp_path):
    async def check():
        async def storage(request):
            if request.method == "POST":
                assert request.headers["Cache-Control"] == "private, no-store, max-age=0"
                assert await request.aread() == b"abc"
                return httpx.Response(200)
            assert request.headers["Cache-Control"] == "no-cache, no-store"
            if request.url.path.endswith("/borrado"):
                return httpx.Response(400, json={"statusCode": "404", "code": "NoSuchKey"})
            return httpx.Response(200, content=b"abc")

        store = SupabaseStore(Settings(_env_file=None, supabase_url="http://supabase.test"), "sintetico")
        await store.close()
        store.client = httpx.AsyncClient(base_url="http://supabase.test", transport=httpx.MockTransport(storage))
        try:
            local = tmp_path / "origen"
            local.write_bytes(b"abc")
            await store.upload("original", b"abc", "text/csv")
            await store.upload_file("derivado", local, "application/octet-stream")
            assert await store.download("original") == b"abc"
            assert await store.download("original", max_bytes=3) == b"abc"
            destino = tmp_path / "destino"
            assert (await store.download_to("original", destino, max_bytes=3))[0] == 3
            with pytest.raises(HTTPException) as fallo:
                await store.download("borrado")
            assert fallo.value.status_code == 404
        finally:
            await store.close()

    asyncio.run(check())


@pytest.mark.parametrize("bucket", ["project-files", "analysis-results"])
def test_un_objeto_que_no_se_borra_conserva_el_proyecto_y_permite_reintentar(context, bucket):
    fake = context.fake
    fake.fill()
    stuck = min(fake.objects[bucket])
    fake.stuck = {stuck}

    response = context.client.delete(context.url)
    assert (response.status_code, response.json()["detail"]) == (502, INCOMPLETE)
    assert stuck in fake.objects[bucket]
    assert len(fake.projects) == 1

    fake.stuck = set()
    assert context.client.delete(context.url).status_code == 204
    assert not fake.everything()


@pytest.mark.parametrize(("storage", "expected"), [(500, 502), (403, 502), (401, 401)])
def test_un_error_de_storage_conserva_los_archivos(context, storage, expected):
    fake = context.fake
    fake.fill()
    before = fake.everything()
    fake.delete_status = storage

    response = context.client.delete(context.url)
    assert response.status_code == expected
    if expected == 502:
        assert response.json()["detail"] == INCOMPLETE
    assert fake.everything() == before


def test_un_proyecto_ajeno_no_se_toca(context):
    fake = context.fake
    fake.fill()
    before = fake.everything()
    fake.projects[0]["user_id"] = str(uuid4())

    assert context.client.delete(context.url).status_code == 404
    assert fake.everything() == before


def test_no_borra_mientras_hay_un_turno_o_una_ingesta_en_curso(context):
    fake, state = context.fake, context.app.state
    fake.fill()
    before = fake.everything()

    state.chat.jobs["conversacion"] = SimpleNamespace(project={"id": fake.project_id})
    assert context.client.delete(context.url).status_code == 409
    state.chat.jobs.clear()

    file_id = str(uuid4())
    fake.project_files.append({"id": file_id, "project_id": fake.project_id})
    state.ingestions[file_id] = object()  # Solo importa que la tarea figure en el registro.
    assert context.client.delete(context.url).status_code == 409
    assert fake.everything() == before

    state.ingestions.clear()
    assert context.client.delete(context.url).status_code == 204


def conversation(context):
    """Conversación con gráficos, un resto de un turno fallido y los recursos de una ejecución histórica."""
    fake = context.fake
    cid, other, run = str(uuid4()), str(uuid4()), str(uuid4())
    base = f"{fake.user_id}/{fake.project_id}"
    fake.conversations += [{"id": cid, "project_id": fake.project_id}, {"id": other, "project_id": fake.project_id}]
    fake.analysis_runs.append({"id": run, "conversation_id": cid})
    own = {f"{base}/{cid}/analisis-1.png", f"{base}/{cid}/resto-1.png", f"{base}/{cid}/analisis-2.png"}
    own.add(f"{base}/{run}/intento/graficos/barras.png")
    fake.objects["analysis-results"] = own | {f"{base}/{other}/analisis-1.png"}
    fake.objects["project-files"] = {f"{base}/archivo/datos.csv"}
    return SimpleNamespace(id=cid, own=own, url=f"/projects/{fake.project_id}/conversations/{cid}")


def test_eliminar_una_conversacion_borra_solo_sus_resultados(context):
    fake, target = context.fake, conversation(context)
    kept = {(bucket, path) for bucket, path in fake.everything() if path not in target.own}

    assert context.client.delete(target.url).status_code == 204
    assert fake.everything() == kept
    assert target.id not in {row["id"] for row in fake.conversations}
    assert len(fake.conversations) == 1


@pytest.mark.parametrize("failure", ["graficos", "ejecucion", "error"])
def test_un_fallo_al_borrar_conserva_la_conversacion_y_permite_reintentar(context, failure):
    fake, target = context.fake, conversation(context)
    if failure == "error":
        fake.delete_status = 500
    else:
        marker = "analisis-2" if failure == "graficos" else "barras"
        fake.stuck = {path for path in target.own if marker in path}

    response = context.client.delete(target.url)
    assert (response.status_code, response.json()["detail"]) == (502, INCOMPLETE_CONVERSATION)
    assert target.id in {row["id"] for row in fake.conversations}

    fake.stuck, fake.delete_status = set(), None
    assert context.client.delete(target.url).status_code == 204
    assert not target.own & fake.objects["analysis-results"]
