"""Selenium y evidencias del despliegue. El perfil y las descargas son locales y privados."""

import base64
import io
import json
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import selenium
import websocket
from PIL import Image, ImageDraw, ImageFont
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

WEB = "https://app.statia.me"
PERFIL = Path.home() / ".statia-qa" / "perfil"
FPS = 8
CON_IA = frozenset({"2.19", "2.20", "4.2", "4.13", "4.22"})


def driver(descargas=None):
    navegador = os.environ.get("STATIA_QA_BROWSER", "edge")
    if navegador not in ("edge", "chrome"):
        raise ValueError("STATIA_QA_BROWSER debe ser edge o chrome.")
    opciones = webdriver.EdgeOptions() if navegador == "edge" else webdriver.ChromeOptions()
    opciones.add_argument(f"--user-data-dir={PERFIL}")
    opciones.add_argument("--window-size=1280,720")
    opciones.add_argument("--lang=es-PE")
    opciones.add_experimental_option("prefs", {
        "intl.accept_languages": "es-PE,es",
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False,
        **({"download.default_directory": str(descargas), "download.prompt_for_download": False}
           if descargas else {}),
    })
    instancia = (webdriver.Edge if navegador == "edge" else webdriver.Chrome)(options=opciones)
    instancia.set_window_size(1280, 720)
    instancia.set_page_load_timeout(90)
    return instancia


def esperar(d, condicion, segundos=60, mensaje="La condición no se cumplió"):
    return WebDriverWait(d, segundos, poll_frequency=0.25).until(condicion, mensaje)


def boton(texto):
    return By.XPATH, f"//button[normalize-space(.)={json.dumps(texto, ensure_ascii=False)}]"


def texto_visible(d, selector, texto, segundos=60):
    return esperar(d, EC.text_to_be_present_in_element(selector, texto), segundos,
                   f"No apareció el texto esperado en {selector[1]}")


def panel(d, segundos=60):
    return texto_visible(d, (By.CSS_SELECTOR, "h1"), "Mis proyectos", segundos)


def mascara(nombre):
    # Se instala también antes del primer render de cada documento. Los proyectos
    # ajenos a la ejecución quedan ocultos incluso mientras carga React.
    return r"""
    (() => {
      const nombre = %s;
      function proteger() {
        if (!document.documentElement) return;
        if (!document.getElementById('qa-privacidad')) {
          const style = document.createElement('style');
          style.id = 'qa-privacidad';
          style.textContent = `
            .sidebar-user > span, .user-email, .user-menu .avatar,
            html:not([data-qa-manual]) input[type=email],
            html:not([data-qa-manual]) input[type=password] { visibility:hidden!important }
            .project-card:not([data-qa-propio]) { visibility:hidden!important }
            [data-qa-privado] { visibility:hidden!important }
          `;
          document.documentElement.appendChild(style);
        }
        for (const card of document.querySelectorAll('.project-card')) {
          if (card.querySelector('h2')?.textContent.trim() === nombre) {
            if (!card.hasAttribute('data-qa-propio')) card.setAttribute('data-qa-propio', '');
          }
        }
        for (const el of document.querySelectorAll('p, span, strong, small, td, [role=alert]')) {
          if (el.children.length === 0 &&
              /[\w.+-]+@[\w.-]+\.[a-z]{2,}|eyJ[\w-]+\.[\w-]+\.[\w-]+|sk-(?:proj-)?[\w-]{16,}/i.test(el.textContent)) {
            el.setAttribute('data-qa-privado', '');
          }
        }
      }
      proteger();
      new MutationObserver(proteger).observe(document, {subtree:true, childList:true});
    })();
    """ % json.dumps(nombre)


class Canal:
    """CDP de la pestaña de pruebas: recibe los cuadros y controla los turnos sin leer sesiones."""

    def __init__(self, d, caso):
        self.permitidos = (["diagnóstico", "corrección"] if caso == "4.13" else
                           ["files_ready", "message"] if caso in CON_IA else [])
        self.bloqueados = []
        self.enviados = []
        self.conversacion = None
        self.cuadro = None
        self.activo = False
        self.error = None
        self.cerrado = threading.Event()
        self.lock = threading.Lock()
        self.respuestas = {}
        self.esperadas = set()
        self.secuencia = 0
        direccion = d.capabilities.get("ms:edgeOptions", d.capabilities.get("goog:chromeOptions"))["debuggerAddress"]
        with urllib.request.urlopen(f"http://{direccion}/json/list", timeout=10) as respuesta:
            paginas = json.load(respuesta)
        destino = next(p for p in paginas if p["id"] == d.current_window_handle)
        url = destino["webSocketDebuggerUrl"].replace("://localhost:", "://127.0.0.1:")
        self.ws = websocket.create_connection(url, timeout=10, suppress_origin=True,
                                              http_no_proxy=["127.0.0.1", "localhost"])
        self.ws.settimeout(2)
        self.hilo = threading.Thread(target=self.recibir, daemon=True)
        self.hilo.start()
        self.orden("Page.enable")
        self.orden("Fetch.enable", {"patterns": [
            {"urlPattern": "https://api.statia.me/*/turns", "requestStage": "Request"},
            {"urlPattern": "https://api.statia.me/*/dataset-correction*", "requestStage": "Request"},
            {"urlPattern": "https://api.statia.me/*/conversations/*", "requestStage": "Request"},
        ]})

    def enviar(self, metodo, parametros=None, espera=False):
        with self.lock:
            self.secuencia += 1
            numero = self.secuencia
            if espera:
                self.esperadas.add(numero)
            self.ws.send(json.dumps({"id": numero, "method": metodo, "params": parametros or {}}))
            return numero

    def orden(self, metodo, parametros=None):
        numero = self.enviar(metodo, parametros, espera=True)
        respuesta = WebDriverWait(self, 15, .05).until(lambda c: c.respuestas.pop(numero, None),
                                                       f"CDP no respondió a {metodo}")
        if "error" in respuesta:
            raise RuntimeError(f"CDP rechazó {metodo}.")

    def recibir(self):
        try:
            while not self.cerrado.is_set():
                try:
                    evento = json.loads(self.ws.recv())
                except websocket.WebSocketTimeoutException:
                    continue
                metodo = evento.get("method")
                datos = evento.get("params", {})
                if metodo == "Page.screencastFrame":
                    if self.activo:
                        self.cuadro = base64.b64decode(datos["data"])
                    self.enviar("Page.screencastFrameAck", {"sessionId": datos["sessionId"]})
                elif metodo == "Fetch.requestPaused":
                    solicitud = datos["request"]
                    ruta = urlsplit(solicitud["url"]).path
                    turno = ruta.endswith("/turns")
                    correccion = "/dataset-correction" in ruta
                    if solicitud["method"] == "PATCH" and "/conversations/" in ruta:
                        identificador = ruta.rsplit("/", 1)[-1]
                        if len(identificador) == 36:
                            self.conversacion = identificador
                    post = solicitud["method"] == "POST"
                    accion = "corrección" if ruta.endswith("/corrections") else (
                        "diagnóstico" if ruta.endswith("/dataset-correction") else "desconocida")
                    if turno:
                        try:
                            accion = json.loads(solicitud.get("postData", "{}")).get("action", "desconocida")
                        except ValueError:
                            accion = "desconocida"
                    local = accion in {"new_files", "instrument_no", "instrument_yes", "instruments_done"}
                    proveedor = post and (turno or correccion)
                    permiso = not proveedor or local or accion in self.permitidos
                    if proveedor and not local:
                        (self.enviados if permiso else self.bloqueados).append(accion)
                        if permiso:
                            self.permitidos.remove(accion)
                    self.enviar("Fetch.continueRequest" if permiso else "Fetch.failRequest",
                                {"requestId": datos["requestId"], **({} if permiso else {"errorReason": "BlockedByClient"})})
                elif evento.get("id") in self.esperadas:
                    self.esperadas.discard(evento["id"])
                    self.respuestas[evento["id"]] = evento
        except Exception as fallo:
            if not self.cerrado.is_set():
                self.error = type(fallo).__name__

    def reanudar(self):
        self.cuadro = None
        self.activo = True
        self.orden("Page.startScreencast", {"format": "jpeg", "quality": 75, "maxWidth": 1280,
                                            "maxHeight": 720, "everyNthFrame": 1})

    def pausar(self):
        self.activo = False
        self.cuadro = None
        self.orden("Page.stopScreencast")

    def cerrar(self):
        self.cerrado.set()
        self.ws.close()
        self.hilo.join(timeout=5)


class Video:
    def __init__(self, canal, ruta, caso):
        self.canal, self.ruta, self.caso = canal, ruta, caso
        self.paso = "Inicio"
        self.cerrado = threading.Event()
        self.cuadros = 0
        self.error = None
        self.ffmpeg = subprocess.Popen(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS),
             "-vcodec", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "28",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(ruta)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.hilo = threading.Thread(target=self.grabar, daemon=True)
        self.hilo.start()

    def grabar(self):
        try:
            try:
                fuente = ImageFont.truetype("arial.ttf", 23)
            except OSError:
                fuente = ImageFont.load_default(size=23)
            while not self.cerrado.wait(1 / FPS):
                cuadro = self.canal.cuadro
                if not self.canal.activo or cuadro is None:
                    continue
                imagen = Image.open(io.BytesIO(cuadro)).convert("RGB")
                imagen.thumbnail((1280, 680))
                lienzo = Image.new("RGB", (1280, 720), "#151321")
                lienzo.paste(imagen, ((1280 - imagen.width) // 2, 40))
                ImageDraw.Draw(lienzo).text((12, 6), f"Statia · {self.caso} · {self.paso}", font=fuente, fill="white")
                salida = io.BytesIO()
                lienzo.save(salida, "JPEG", quality=80)
                self.ffmpeg.stdin.write(salida.getvalue())
                self.cuadros += 1
        except Exception as fallo:
            self.error = type(fallo).__name__

    def cerrar(self):
        self.cerrado.set()
        self.hilo.join(timeout=10)
        self.ffmpeg.stdin.close()
        codigo = self.ffmpeg.wait(timeout=90)
        if codigo or not self.cuadros:
            self.ruta.unlink(missing_ok=True)
            raise RuntimeError("No se pudo completar el screencast CDP.")
        return {"video_bytes": self.ruta.stat().st_size, "video_segundos": self.cuadros / FPS,
                "video_cuadros": self.cuadros, "video_fps": FPS,
                "video_incompleto": bool(self.error or self.canal.error)}


def versiones(d):
    return {"selenium": selenium.__version__, "navegador": d.capabilities["browserName"],
            "version_navegador": d.capabilities["browserVersion"], "python": sys.version.split()[0],
            "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0]}
