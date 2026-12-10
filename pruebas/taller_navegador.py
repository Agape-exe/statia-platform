"""Humo y bordes en Statia local. Las únicas operaciones remotas son lecturas y Auth."""

import os
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from playwright.sync_api import expect, sync_playwright
from vivo import BACKEND, EDGE, Bloqueo, Taller, reservar_navegador, servidores


def configuracion():
    return dotenv_values(BACKEND / ".env")


def autorizacion(config):
    url, key = config.get("SUPABASE_URL"), config.get("SUPABASE_PUBLISHABLE_KEY")
    if not url or not key:
        raise Bloqueo("Falta la URL o la clave publicable de Supabase en el entorno local.")
    return url.rstrip("/"), {"apikey": key}


def humo_local(api, web):
    health = httpx.get(api + "/health", trust_env=False)
    print(f"Uvicorn {api}/health → HTTP {health.status_code}, {health.json()}")
    assert health.status_code == 200 and health.json() == {"status": "ok", "service": "statia-platform-api"}
    for origin, expected, allow in [(web, 200, web), ("https://origen-ajeno.invalid", 400, None)]:
        result = httpx.options(api + "/health", trust_env=False, headers={
            "Origin": origin, "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        })
        accepted = result.headers.get("access-control-allow-origin")
        print(f"Preflight OPTIONS desde {origin} → HTTP {result.status_code}, permiso de origen: {accepted or 'ausente'}")
        assert (result.status_code, accepted) == (expected, allow)
    return "Salud HTTP 200 con identidad de Statia. CORS permitió el origen de Vite (200) y rechazó el origen ajeno (400 sin permiso)."


def humo_auth(config):
    url, headers = autorizacion(config)
    with httpx.Client(timeout=12, follow_redirects=False) as client:
        result = client.get(url + "/auth/v1/settings", headers=headers)
    print(f"Supabase GET /auth/v1/settings → HTTP {result.status_code}")
    assert result.status_code == 200 and result.json().get("external", {}).get("email") is True
    print("Proveedor de correo: habilitado.")
    return "Supabase Auth respondió HTTP 200 y confirmó que el proveedor de correo está habilitado."


def humo_lecturas(config):
    url, headers = autorizacion(config)
    email = os.environ.get("STATIA_TEST_EMAIL")
    password = config.get("STATIA_TEST_PASSWORD")
    if not email or not password:
        raise Bloqueo("Falta el acceso de la cuenta de pruebas en el entorno local.")
    with httpx.Client(timeout=12, follow_redirects=False) as client:
        session = client.post(url + "/auth/v1/token", params={"grant_type": "password"},
                              json={"email": email, "password": password}, headers=headers)
        print(f"Supabase Auth → HTTP {session.status_code}")
        assert session.status_code == 200, f"Supabase Auth devolvió HTTP {session.status_code}."
        data = session.json()
        headers["Authorization"] = f"Bearer {data['access_token']}"
        user = data["user"]["id"]
        projects = client.get(url + "/rest/v1/projects", headers=headers,
                              params={"select": "id", "user_id": f"eq.{user}", "limit": 1})
        print(f"Base de datos GET /rest/v1/projects, límite 1 → HTTP {projects.status_code}")
        assert projects.status_code == 200 and isinstance(projects.json(), list)
        rows = projects.json()
        prefix = f"{user}/{rows[0]['id']}" if rows else user
        bucket = client.post(url + "/storage/v1/object/list/project-files", headers=headers,
                             json={"prefix": prefix, "limit": 1})
        print(f"Storage listado de solo lectura en project-files, límite 1 → HTTP {bucket.status_code}")
        assert bucket.status_code == 200 and isinstance(bucket.json(), list)
    return "La cuenta de pruebas obtuvo HTTP 200 en el listado mínimo de proyectos y en el listado privado de Storage."


def humo_clave(config):
    present = bool((os.environ.get("OPENAI_API_KEY", config.get("OPENAI_API_KEY")) or "").strip())
    print(f"OPENAI_API_KEY configurada: {'sí' if present else 'no'}. Solicitudes a OpenAI: 0.")
    assert present, "OPENAI_API_KEY está vacía o ausente."
    return "La clave de OpenAI está configurada. La comprobación leyó su presencia y realizó cero solicitudes."


def humo_produccion():
    checks = {}
    with httpx.Client(timeout=15, follow_redirects=False) as client:
        for url in ("https://api.statia.me/health", "https://app.statia.me"):
            try:
                with client.stream("GET", url) as response:
                    content_type = response.headers.get("content-type", "")
                    is_api = url.endswith("/health")
                    if is_api and response.status_code == 200 and "application/json" in content_type:
                        response.read()
                        checks[url] = (response.status_code, response.json().get("status") == "ok")
                    else:
                        checks[url] = (response.status_code, not is_api and content_type.startswith("text/html"))
                    print(f"GET {url} → HTTP {response.status_code}, formato {content_type or 'ausente'}, comprobación {checks[url][1]}")
            except (httpx.HTTPError, ValueError) as error:
                print(f"GET {url} → {type(error).__name__}: {error}")
    assert list(checks.values()) == [(200, True), (200, True)], "Una o ambas URL públicas no devolvieron la respuesta esperada."
    return "GET de salud público devolvió HTTP 200 con status ok. GET de app.statia.me devolvió HTTP 200 con HTML."


@contextmanager
def entorno_local(config, browser=True):
    autorizacion(config)
    with (
        TemporaryDirectory(prefix="statia-ampliacion-", ignore_cleanup_errors=True) as directory,
        reservar_navegador(),
        patch.dict(os.environ, {"OPENAI_API_KEY": "", "OPENAI_TERRA_ENABLED": "false", "GEMINI_API_KEY": ""}),
        servidores(config, Path(directory)) as (api, web, pid),
    ):
        print(f"API y Vite efímeros: {api} y {web}. Proveedores de IA deshabilitados.")
        if not browser:
            yield api, web, None
            return
        with sync_playwright() as playwright:
            edge = playwright.chromium.launch(executable_path=str(EDGE), headless=True)
            try:
                yield api, web, Taller(edge, api, web, pid, config, Path(directory), set())
            finally:
                edge.close()


def anonymous(taller):
    taller.acceso(f"/proyectos/{uuid4()}/datos")
    page = taller.page
    page.wait_for_url("**/login")
    expect(page.get_by_role("heading", name="Continúa tu investigación")).to_be_visible()
    expect(page.get_by_role("link", name="Crea una cuenta")).to_be_visible()
    expect(taller.boton("Iniciar sesión")).to_be_enabled()
    expect(page.get_by_label("Correo electrónico")).to_have_attribute("autocomplete", "email")
    expect(page.get_by_label("Contraseña", exact=True)).to_have_attribute("type", "password")
    taller.captura("acceso")
    print("/proyectos/<identificador sintético>/datos → /login, formulario habilitado.")
    return "Una URL profunda de Datos redirigió a /login. El formulario, el acceso al registro y los campos requeridos estuvieron visibles."


def dashboard(taller):
    page = taller.page
    with page.expect_response(lambda response: "/rest/v1/projects?" in response.url and response.request.method == "GET") as result:
        taller.actor(taller.email, taller.config.get("STATIA_TEST_PASSWORD"))
    response = result.value
    print(f"POST Auth → HTTP 200; GET proyectos desde dashboard → HTTP {response.status}.")
    assert response.status == 200 and isinstance(response.json(), list)
    expect(taller.boton("Cerrar sesión")).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("Nuevo proyecto|Crear mi primer proyecto"))).to_be_visible()
    taller.captura("panel-enmascarado")
    return "El inicio de sesión abrió el panel. La consulta de proyectos del navegador devolvió HTTP 200 y el control de sesión apareció."


def access_borders(taller):
    page = taller.page
    taller.acceso()
    requests = []
    page.route("**/auth/v1/token?**", lambda route: (requests.append(route.request.method), route.abort()))
    email = page.get_by_label("Correo electrónico")
    password = page.get_by_label("Contraseña", exact=True)
    for address in ("doble@@example.invalid", "sin-punto@example", "espacio interno@example.invalid"):
        email.fill(address)
        password.fill("prueba-sintetica")
        taller.boton("Iniciar sesión").click()
        expect(page.get_by_role("alert")).to_contain_text("correo electrónico válido")
    email.fill("  prueba+etiqueta@example.invalid  ")
    password.fill("")
    taller.boton("Iniciar sesión").click()
    expect(page.get_by_role("alert")).to_have_text("Ingresa tu contraseña.")
    assert not requests
    print("Tres correos de sintaxis inválida y una contraseña vacía con correo etiquetado válido. POST observados: 0.")
    taller.captura("validacion-enmascarada")
    return "Tres sintaxis inválidas de correo y una contraseña vacía con correo válido fueron rechazadas localmente en español."


@contextmanager
def project_form(taller):
    page = taller.page
    requests = []

    def block_write(route):
        if route.request.method == "POST":
            requests.append(route.request.post_data_json)
            route.fulfill(status=400, headers={"access-control-allow-origin": taller.web},
                          json={"message": "Alta interceptada por la prueba."})
        else:
            route.continue_()

    page.route("**/rest/v1/projects*", block_write)
    taller.actor(taller.email, taller.config.get("STATIA_TEST_PASSWORD"))
    page.get_by_role("button", name=re.compile("Nuevo proyecto|Crear mi primer proyecto")).first.click()
    page.get_by_role("radio", name="Datasets generales").check()
    try:
        yield page, requests
    finally:
        page.unroute("**/rest/v1/projects*", block_write)


def project_blank(taller):
    with project_form(taller) as (page, requests):
        name = page.get_by_label("Nombre del proyecto")
        for value in ("", "   "):
            name.fill(value)
            taller.boton("Crear proyecto").click()
            expect(page.get_by_role("alert")).to_contain_text("entre 1 y 120 caracteres")
        assert not requests
        taller.captura("nombre-vacio")
    print("Longitud útil para vacío y espacios: 0. Solicitudes de alta: 0.")
    return "El formulario rechazó el nombre vacío y el formado solo por espacios sin enviar un alta."


def project_length(taller, field, limit, caption):
    with project_form(taller) as (page, requests):
        page.get_by_label("Nombre del proyecto").fill("Límite de prueba")
        entry = page.get_by_label(caption)
        entry.fill("a" * (limit - 1))
        entry.press("Control+End")
        entry.press("b")
        expect(entry).to_have_value("a" * (limit - 1) + "b")
        entry.press("c")
        expect(entry).to_have_value("a" * (limit - 1) + "b")
        taller.captura("longitud-limite")
        with page.expect_response(lambda response: "/rest/v1/projects" in response.url
                                  and response.request.method == "POST"):
            taller.boton("Crear proyecto").click()
        assert len(requests) == 1 and requests[0][field] == "a" * (limit - 1) + "b"
    print(f"{caption}: se observó el paso {limit - 1}→{limit} y el intento {limit + 1} se truncó a {limit}. POST interceptado localmente.")
    return f"El campo admitió {limit} caracteres y bloqueó el siguiente. Se interceptó un alta cuyo campo tenía la longitud límite."


def run_with_browser(case, taller):
    taller.caso = case
    handler = {
        "1.7": anonymous,
        "1.10": dashboard,
        "1.13": access_borders,
        "2.8": project_blank,
        "2.9": lambda local: project_length(local, "name", 120, "Nombre del proyecto"),
        "2.10": lambda local: project_length(local, "description", 2000, "Descripción (opcional)"),
    }[case]
    try:
        return handler(taller), taller.evidencia
    finally:
        # Navegación aislada para cada prueba y sin cierre global de sesión.
        taller.context.close()
