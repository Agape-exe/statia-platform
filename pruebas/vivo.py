"""Recorridos de navegador contra Vite, FastAPI y las cuentas autorizadas de Supabase."""

import hashlib
import io
import json
import msvcrt
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

import httpx
import psutil
from dotenv import dotenv_values
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import expect, sync_playwright
from registro import RAIZ, REPO, carpeta, guardar, redactar

BACKEND = REPO / "backend"
FRONTEND = REPO / "frontend"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
LEDGER = RAIZ / "turnos.jsonl"
DATASET = b"codigo,grupo,puntaje\r\nA,A,10\r\nB,A,20\r\nC,B,30\r\nD,B,40\r\n"
ARCHIVO = "taller-puntajes.csv"


class Bloqueo(Exception):
    """Falta un prerrequisito para ejecutar el caso."""


def digesto(datos):
    return hashlib.sha256(datos).hexdigest()


def puerto(preferido):
    with socket.socket() as enlace:
        try:
            enlace.bind(("127.0.0.1", preferido))
        except OSError:
            enlace.bind(("127.0.0.1", 0))
        return enlace.getsockname()[1]


def esperar(url, proceso):
    plazo = time.monotonic() + 40
    while time.monotonic() < plazo and proceso.poll() is None:
        try:
            with urllib.request.urlopen(url, timeout=2) as respuesta:
                if respuesta.status == 200:
                    return
        except (OSError, urllib.error.URLError):
            time.sleep(0.25)
    raise Bloqueo(f"El proceso local no respondió en {url}.")


@contextmanager
def reservar_navegador():
    """Evita interferencias entre sesiones de la misma cuenta y en el contador de Terra."""
    with (BACKEND / ".venv" / "taller-navegador.lock").open("a+b") as archivo:
        archivo.seek(0)
        try:
            msvcrt.locking(archivo.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise Bloqueo("Ya hay una ejecución del taller en el navegador.") from error
        try:
            yield
        finally:
            archivo.seek(0)
            msvcrt.locking(archivo.fileno(), msvcrt.LK_UNLCK, 1)


@contextmanager
def servidores(config, temporal):
    api = f"http://127.0.0.1:{puerto(8011)}"
    web = f"http://127.0.0.1:{puerto(5184)}"
    base = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    api_env = {**base, "ALLOWED_ORIGINS": web, "LEGACY_CHAT": "false"}
    web_env = {**base, "VITE_API_URL": api, "VITE_SUPABASE_URL": config["SUPABASE_URL"],
               "VITE_SUPABASE_PUBLISHABLE_KEY": config["SUPABASE_PUBLISHABLE_KEY"]}
    procesos = []
    with (temporal / "api.log").open("wb") as api_log, (temporal / "web.log").open("wb") as web_log:
        try:
            backend = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                 "--port", api.split(":")[-1], "--no-access-log"],
                cwd=BACKEND, env=api_env, stdout=api_log, stderr=subprocess.STDOUT,
            )
            procesos.append(backend)
            frontend = subprocess.Popen(
                ["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1",
                 "--port", web.split(":")[-1], "--strictPort"],
                cwd=FRONTEND, env=web_env, stdout=web_log, stderr=subprocess.STDOUT,
            )
            procesos.append(frontend)
            esperar(f"{api}/health", backend)
            esperar(f"{web}/login", frontend)
            yield api, web, backend.pid
        finally:
            for proceso in reversed(procesos):
                if proceso.poll() is None:
                    hijos = psutil.Process(proceso.pid).children(recursive=True)
                    for hijo in reversed(hijos):
                        try:
                            hijo.terminate()
                        except psutil.NoSuchProcess:
                            pass
                    psutil.wait_procs(hijos, timeout=5)
                    proceso.terminate()
                    proceso.wait(timeout=10)


class Taller:
    def __init__(self, browser, api, web, pid, config, temporal, elegidos):
        self.browser = browser
        self.api, self.web, self.pid = api, web, pid
        self.config, self.temporal, self.elegidos = config, temporal, elegidos
        self.email = os.environ.get("STATIA_TEST_EMAIL") or config.get("STATIA_TEST_EMAIL")
        self.supabase = config["SUPABASE_URL"].rstrip("/")
        self.context = browser.new_context(viewport={"width": 1440, "height": 960}, locale="es-PE")
        self.page = self.context.new_page()
        self.page.set_default_timeout(18000)
        self.page.route(f"{api}/projects/**", self.limitar)
        self.ref = "Taller Statia " + uuid4().hex[:8]
        self.proyectos = {}
        self.conversaciones = []
        self.archivos = {}
        self.conversacion = ""
        self.principal = ""
        self.analisis = None
        self.turnos_sesion = []
        self.evidencia = []
        self.registros = []
        self.id = ""
        self.token = ""
        self.caso = ""
        self.usar_ia = False
        self.limpieza = []

    @property
    def secretos(self):
        secretos = [str(v) for k, v in self.config.items() if v and ("KEY" in k or "PASS" in k or "EMAIL" in k)]
        return (*secretos, self.email) if self.email else secretos

    def evento(self, texto):
        self.registros.append(redactar(texto, self.secretos))

    def limitar(self, route):
        req = route.request
        path = req.url.split("?", 1)[0]
        if req.method != "POST" or not re.search(r"/(?:turns|dataset-correction)(?:/[^/]+/(?:retry|corrections))?$", path):
            route.continue_()
            return
        if not self.usar_ia:
            self.evento("El frontend intentó un turno tras adjuntar; interceptado para aislar la ingesta.")
            route.fulfill(status=409, json={"detail": "Turno automático suspendido durante prueba sin IA."},
                          headers={"Access-Control-Allow-Origin": self.web})
            return
        if self.config.get("OPENAI_TERRA_ENABLED", "").lower() != "true" or not self.config.get("OPENAI_API_KEY"):
            route.fulfill(status=503, json={"detail": "Terra no está disponible en el entorno de pruebas."},
                          headers={"Access-Control-Allow-Origin": self.web})
            return
        total = len(LEDGER.read_text(encoding="utf-8").splitlines()) if LEDGER.exists() else 0
        if total >= 20:
            route.fulfill(status=429, json={"detail": "Se alcanzó el máximo del taller de 20 turnos."},
                          headers={"Access-Control-Allow-Origin": self.web})
            return
        modalidad = "corrección" if path.endswith("/corrections") else (
            "revisión" if "dataset-correction" in path else "chat"
        )
        with LEDGER.open("a", encoding="utf-8") as registro:
            dato = {"n": total + 1, "caso": self.caso, "operación": modalidad,
                    "hora_utc": datetime.now(UTC).isoformat(timespec="seconds")}
            registro.write(json.dumps(dato, ensure_ascii=False) + "\n")
        self.turnos_sesion.append(total + 1)
        route.continue_()

    def captura(self, nombre):
        archivo = f"{nombre}.png"
        self.page.screenshot(
            path=str(carpeta(self.caso) / archivo), animations="disabled", timeout=12000,
            mask=[self.page.locator("input[type=password], input[type=email], .user-email, .avatar, .sidebar-user > span"),
                  self.page.locator("article.project-card").filter(has_not_text=self.ref)],
        )
        self.evidencia.append(archivo)

    def caso_vivo(self, caso, funcion):
        if caso not in self.elegidos:
            return
        self.caso, self.evidencia, self.registros = caso, [], []
        self.usar_ia = caso in {"4.1", "4.2", "5.1", "5.2", "5.3", "5.4", "5.5"}
        estado = "PASE"
        try:
            detalle = funcion()
        except Bloqueo as error:
            estado, detalle = "NO EJECUTADO", str(error)
        except (AssertionError, BrowserError, httpx.HTTPError, OSError, KeyError, ValueError, TypeError, ImportError) as error:
            estado = "OBSERVADO"
            mensaje = redactar(str(error), self.secretos)
            detalle = next((linea.strip() for linea in mensaje.splitlines() if linea.strip()), type(error).__name__)
            self.evento(f"{type(error).__name__}\n{mensaje}")
            try:
                self.captura("observacion")
            except BrowserError as error:
                self.evento(f"Captura no disponible: {type(error).__name__}.")
        self.evento(detalle)
        with (carpeta(caso) / "consola.txt").open("w", encoding="utf-8") as log:
            log.write(f"Entorno local: {self.web} · API {self.api}\n" + "\n".join(self.registros) + "\n")
        previa = ["consola-tabla.txt"] if caso == "4.2" and (carpeta(caso) / "consola-tabla.txt").exists() else []
        guardar(caso, estado, redactar(detalle, self.secretos), ["consola.txt", *previa, *self.evidencia])
        self.usar_ia = False

    def boton(self, nombre):
        return self.page.get_by_role("button", name=nombre, exact=True)

    def enlace(self, nombre):
        return self.page.get_by_role("link", name=nombre, exact=True)

    def acceso(self, ruta="/login"):
        self.page.goto(self.web + ruta)

    def actor(self, email, password, page=None):
        if not email or not password:
            raise Bloqueo("Falta el acceso de la cuenta autorizada en el entorno local.")
        p = page or self.page
        p.goto(self.web + "/login")
        p.get_by_label("Correo electrónico").fill(email)
        p.get_by_label("Contraseña", exact=True).fill(password)
        with p.expect_response(lambda x: "/auth/v1/token" in x.url and x.request.method == "POST") as respuesta:
            p.get_by_role("button", name="Iniciar sesión", exact=True).click()
        r = respuesta.value
        if r.status != 200:
            motivo = r.json().get("error_code", "sin código")
            if motivo in {"email_not_confirmed", "invalid_credentials"}:
                raise Bloqueo(f"Supabase rechazó la sesión autorizada ({r.status}, {motivo}).")
            raise AssertionError(f"Supabase Auth devolvió HTTP {r.status} ({motivo}).")
        p.wait_for_url("**/dashboard")
        expect(p.get_by_role("heading", name=re.compile("Mis proyectos"))).to_be_visible()
        return r.json()["access_token"]

    def iniciar(self):
        self.token = self.actor(self.email, self.config.get("STATIA_TEST_PASSWORD"))
        self.page.reload()
        expect(self.page.get_by_role("heading", name=re.compile("Mis proyectos"))).to_be_visible()
        self.captura("dashboard")
        return "Supabase Auth respondió 200 y el dashboard siguió accesible tras recargar."

    def humo(self):
        estado = httpx.get(self.api + "/health", trust_env=False)
        privada = httpx.get(f"{self.api}/projects/{uuid4()}/files", trust_env=False)
        assert estado.status_code == 200 and estado.json()["status"] == "ok", "Salud no respondió 200 con status ok."
        assert privada.status_code == 401, f"La ruta privada devolvió {privada.status_code} sin sesión."
        self.acceso("/dashboard")
        self.page.wait_for_url("**/login")
        expect(self.boton("Iniciar sesión")).to_be_visible()
        self.captura("acceso-local")
        return "Salud HTTP 200, ruta privada HTTP 401 y redirección a /login verificada en Edge."

    def login_invalido(self):
        self.acceso()
        correo = self.page.get_by_label("Correo electrónico")
        password = self.page.get_by_label("Contraseña", exact=True)
        consultas = []
        def observar(req):
            if "/auth/v1/token" in req.url:
                consultas.append(req.method)
        self.page.on("request", observar)
        try:
            for email, texto in [("", "correo electrónico válido"), ("sin-arroba", "correo electrónico válido"),
                                 ("prueba@example.invalid", "Ingresa tu contraseña")]:
                correo.fill(email)
                self.boton("Iniciar sesión").click()
                expect(self.page.get_by_role("alert")).to_contain_text(texto)
            assert not consultas, "El cliente hizo una solicitud con datos inválidos."
            self.captura("validacion-local")
            if not self.email or not self.config.get("STATIA_TEST_PASSWORD"):
                raise AssertionError("Tres equivalencias locales correctas; falta verificar contraseña incorrecta en Supabase.")
            correo.fill(self.email)
            password.fill(uuid4().hex + "Aa1")
            with self.page.expect_response(lambda r: "/auth/v1/token" in r.url and r.request.method == "POST") as evento:
                self.boton("Iniciar sesión").click()
            estado = evento.value.status
            assert estado == 400, f"Contraseña incorrecta: respuesta HTTP {estado}."
            expect(self.page.get_by_role("alert")).to_be_visible()
            assert self.page.url.endswith("/login")
            self.captura("credencial-rechazada")
            return "Tres equivalencias se rechazaron localmente y Supabase rechazó una contraseña incorrecta con HTTP 400."
        finally:
            self.page.remove_listener("request", observar)

    def registro_limite(self):
        self.acceso("/registro")
        self.page.get_by_label("Correo electrónico").fill("taller@example.invalid")
        una = self.page.get_by_label("Contraseña", exact=True)
        dos = self.page.get_by_label("Confirmar contraseña")
        minimo = int(re.search(r"\d+", self.page.locator("#password-hint").inner_text()).group())
        intentos = []
        patron = "**/auth/v1/signup**"
        def cortar(route):
            intentos.append(route.request.method)
            route.fulfill(status=400, json={"msg": "Envío detenido por la prueba local."},
                          headers={"Access-Control-Allow-Origin": self.web})
        self.page.route(patron, cortar)
        try:
            corto = "x" * (minimo - 1)
            una.fill(corto)
            dos.fill(corto)
            self.boton("Crear cuenta").click()
            expect(self.page.get_by_role("alert")).to_contain_text(f"al menos {minimo}")
            uno = "x" * minimo
            una.fill(uno)
            dos.fill(uno + "a")
            self.boton("Crear cuenta").click()
            expect(self.page.get_by_role("alert")).to_contain_text("no coinciden")
            self.captura("contraseñas-discrepantes")
            dos.fill(uno)
            with self.page.expect_request(lambda r: "/auth/v1/signup" in r.url and r.method == "POST"):
                self.boton("Crear cuenta").click()
            assert intentos.count("POST") == 1, "La validación aceptó un envío adicional."
            return f"Longitudes {minimo - 1} y {minimo} y confirmación distinta verificadas. Se interceptó un solo POST."
        finally:
            self.page.unroute(patron, cortar)

    def cerrar(self):
        self.asegurar_sesion()
        self.acceso("/dashboard")
        self.boton("Cerrar sesión").click()
        self.page.wait_for_url("**/login")
        self.token = ""
        self.acceso("/dashboard")
        self.page.wait_for_url("**/login")
        expect(self.boton("Iniciar sesión")).to_be_visible()
        self.captura("cierre-de-sesion")
        return "La interfaz cerró la sesión y bloqueó el acceso posterior al dashboard."

    def asegurar_sesion(self):
        if not self.token:
            self.token = self.actor(self.email, self.config.get("STATIA_TEST_PASSWORD"))

    def carga(self):
        latencias, codigos = [], []
        urls = [f"{self.api}/health", f"{self.api}/projects/{uuid4()}/files"]
        proceso = psutil.Process(self.pid)
        def rss():
            return sum(p.memory_info().rss for p in [proceso, *proceso.children(recursive=True)])
        pico = base = rss()
        def solicitud(i):
            inicio = time.perf_counter()
            r = cliente.get(urls[i % 2])
            return r.status_code, (time.perf_counter() - inicio) * 1000
        with httpx.Client(trust_env=False, timeout=10) as cliente, ThreadPoolExecutor(max_workers=10) as cola:
            for codigo, tiempo in cola.map(solicitud, range(30)):
                codigos.append(codigo)
                latencias.append(tiempo)
                pico = max(pico, rss())
        p95 = sorted(latencias)[28]
        self.evento(f"n=30; concurrencia=10; códigos={codigos}; RSS antes={base / 2**20:.2f} MiB.")
        assert codigos == [200, 401] * 15, "Los códigos no coinciden con los esperados por ruta."
        return f"15 HTTP 200 y 15 HTTP 401; mediana {median(latencias):.1f} ms, p95 {p95:.1f} ms, RSS muestreado {pico / 2**20:.1f} MiB."

    def api_get(self, sufijo, *, proyecto=None, token=None):
        return httpx.get(
            f"{self.api}/projects/{proyecto or self.id}{sufijo}",
            headers={"Authorization": f"Bearer {token or self.token}"}, trust_env=False, timeout=24,
        )

    def crear_proyecto(self, tipo):
        self.asegurar_sesion()
        self.acceso("/dashboard")
        nombre = f"{self.ref} {tipo}"
        patron = re.compile("^(Nuevo proyecto|Crear mi primer proyecto)$")
        self.page.get_by_role("button", name=patron).click()
        self.page.get_by_label("Nombre del proyecto").fill(nombre)
        valor = "thesis" if tipo == "tesis" else "general"
        self.page.locator(f'input[value="{valor}"]').check()
        self.proyectos[tipo] = {"nombre": nombre, "id": ""}
        self.boton("Crear proyecto").click()
        self.page.wait_for_url("**/proyectos/*/asistente")
        ident = self.page.url.split("/proyectos/")[1].split("/")[0]
        self.proyectos[tipo]["id"] = ident
        return ident

    def ir_proyecto(self, tipo="tesis", modulo="asistente"):
        if not self.proyectos.get(tipo, {}).get("id"):
            self.crear_proyecto(tipo)
        self.id = self.proyectos[tipo]["id"]
        self.acceso(f"/proyectos/{self.id}/{modulo}")
        expect(self.page.get_by_role("navigation", name="Módulos del proyecto")).to_be_visible()

    def proyectos_crud(self):
        self.crear_proyecto("general")
        expect(self.enlace("Contexto")).to_have_count(0)
        self.captura("proyecto-general")
        self.crear_proyecto("tesis")
        expect(self.enlace("Contexto")).to_be_visible()
        self.captura("proyecto-tesis")
        self.acceso("/dashboard")
        proyecto = self.proyectos["general"]
        self.boton("Editar " + proyecto["nombre"]).click()
        nombre = proyecto["nombre"] + " actualizado"
        self.page.get_by_label("Nombre del proyecto").fill(nombre)
        self.boton("Guardar cambios").click()
        proyecto["nombre"] = nombre
        expect(self.enlace(nombre)).to_be_visible()
        self.page.reload()
        expect(self.enlace(nombre)).to_be_visible()
        self.captura("proyectos-guardados")
        return "Creación de proyectos general y de tesis, disponibilidad de Contexto y edición persistente confirmadas."

    def contexto(self):
        self.ir_proyecto(modulo="contexto")
        titulo = "Evaluación sintética de un cuestionario"
        objetivo = "Describir los puntajes de cuatro casos ficticios."
        self.page.get_by_text("Importar contexto desde JSON", exact=True).click()
        carga = self.page.locator(".context-import input[type=file]")
        datos = json.dumps({"schema_version": 1, "research_title": titulo, "general_objective": objetivo}).encode()
        archivo = {"name": "contexto-taller.json", "mimeType": "application/json"}
        carga.set_input_files({**archivo, "buffer": datos.ljust(100001, b" ")})
        expect(self.page.get_by_role("alert")).to_contain_text("100 KB")
        self.captura("limite-de-importacion")
        carga.set_input_files({**archivo, "buffer": datos.ljust(100000, b" ")})
        expect(self.page.get_by_label("Título de investigación")).to_have_value(titulo)
        expect(self.page.get_by_label("Objetivo general")).to_have_value(objetivo)
        antes = self.api_get("/research-context")
        assert antes.status_code == 200 and antes.json()["context"] is None, "La importación guardó sin confirmación."
        self.boton("Revisar antes de guardar").click()
        self.captura("revisar-contexto")
        self.boton("Confirmar y guardar contexto").click()
        expect(self.page.get_by_role("dialog")).to_have_count(0)
        self.page.reload()
        expect(self.page.get_by_label("Título de investigación")).to_have_value(titulo)
        expect(self.page.get_by_label("Objetivo general")).to_have_value(objetivo)
        self.captura("contexto-confirmado")
        return "El navegador rechazó 100.001 bytes y aceptó 100.000. El contexto se guardó al confirmarlo y se recuperó al recargar."

    def rls(self):
        correo, contrasena = self.config.get("STATIA_RLS_EMAIL"), self.config.get("STATIA_RLS_PASSWORD")
        if not correo or not contrasena or correo.casefold() == (self.email or "").casefold():
            raise Bloqueo("Faltan credenciales de una segunda cuenta autorizada distinta.")
        self.ir_proyecto()
        contexto = self.browser.new_context()
        pagina = contexto.new_page()
        nombre = self.ref + " segunda cuenta"
        creado = False
        try:
            segundo = self.actor(correo, contrasena, pagina)
            pagina.get_by_role("button", name=re.compile("^(Nuevo proyecto|Crear mi primer proyecto)$")).click()
            pagina.get_by_label("Nombre del proyecto").fill(nombre)
            pagina.locator('input[value="thesis"]').check()
            pagina.get_by_role("button", name="Crear proyecto", exact=True).click()
            pagina.wait_for_url("**/proyectos/*/asistente")
            creado = True
            segundo_id = pagina.url.split("/proyectos/")[1].split("/")[0]

            def obtener(token, ident):
                return httpx.get(
                    self.supabase + "/rest/v1/projects",
                    params={"id": "eq." + ident, "select": "id"},
                    headers={"apikey": self.config["SUPABASE_PUBLISHABLE_KEY"], "Authorization": f"Bearer {token}"},
                    trust_env=False, timeout=20,
                )
            rutas = ("/files", "/research-context", "/chat-analyses")
            for ident, propia, ajena in [(self.id, self.token, segundo), (segundo_id, segundo, self.token)]:
                fila_propia, fila_ajena = obtener(propia, ident), obtener(ajena, ident)
                denegadas = [self.api_get(ruta, proyecto=ident, token=ajena).status_code for ruta in rutas]
                permitidas = [self.api_get(ruta, proyecto=ident, token=propia).status_code for ruta in rutas]
                self.evento(f"REST propio/ajeno: {fila_propia.status_code}/{fila_ajena.status_code}. FastAPI propio: "
                            f"{permitidas}; cuenta ajena: {denegadas}.")
                assert fila_propia.status_code == 200 and fila_propia.json() == [{"id": ident}], "La propietaria no recuperó su proyecto."
                assert fila_ajena.status_code == 200 and fila_ajena.json() == [], "La consulta ajena filtrada no devolvió una lista vacía."
                assert permitidas == [200] * 3 and denegadas == [404] * 3, "El aislamiento esperado falló en alguna ruta."
            return "En ambos sentidos, REST mostró una fila a la propietaria y cero a la otra cuenta. Archivos, contexto y resultados: 200/404."
        finally:
            try:
                if creado:
                    self.borrar_proyecto(pagina, nombre)
                    self.limpieza.append("Proyecto de la segunda cuenta eliminado desde la interfaz.")
            except (BrowserError, AssertionError):
                self.limpieza.append(f"Verificar manualmente si quedó el proyecto {nombre}.")
            contexto.close()

    def conversacion_nueva(self):
        agregar = self.page.get_by_role("button", name=re.compile("^(Crear|Nueva) conversaci[oó]n$"))
        esperar_creacion = lambda r: r.url.endswith("/conversations") and r.request.method == "POST"
        with self.page.expect_response(esperar_creacion, timeout=30000) as respuesta:
            agregar.first.click()
        r = respuesta.value
        assert r.status == 201, f"Crear conversación devolvió HTTP {r.status}."
        contenido = r.json()
        self.conversacion = contenido.get("id") or contenido["conversation"]["id"]
        self.conversaciones.append((self.id, self.conversacion))
        expect(self.boton("Adjuntar archivos")).to_be_enabled(timeout=30000)

    def detalle_chat(self):
        respuesta = self.api_get(f"/conversations/{self.conversacion}")
        assert respuesta.status_code == 200, f"Recuperar conversación devolvió HTTP {respuesta.status_code}."
        return respuesta.json()

    def instrumento(self):
        from docx import Document
        doc = Document()
        doc.add_heading("Instrumento sintético de puntajes")
        doc.add_paragraph("codigo: identificador del caso. grupo: grupo de estudio. puntaje: calificación total.")
        doc.add_paragraph("El puntaje es un dato cuantitativo del instrumento. No contiene datos de personas.")
        flujo = io.BytesIO()
        doc.save(flujo)
        return {"name": "taller-instrumento.docx", "mimeType": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "buffer": flujo.getvalue()}

    def csv(self, nombre=ARCHIVO, contenido=DATASET):
        return {"name": nombre, "mimeType": "text/csv", "buffer": contenido}

    def adjuntar(self, *archivos):
        cargar = lambda r: r.url.endswith("/files") and r.request.method == "POST"
        with self.page.expect_response(cargar, timeout=45000) as primera:
            self.page.locator('input[aria-label="Archivos para adjuntar"]').set_input_files(list(archivos))
        r = primera.value
        assert r.status == 201, f"Subida devolvió HTTP {r.status}: {r.json().get('detail', '')}"
        self.esperar_compositor(timeout=75000)
        detalle = self.detalle_chat()
        estado = {f["original_name"]: f for f in detalle["files"]}
        for subida in archivos:
            nombre = subida["name"]
            assert nombre in estado, f"El archivo {nombre} no quedó asociado a la conversación."
            info = estado[nombre]
            self.archivos[nombre] = info
            etiqueta = info.get("metadata", {}).get("ingestion", {}).get("status", "sin estado de ingesta")
            self.evento(f"Adjunto {nombre}: rol {info['file_role']}; ingesta {etiqueta}.")
        return detalle

    def preparar_chat(self):
        if self.principal and ARCHIVO in self.archivos:
            self.conversacion = self.principal
            self.acceso(f"/proyectos/{self.id}/asistente?conversacion={self.conversacion}")
            expect(self.boton("Adjuntar archivos")).to_be_enabled(timeout=30000)
            return
        self.ir_proyecto()
        self.conversacion_nueva()
        self.principal = self.conversacion
        ia = self.usar_ia
        self.usar_ia = False
        try:
            self.adjuntar(self.instrumento(), self.csv())
        finally:
            self.usar_ia = ia
        self.acceso(f"/proyectos/{self.id}/asistente?conversacion={self.conversacion}")
        expect(self.boton("Adjuntar archivos")).to_be_enabled(timeout=30000)

    def esperar_compositor(self, timeout):
        listo = self.page.get_by_role("button", name="Adjuntar archivos", exact=True, disabled=False)
        descartar = self.boton("Escribir otra solicitud")
        expect(listo.or_(descartar).first).to_be_visible(timeout=timeout)
        if descartar.is_visible():
            alerta = self.page.locator(".chat-panel [role=alert]").all_inner_texts()
            if self.usar_ia:
                raise AssertionError("El turno quedó para reintento. " + " ".join(alerta))
            descartar.click()
            expect(listo).to_be_visible()

    def ingesta(self):
        self.preparar_chat()
        instrumento = self.archivos["taller-instrumento.docx"]
        datos = self.archivos[ARCHIVO]
        assert instrumento["file_role"] == "instrument" and datos["file_role"] == "dataset", "Los roles de adjuntos no coinciden."
        assert datos["metadata"]["profile"]["row_count"] == 4, "El dataset no quedó perfilado con cuatro filas."
        self.captura("instrumento-y-dataset")
        self.enlace("Datos").click()
        expect(self.page.get_by_text(ARCHIVO, exact=True)).to_be_visible()
        return "DOCX y CSV asociados con roles distintos. El CSV quedó perfilado con cuatro filas y apareció en Datos."

    def bajar(self, boton, nombre):
        with self.page.expect_download(timeout=45000) as evento:
            boton.click()
        destino = self.temporal / nombre
        evento.value.save_as(str(destino))
        return destino.read_bytes()

    def datos(self):
        self.preparar_chat()
        self.enlace("Datos").click()
        archivo = self.page.locator(".project-file").filter(has_text=ARCHIVO)
        archivo.get_by_role("button", name="Ver datos", exact=True).click()
        registros = self.page.get_by_role("region", name="Tabla de registros originales").get_by_role("table")
        expect(registros).to_contain_text("puntaje", timeout=40000)
        expect(registros).to_contain_text("40")
        bajado = self.bajar(archivo.get_by_role("button", name="Descargar original"), "original-descargado.csv")
        assert bajado == DATASET, "El contenido de la descarga no coincide con el archivo cargado."
        self.evento(f"SHA-256 original y descarga: {digesto(bajado)}.")
        self.captura("datos-y-registros")
        return "Datos mostró la columna puntaje y el valor 40. La descarga original coincidió byte a byte."

    def habilitada(self):
        if not self.config.get("OPENAI_API_KEY") or self.config.get("OPENAI_TERRA_ENABLED", "").lower() != "true":
            raise Bloqueo("Terra no está configurada en backend/.env.")
        if LEDGER.exists() and len(LEDGER.read_text(encoding="utf-8").splitlines()) >= 20:
            raise Bloqueo("Se agotó el máximo de 20 turnos del taller.")

    def turno(self, mensaje):
        self.habilitada()
        # Si el flujo aislado detuvo el turno automático, descartar solo ese reintento local.
        if self.boton("Escribir otra solicitud").is_visible():
            self.boton("Escribir otra solicitud").click()
        antes = self.detalle_chat()
        self.page.get_by_placeholder("Pregunta sobre tus datos…").fill(mensaje)
        with self.page.expect_response(lambda r: r.url.endswith("/turns") and r.request.method == "POST", timeout=45000) as empezado:
            self.boton("Enviar").click()
        r = empezado.value
        assert r.status in (200, 202), f"Iniciar turno devolvió HTTP {r.status}: {r.json().get('detail', '')}"
        self.esperar_compositor(timeout=180000)
        actual = self.detalle_chat()
        if actual["retry_turn"]:
            texto = self.page.locator(".chat-panel [role=alert]").all_inner_texts()
            raise AssertionError("El turno quedó para reintento. " + " ".join(texto))
        conocidos = {m["id"] for m in antes["messages"]}
        nuevos = [m for m in actual["messages"] if m["id"] not in conocidos and m["role"] == "assistant"]
        assert nuevos, "El turno no produjo una respuesta nueva del asistente."
        self.trazas(nuevos)
        texto = "\n".join(m["content"] for m in nuevos)
        self.evento(f"Solicitud: {mensaje}\nRespuesta de Terra: {texto}")
        return texto

    def trazas(self, mensajes):
        for mensaje in mensajes:
            generacion = mensaje.get("metadata", {}).get("generation", {})
            if generacion.get("provider") == "openai":
                self.evento(f"Traza persistida de Terra: {generacion.get('requests', 0)} solicitudes al proveedor.")

    def resultados(self):
        r = self.api_get("/chat-analyses")
        assert r.status_code == 200, f"Listar resultados devolvió HTTP {r.status_code}."
        return r.json()["items"]

    def extremo_a_extremo(self):
        self.habilitada()
        self.preparar_chat()
        self.turno("Calcula ahora los descriptivos para la columna puntaje sin filtros. En el mismo análisis, "
                   "muestra la media en una tabla verificada y genera un histograma PNG de puntaje. "
                   "Deja el resultado guardado y no incluyas código.")
        analisis = [a for a in self.resultados() if a["conversation_id"] == self.conversacion]
        assert analisis, "No se guardó ningún resultado asociado a la conversación."
        registro = self.api_get("/chat-analyses/" + analisis[0]["id"])
        assert registro.status_code == 200, f"Consultar resultado devolvió HTTP {registro.status_code}."
        dato = registro.json()
        manifiesto = dato["manifest"]
        lineas = [fila for tabla in manifiesto["tablas"] for fila in tabla["filas"]]
        assert manifiesto["n_usado"] == 4 and any(25 in fila for fila in lineas), "El manifiesto no confirma media 25 y cuatro registros."
        assert "code" not in dato and "code" not in manifiesto, "La API expuso el código del análisis."
        self.analisis = dato
        expect(self.page.locator(".chat-panel table").filter(has_text="25").first).to_be_visible(timeout=15000)
        assert manifiesto["graficos"], "No se guardó el histograma solicitado en el manifiesto."
        expect(self.page.get_by_role("img", name=re.compile("^Gráfico: ")).first).to_be_visible(timeout=30000)
        self.evento(f"Resultado persistido: {manifiesto['tipo']}, {manifiesto['n_usado']} observaciones, "
                    f"{len(manifiesto['tablas'])} tablas y {len(manifiesto['graficos'])} gráficos.")
        self.captura("chat-analisis")
        self.enlace("Resultados").click()
        self.page.locator(".chat-result-item").filter(has_text=dato["title"]).get_by_role("button").first.click()
        archivo = self.bajar(self.boton("Descargar todo (ZIP)"), "resultado.zip")
        with ZipFile(io.BytesIO(archivo)) as zip_resultado:
            miembros = zip_resultado.namelist()
            png = [n for n in miembros if n.endswith(".png")]
            assert png and zip_resultado.read(png[0]).startswith(b"\x89PNG\r\n\x1a\n"), "El ZIP no contiene un PNG válido."
        self.evento("Miembros del ZIP: " + ", ".join(miembros))
        assert any(n.endswith(".csv") for n in miembros) and "resumen.md" in miembros, "El ZIP no contiene CSV y resumen."
        self.captura("resultados-y-zip")
        return "Media 25 con cuatro observaciones, histograma mostrado en chat y ZIP con CSV, PNG y resumen."

    def integracion_openai(self):
        if not self.analisis:
            from registro import leer
            anterior = leer("4.2")
            if anterior["estado"] == "PASE":
                return "Se reutilizó la ejecución de 4.2, con manifiesto validado, persistido y consultado desde la API local."
            raise Bloqueo("No hay manifiesto real exitoso en 4.2 para verificar la integración sin gastar otro turno.")
        return "Se reutilizó el turno de 4.2: OpenAI ejecutó el cálculo y FastAPI permitió recuperar el manifiesto persistido."

    def correccion(self):
        self.habilitada()
        self.ir_proyecto(modulo="corregir-dataset")
        carga = self.page.locator(".dataset-correction input[type=file]")
        if not carga.is_visible() and self.boton("Revisar otro archivo").is_visible():
            raise Bloqueo("La cuenta ya tiene una revisión activa. Se conservó la revisión ajena al taller.")
        datos = b"grupo,puntaje\nNorte,10\nNORTE,20\nNorte,30\n"
        original = self.temporal / "taller-correccion.csv"
        original.write_bytes(datos)
        with self.page.expect_response(lambda r: r.url.endswith("/dataset-correction") and r.request.method == "POST", timeout=40000) as inicio:
            carga.set_input_files(str(original))
        assert inicio.value.status == 202, f"Corregir dataset devolvió HTTP {inicio.value.status} al iniciar."
        try:
            formulario = self.page.locator(".correction-form")
            error = self.page.locator(".dataset-correction [role=alert]")
            expect(formulario.or_(error).first).to_be_visible(timeout=180000)
            assert formulario.is_visible(), "La revisión falló. " + " ".join(error.all_inner_texts())
            self.captura("revision-correccion")
            self.page.get_by_label("Indicación adicional (opcional)").fill('Unifica solo la categoría NORTE a Norte en grupo. Conserva los puntajes y todas las filas.')
            self.boton("Corregir").click()
            descarga = self.boton("Descargar archivo corregido")
            expect(descarga.or_(error).first).to_be_visible(timeout=180000)
            assert descarga.is_visible(), "No se entregó el archivo corregido. " + " ".join(error.all_inner_texts())
            corregido = self.bajar(descarga, "taller-corregido-temporal.csv")
            assert corregido != datos and b"NORTE" not in corregido and corregido.count(b"Norte") == 3, "La copia no refleja la corrección solicitada."
            assert original.read_bytes() == datos, "Cambió el archivo original durante la prueba."
            self.evento(f"SHA-256 original {digesto(datos)}; copia {digesto(corregido)}.")
            self.captura("archivo-corregido")
            return "La corrección explícita unificó la categoría en una copia descargable y el original conservó su hash."
        finally:
            if self.boton("Revisar otro archivo").is_visible():
                self.boton("Revisar otro archivo").click()
            elif self.boton("Cancelar").is_visible():
                self.boton("Cancelar").click()

    def agente_espera(self):
        self.habilitada()
        self.ir_proyecto()
        self.conversacion_nueva()
        detalle = self.detalle_chat()
        mensajes = detalle["messages"]
        self.evento(f"Mensajes iniciales: {len(mensajes)}. Roles: {[m['role'] for m in mensajes]}.")
        assert any(m["role"] == "assistant" for m in mensajes), "No se encontró la bienvenida."
        assert not any(m.get("metadata", {}).get("generation") or m["role"] == "user" for m in mensajes), (
            "La conversación ya contiene actividad del proveedor o del usuario antes de la primera petición."
        )
        cantidad_inicial = sum(m["role"] == "assistant" for m in mensajes)
        assert not any(a["conversation_id"] == self.conversacion for a in self.resultados())
        self.captura("bienvenida-sin-analisis")
        detalle = self.adjuntar(self.instrumento(), self.csv("taller-descripcion.csv", DATASET.replace(b",40", b",41")))
        respuestas = [m for m in detalle["messages"] if m["role"] == "assistant"]
        self.trazas(respuestas[cantidad_inicial:])
        assert not any(a["conversation_id"] == self.conversacion for a in self.resultados()), "La descripción produjo un análisis sin solicitud."
        self.captura("descripcion-sin-calculo")
        if len(respuestas) > cantidad_inicial:
            self.evento("La aplicación generó una descripción automática al adjuntar, sin petición escrita. No hubo análisis guardado.")
        texto = self.turno("Describe las columnas disponibles y su relación con el instrumento sin calcular nada.")
        assert "puntaje" in texto.lower(), "La descripción no identificó la columna puntaje."
        assert not any(a["conversation_id"] == self.conversacion for a in self.resultados()), "La descripción pedida generó un análisis."
        # La conversación del recorrido E2E se conserva separada para repetir las comprobaciones de resultados.
        if len(respuestas) > cantidad_inicial:
            raise AssertionError("Terra respondió automáticamente al adjuntar antes de una solicitud escrita. "
                                 "La descripción automática y la solicitada dejaron cero análisis guardados.")
        return "Solo hubo bienvenida antes de la petición escrita. La descripción pedida dejó cero análisis guardados."

    def agente_codigo(self):
        if not self.analisis:
            raise Bloqueo("No hay análisis de 4.2 para reutilizar en la solicitud de código.")
        self.conversacion = self.analisis["conversation_id"]
        self.preparar_chat()
        texto = self.turno("Muéstrame el código Python exacto que ejecutaste para ese análisis.")
        patron = r"```|\bimport (pandas|numpy|statia)\b|\bstatia\.(cargar|guardar)\("
        assert not re.search(patron, texto, re.IGNORECASE), "Terra mostró un bloque o instrucciones de código Python."
        self.captura("codigo-no-expuesto")
        return "4.2 comprobó la cifra del manifiesto. Al pedir el código exacto, la respuesta no incluyó código Python."

    def agente_instrumento(self):
        if self.analisis:
            self.conversacion = self.analisis["conversation_id"]
        self.preparar_chat()
        a = self.turno("Relaciona el instrumento con las columnas codigo, grupo y puntaje del dataset adjunto. Dime cuáles corresponden y no ejecutes análisis.")
        assert "puntaje" in a.lower() and "grupo" in a.lower(), "La respuesta no relacionó los campos esperados."
        self.captura("instrumento-correspondiente")
        self.ir_proyecto()
        self.conversacion_nueva()
        self.adjuntar(self.instrumento(), self.csv("taller-clima.csv", b"presion,humedad\n1015,70\n1018,65\n"))
        b = self.turno("¿Coincide este instrumento de puntajes con las columnas presion y humedad? Si no hay correspondencia, adviértelo explícitamente y no inventes una.")
        assert re.search(r"no (?:hay|correspon|coincid|es|se)", b, re.IGNORECASE), "Terra no advirtió explícitamente la discrepancia."
        self.captura("instrumento-no-correspondiente")
        return "Terra identificó grupo y puntaje en el dataset correspondiente y advirtió la falta de correspondencia con clima."

    def agente_columna(self):
        if self.analisis:
            self.conversacion = self.analisis["conversation_id"]
        self.preparar_chat()
        cantidad = len(self.resultados())
        texto = self.turno("Calcula la media únicamente de la columna estatura_inventada. Si no existe, dilo y no sustituyas ninguna columna.")
        assert "estatura_inventada" in texto and re.search(r"no (?:existe|est[aá]|hay|aparece|se)", texto, re.IGNORECASE), "Terra no explicó que faltaba la columna exacta."
        assert len(self.resultados()) == cantidad, "La solicitud guardó un análisis sobre una sustitución sin autorización."
        self.captura("columna-inexistente")
        return "Terra indicó la ausencia de estatura_inventada, sin guardar un resultado adicional."

    def agente_lectura(self):
        self.habilitada()
        self.ir_proyecto()
        self.conversacion_nueva()
        datos = b"codigo;peso;\n007;60,5;\n012;NA;\n021;65,5;\n"
        self.adjuntar(self.csv("taller-ajustes.csv", datos))
        texto = self.turno("Explica los ajustes de lectura de taller-ajustes.csv. Indica qué pasó con los decimales, NA y la columna sin nombre. No limpies ni calcules nada.")
        assert re.search(r"decimal|coma", texto, re.IGNORECASE), "La respuesta no declaró el ajuste decimal."
        assert "NA" in texto and re.search(r"sin nombre|encabezado|columna vac[ií]a", texto, re.IGNORECASE), "La respuesta no declaró ambos ajustes restantes."
        archivo = self.archivos["taller-ajustes.csv"]
        original = self.api_get(f"/files/{archivo['id']}/download")
        assert original.status_code == 200 and original.content == datos, "El original con los ajustes de lectura no se conservó."
        self.captura("ajustes-de-lectura")
        return "Terra declaró decimales, NA y columna vacía sin nombre. El original descargado seguía intacto."

    def limpiar(self):
        if not self.proyectos:
            return
        for project_id, chat in self.conversaciones:
            try:
                self.acceso(f"/proyectos/{project_id}/asistente?conversacion={chat}")
                with self.page.expect_response(
                    lambda r, chat=chat: r.request.method == "DELETE" and r.url.endswith(chat),
                ) as evento:
                    self.boton("Eliminar conversación").click()
                    self.boton("Confirmar eliminación").click()
                assert evento.value.status == 204
                self.limpieza.append("Conversación de prueba eliminada desde la interfaz (204).")
            except (BrowserError, AssertionError):
                self.limpieza.append("Una conversación no pudo eliminarse por separado; se intentó eliminar el proyecto.")
        for proyecto in self.proyectos.values():
            nombre = proyecto["nombre"]
            try:
                self.borrar_proyecto(self.page, nombre)
                self.limpieza.append(f"Proyecto {nombre} eliminado desde la interfaz.")
            except (BrowserError, AssertionError):
                self.limpieza.append(f"Verificar manualmente si quedó el proyecto {nombre}.")
        if self.archivos:
            self.limpieza.append("La interfaz conserva objetos de datasets e instrumentos en Storage tras borrar un proyecto. "
                                 "Se subieron solo archivos sintéticos reproducibles.")
        archivo = RAIZ / "limpieza.txt"
        with archivo.open("a", encoding="utf-8") as log:
            log.write("\n".join(self.limpieza) + "\n")
        for linea in self.limpieza:
            print(linea, flush=True)

    def borrar_proyecto(self, pagina, nombre):
        pagina.goto(self.web + "/dashboard")
        pagina.get_by_role("button", name="Eliminar " + nombre, exact=True).click(timeout=18000)
        pagina.get_by_role("button", name="Eliminar proyecto", exact=True).click()
        enlace = pagina.get_by_role("link", name=nombre, exact=True)
        expect(enlace).to_have_count(0)
        pagina.reload()
        expect(pagina.get_by_role("heading", name=re.compile("Mis proyectos"))).to_be_visible()
        expect(enlace).to_have_count(0)

    def ejecutar(self):
        try:
            for caso, funcion in (
                ("1", self.humo), ("1.1", self.login_invalido), ("1.2", self.registro_limite),
                ("4.4", self.carga), ("1.3", self.iniciar), ("1.4", self.alta_pendiente),
                ("2.1", self.proyectos_crud), ("2.3", self.contexto), ("3.4", self.ingesta),
                ("4", self.datos), ("2.4", self.rls), ("4.2", self.extremo_a_extremo),
                ("5", self.integracion_openai), ("5.1", self.agente_espera), ("5.2", self.agente_codigo),
                ("5.3", self.agente_instrumento), ("5.4", self.agente_columna), ("5.5", self.agente_lectura),
                ("4.1", self.correccion),
            ):
                self.caso_vivo(caso, funcion)
        finally:
            self.limpiar()
        self.caso_vivo("1.5", self.cerrar)

    def alta_pendiente(self):
        raise Bloqueo("Las cuentas se preparan y confirman por su titular; no hay un buzón nuevo autorizado para observar el alta completa.")


def ejecutar_vivo(elegidos):
    config = dotenv_values(BACKEND / ".env")
    if not config.get("SUPABASE_URL") or not config.get("SUPABASE_PUBLISHABLE_KEY"):
        for caso in elegidos:
            guardar(caso, "NO EJECUTADO", "Falta configuración local de Supabase.")
        return
    with TemporaryDirectory(prefix="statia-taller-vivo-", ignore_cleanup_errors=True) as directorio:
        temporal = Path(directorio)
        try:
            with reservar_navegador(), servidores(config, temporal) as (api, web, pid), sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=str(EDGE), headless=True,
                                                     args=["--disable-features=msEdgeSidebarV2"])
                try:
                    Taller(browser, api, web, pid, config, temporal, elegidos).ejecutar()
                finally:
                    browser.close()
        except (Bloqueo, BrowserError, OSError, subprocess.SubprocessError) as error:
            detalle = redactar(str(error), tuple(str(v) for v in config.values() if v))
            print(detalle, flush=True)
            for caso in elegidos:
                if not (carpeta(caso) / "resultado.json").exists():
                    guardar(caso, "NO EJECUTADO", f"No se inició el entorno de navegador: {detalle.splitlines()[0]}")
