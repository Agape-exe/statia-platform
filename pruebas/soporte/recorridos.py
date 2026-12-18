"""Recorridos Selenium de los nueve casos E2E sobre los servicios publicados."""

import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select

from soporte import sinteticos as datos
from soporte.navegador import CON_IA, WEB, Canal, Video, boton, driver, esperar, mascara, panel, texto_visible, versiones
from soporte.registro import carpeta


class Caso:
    def __init__(self, ident, raiz):
        self.ident, self.raiz = ident, raiz
        self.nombre = f"QA-E2E-{ident}-{uuid4().hex[:10]}"
        self.criterios, self.lineas = [], []
        self.d = None
        self.canal = None
        self.video = None
        self.proyecto = False
        self.correccion = False
        self.manual = []
        self.metricas = {}
        self.paso = "Preparar navegador"

    def anota(self, texto):
        self.lineas.append(texto)
        print(texto, flush=True)

    def paso_a(self, texto):
        self.paso = texto
        if self.video:
            self.video.paso = texto
        self.anota(texto)

    def exige(self, criterio, cumple):
        self.criterios.append((criterio, bool(cumple)))
        self.anota(("CUMPLE: " if cumple else "NO CUMPLE: ") + criterio)
        if cumple and self.video and self.canal.activo and self.canal.cuadro is not None and not self.canal.error:
            cuadros = self.video.cuadros
            self.video.paso = self.paso + (" · cumple" if cumple else " · falla")
            esperar(self.d, lambda _: self.video.cuadros >= cuadros + 4, 5,
                    "No se registró la comprobación en video")

    def visible(self, selector, segundos=60):
        return esperar(self.d, EC.visibility_of_element_located(selector), segundos,
                       f"No se mostró {selector[1]}")

    def css(self, selector, segundos=60):
        return self.visible((By.CSS_SELECTOR, selector), segundos)

    def clic(self, selector, segundos=60):
        esperar(self.d, EC.element_to_be_clickable(selector), segundos,
                f"No se habilitó {selector[1]}").click()

    def pulsa(self, texto, segundos=60):
        self.clic(boton(texto), segundos)

    def texto(self, selector, valor, segundos=60):
        return texto_visible(self.d, (By.CSS_SELECTOR, selector), valor, segundos)

    def rellena(self, selector, valor):
        campo = self.css(selector)
        campo.clear()
        campo.send_keys(valor)

    def ir(self, ruta):
        self.d.get(WEB + ruta)
        self.css("body")

    def modulo(self, nombre):
        self.clic((By.LINK_TEXT, nombre))

    def reanuda(self):
        self.d.execute_script("document.documentElement.removeAttribute('data-qa-manual')")
        self.d.execute_script(mascara(self.nombre))
        esperar(self.d, lambda d: d.execute_script("return !!document.getElementById('qa-privacidad')"))
        self.canal.reanudar()
        esperar(self.d, lambda _: self.canal.cuadro is not None, 15, "CDP no entregó cuadros")

    def pausa(self, aviso):
        if self.canal.activo:
            self.canal.pausar()
        self.manual.append(aviso)
        self.anota("INTERVENCIÓN MANUAL (sin grabación): " + aviso)
        self.d.execute_script("document.documentElement.setAttribute('data-qa-manual','')")

    def iniciar(self):
        self.d = driver(self.raiz / "descargas")
        self.metricas.update(versiones(self.d))
        self.anota("Versiones: " + json.dumps(self.metricas, ensure_ascii=False))
        self.canal = Canal(self.d, self.ident)
        if self.ident == "1.4" and "--omitir-alta" in sys.argv:
            self.d.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": mascara(self.nombre)})
            self.ir("/registro")
            esperar(self.d, lambda d: d.find_elements(By.CSS_SELECTOR, ".auth-card, .dashboard"))
            if self.d.find_elements(By.CSS_SELECTOR, ".dashboard"):
                self.clic((By.CSS_SELECTOR, "button[title='Cerrar sesión']"))
                esperar(self.d, lambda d: "/login" in (d.current_url or ""))
                self.ir("/registro")
            self.css(".auth-card")
            self.video = Video(self.canal, self.raiz / "video.mp4", self.ident)
            self.paso_a("Registro omitido por decisión de la propietaria")
            self.reanuda()
            esperar(self.d, lambda _: self.video.cuadros >= 16, 15)
            return
        self.ir("/dashboard")
        esperar(self.d, lambda d: "/login" in (d.current_url or "") or
                any("Mis proyectos" in e.text for e in d.find_elements(By.CSS_SELECTOR, "h1")))
        if "/login" in (self.d.current_url or ""):
            self.manual.append("Restaurar la sesión de la cuenta de pruebas antes del recorrido.")
            self.anota("INTERVENCIÓN MANUAL (sin grabación): Inicia sesión y deja abierta esta pestaña.")
            panel(self.d, 900)
        else:
            panel(self.d)
        self.d.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": mascara(self.nombre)})
        self.d.execute_script(mascara(self.nombre))
        self.video = Video(self.canal, self.raiz / "video.mp4", self.ident)
        self.paso_a("Abrir panel de proyectos")
        self.reanuda()

    def crear(self, tipo):
        self.paso_a("Crear proyecto sintético " + ("de tesis" if tipo == "thesis" else "general"))
        self.ir("/dashboard")
        panel(self.d)
        self.clic((By.XPATH, "//button[normalize-space(.)='Nuevo proyecto' or normalize-space(.)='Crear mi primer proyecto']"))
        self.rellena(".project-form input[maxlength='120']", self.nombre)
        self.clic((By.CSS_SELECTOR, f"input[value='{tipo}']"))
        self.proyecto = True  # El alta podría persistir aunque la navegación falle.
        self.pulsa("Crear proyecto")
        esperar(self.d, lambda d: "/proyectos/" in d.current_url)
        self.css(".chat-panel")

    def conversacion(self, tesis=False):
        self.paso_a("Abrir conversación nueva")
        self.css(".chat-panel")
        self.clic((By.XPATH, "//button[normalize-space(.)='Crear conversación' or @aria-label='Nueva conversación']"))
        self.css(".transcript")
        if tesis:
            self.paso_a("Elegir No tengo instrumento")
            self.pulsa("No tengo instrumento")
            self.css(".composer-input-row textarea")
        self.paso_a("Renombrar conversación sintética")
        self.clic((By.CSS_SELECTOR, "button[aria-label='Renombrar conversación']"))
        self.rellena("dialog[open] input", self.nombre)
        self.pulsa("Guardar título")
        self.css(f"button[aria-label='Abrir conversación: {self.nombre}'][aria-current=page]")
        esperar(self.d, lambda _: self.canal.conversacion, 10, "No se observó la conversación renombrada")
        return self.d.current_url.split("?")[0] + "?conversacion=" + self.canal.conversacion

    def adjuntar(self, archivo):
        self.paso_a("Adjuntar archivo sintético " + archivo.name)
        selector = (By.CSS_SELECTOR, "input[aria-label='Archivos para adjuntar']")
        esperar(self.d, EC.presence_of_element_located(selector)).send_keys(str(archivo))
        self.texto(".transcript", archivo.name, 180)
        if self.ident in CON_IA:
            esperar(self.d, lambda d: "files_ready" in self.canal.enviados, 240, "No se inició la descripción")
            self.css("textarea:not([disabled])", 300)
        else:
            esperar(self.d, lambda d: "files_ready" in self.canal.bloqueados, 240,
                    "No se observó el bloqueo del turno automático")

    def analizar(self, pregunta):
        self.paso_a("Enviar solicitud de análisis verificable")
        self.rellena(".composer-input-row textarea", pregunta)
        self.clic((By.CSS_SELECTOR, "button[aria-label=Enviar]"))
        self.css(".chat-message.assistant .chat-result table", 420)

    def descargar(self, sufijo, accion):
        ruta = self.raiz / "descargas"
        antes = set(ruta.iterdir())
        accion()
        return esperar(self.d, lambda _: next((p for p in ruta.glob(f"*{sufijo}") if p not in antes and
                                                p.is_file() and p.stat().st_size > 0), None), 120,
                       f"No terminó la descarga {sufijo}")

    def resultados(self):
        self.paso_a("Abrir análisis guardado en Resultados")
        self.modulo("Resultados")
        self.clic((By.CSS_SELECTOR, ".chat-result-item > button"))
        self.css(".chat-result-item table", 90)
        return self.descargar(".zip", lambda: self.pulsa("Descargar todo (ZIP)"))

    def limpiar(self):
        if not self.proyecto:
            if self.ident == "1.4":
                if "--omitir-alta" in sys.argv:
                    return "No se creó una cuenta ni un proyecto en este recorrido."
                return ("No se crearon proyectos. El registro creó una cuenta de prueba; la interfaz no ofrece "
                        "eliminación de la cuenta. La propietaria puede conservarla o solicitar su baja.")
            return "No se crearon proyectos."
        self.paso_a("Eliminar proyecto sintético y comprobar ausencia")
        revision_descartada = True
        if self.correccion:
            try:
                self.modulo("Corregir dataset")
                esperar(self.d, lambda d: d.find_elements(By.CSS_SELECTOR, ".file-drop, .correction-file"))
                if self.d.find_elements(By.CSS_SELECTOR, ".correction-file"):
                    self.clic((By.XPATH, "//button[normalize-space(.)='Revisar otro archivo' or normalize-space(.)='Cancelar']"))
                    self.css(".file-drop")
            except Exception:
                revision_descartada = False
        self.ir("/dashboard")
        panel(self.d)
        self.clic((By.CSS_SELECTOR, f"button[aria-label='Eliminar {self.nombre}']"))
        self.pulsa("Eliminar proyecto")
        selector = (By.CSS_SELECTOR, f"button[aria-label='Eliminar {self.nombre}']")
        esperar(self.d, EC.invisibility_of_element_located(selector), 120)
        self.d.refresh()
        panel(self.d)
        self.visible((By.XPATH, "//button[normalize-space(.)='Nuevo proyecto' or normalize-space(.)='Crear mi primer proyecto']"))
        esperar(self.d, lambda d: not d.find_elements(*selector))
        if not revision_descartada:
            self.exige("Se descartó la revisión de corrección", False)
            return "Proyecto eliminado y ausencia verificada; no se verificó el descarte de la revisión."
        return "Proyecto sintético eliminado mediante la interfaz; no figura después de recargar."


def alta(c):
    if "--omitir-alta" in sys.argv:
        c.anota("La propietaria pidió omitir el alta y la confirmación de una cuenta nueva.")
        c.canal.pausar()
        c.ir("/login")
        c.pausa("Restaura la sesión principal para los casos restantes y deja esta pestaña abierta.")
        panel(c.d, 900)
        c.reanuda()
        c.paso_a("Sesión principal restaurada")
        return
    c.paso_a("Cerrar sesión principal y abrir registro")
    c.clic((By.CSS_SELECTOR, "button[title='Cerrar sesión']"))
    esperar(c.d, lambda d: "/login" in d.current_url)
    c.ir("/registro")
    c.css(".auth-card")
    c.paso_a("Registro de una cuenta nueva")
    c.pausa("Escribe tú misma los datos de una cuenta nueva y pulsa Crear cuenta. Deja esta pestaña abierta.")
    c.texto(".auth-card", "Revisa tu correo para confirmar la cuenta", 900)
    c.exige("El registro avisa que hay que confirmar el correo", True)
    c.paso_a("Aviso de confirmación mostrado")
    anteriores = c.video.cuadros
    c.reanuda()
    # Se espera al menos un cuadro nuevo del aviso antes de la segunda intervención.
    esperar(c.d, lambda _: c.video.cuadros >= anteriores + 4)
    c.pausa("Abre personalmente el enlace de confirmación del correo. Vuelve a esta pestaña, "
            "pulsa Inicia sesión e ingresa con la cuenta nueva. Deja la pestaña abierta.")
    panel(c.d, 1200)
    c.reanuda()
    c.exige("La titular confirma la cuenta desde el enlace recibido", True)
    c.exige("Puede iniciar sesión y abrir el panel de proyectos", True)
    c.paso_a("Panel de la nueva cuenta")
    c.css(".dashboard")
    c.texto(".dashboard", "Un nuevo espacio para tus ideas")
    c.exige("La cuenta nueva tiene el panel sin proyectos", True)
    c.canal.pausar()
    c.clic((By.CSS_SELECTOR, "button[title='Cerrar sesión']"))
    esperar(c.d, lambda d: "/login" in (d.current_url or ""))
    c.pausa("Vuelve a ingresar con la cuenta principal de pruebas y deja abierta la pestaña. La cuenta nueva queda sin proyectos.")
    panel(c.d, 900)
    c.reanuda()


def retomar(c):
    c.crear("general")
    enlace = c.conversacion()
    # El enlace se toma del navegador; no se guarda ni se imprime.
    if "?conversacion=" not in enlace:
        raise RuntimeError("No se observó el enlace directo de la conversación.")
    mensajes = c.css(".transcript").text
    c.paso_a("Cerrar sesión y abrir enlace privado")
    c.clic((By.CSS_SELECTOR, "button[aria-label='Cerrar sesión']"))
    esperar(c.d, lambda d: "/login" in d.current_url)
    c.d.get(enlace)
    esperar(c.d, lambda d: "/login" in d.current_url)
    c.exige("El enlace privado queda protegido tras salir", not c.d.find_elements(By.CSS_SELECTOR, ".transcript"))
    c.pausa("Inicia sesión personalmente con la cuenta principal de pruebas. Deja esta misma pestaña abierta.")
    esperar(c.d, lambda d: (d.current_url or "").startswith(WEB) and "/login" not in d.current_url, 900)
    c.d.get(enlace)
    c.css(f"button[aria-label='Abrir conversación: {c.nombre}'][aria-current=page]")
    c.reanuda()
    c.paso_a("Recuperar la conversación y sus mensajes")
    c.exige("Al entrar de nuevo, la conversación vuelve con su título y mensajes",
            c.css(".transcript").text == mensajes)


def sin_instrumento(c):
    archivo = datos.sin_instrumento(c.raiz / "sin-instrumento-qa.csv")
    c.crear("thesis")
    c.conversacion(tesis=True)
    c.adjuntar(archivo)
    c.exige("La conversación contiene un dataset listo y cero instrumentos",
            len(c.d.find_elements(By.CSS_SELECTOR, ".transcript .file-chip")) == 1)
    c.paso_a("Consultar los tres registros originales en Datos")
    c.modulo("Datos")
    c.texto("[aria-label='Archivos del proyecto']", "Dataset · CSV")
    c.pulsa("Ver datos")
    c.texto(".original-rows", "Filas 1–3 de 3")
    c.exige("Datos permite abrir sus tres registros y dos columnas",
            filas_tabla(c, ".original-rows table") == [["1", "10"], ["2", "20"], ["3", "30"]] and
            "2 columnas" in c.css(".original-rows").text and
            len(c.d.find_elements(By.CSS_SELECTOR, ".project-file")) == 1)
    c.exige("No se envía ningún turno al proveedor",
            not c.canal.enviados and "files_ready" in c.canal.bloqueados)


def filas_tabla(c, selector):
    return [[celda.text for celda in fila.find_elements(By.CSS_SELECTOR, "td")]
            for fila in c.d.find_elements(By.CSS_SELECTOR, selector + " tbody tr")]


def multihoja(c):
    archivo = datos.libro_xls(c.raiz / "libro-qa.xls", hojas=2, filas=3)
    c.crear("general")
    c.conversacion()
    c.adjuntar(archivo)
    c.modulo("Datos")
    for momento in ("antes", "después"):
        c.paso_a(f"Consultar Hoja2 {momento} de recargar")
        c.pulsa("Ver datos")
        selector = c.css(".exploration-sheet select")
        Select(selector).select_by_visible_text("Hoja1")
        c.texto(".original-rows", "Hoja: Hoja1")
        primera = filas_tabla(c, ".original-rows table")
        Select(c.css(".exploration-sheet select")).select_by_visible_text("Hoja2")
        c.texto(".original-rows", "Hoja: Hoja2")
        segunda = filas_tabla(c, ".original-rows table")
        c.exige(f"La segunda hoja se puede consultar {momento} de recargar",
                len(primera) == len(segunda) == 3 and [r[-1] for r in primera] == ["11", "12", "13"] and
                [r[-1] for r in segunda] == ["21", "22", "23"])
        if momento == "antes":
            c.d.refresh()
    c.paso_a("Descargar y comparar el libro original")
    copia = c.descargar(".xls", lambda: c.pulsa("Descargar original"))
    c.exige("La descarga conserva el original exacto", copia.read_bytes() == archivo.read_bytes())
    c.exige("No se envía ningún turno al proveedor", not c.canal.enviados)


def zip_datos(ruta):
    with zipfile.ZipFile(ruta) as z:
        return {nombre: z.read(nombre) for nombre in z.namelist()}


def tablas(zip_):
    return [list(csv.reader(v.decode("utf-8-sig").splitlines())) for n, v in zip_.items() if n.endswith(".csv")]


def valor(tablas_, patron, esperado, tolerancia=1e-8):
    for tabla in tablas_:
        for fila in tabla:
            for i, celda in enumerate(fila[:-1]):
                if re.search(patron, celda, re.I):
                    try:
                        if math.isclose(float(fila[i + 1]), esperado, rel_tol=0, abs_tol=tolerancia):
                            return True
                    except ValueError:
                        pass
        if tabla and len(tabla) > 1:
            for i, celda in enumerate(tabla[0]):
                if re.search(patron, celda, re.I):
                    for fila in tabla[1:]:
                        try:
                            if math.isclose(float(fila[i]), esperado, rel_tol=0, abs_tol=tolerancia):
                                return True
                        except (ValueError, IndexError):
                            pass
    return False


def frecuencias(c):
    archivo = datos.encuesta(c.raiz / "encuesta.tsv")
    c.crear("general")
    c.exige("Se presenta el modo general", "Dataset general" in c.css(".sidebar-project").text)
    c.conversacion(tesis=True)
    c.adjuntar(archivo)
    c.analizar("Calcula frecuencias absolutas de distrito, conserva las seis categorías exactas sin unificar; "
               "NA es texto. Incluye una tabla de categorías y otra de válidos y ausentes.")
    zip_ = zip_datos(c.resultados())
    esperado = Counter(r["distrito"] for r in csv.DictReader(archivo.open(encoding="utf-8"), delimiter="\t"))
    reales = {}
    for tabla in tablas(zip_):
        for fila in tabla[1:]:
            if len(fila) >= 2 and fila[0] in esperado:
                try:
                    reales[fila[0]] = int(float(fila[1]))
                except ValueError:
                    pass
    c.exige("Las frecuencias guardadas coinciden con el recuento independiente del archivo", reales == esperado)
    c.anota(f"Frecuencias independientes: {dict(esperado)}. Frecuencias del CSV exportado: {reales}.")
    c.exige("El análisis se recupera desde Resultados", bool(tablas(zip_)))
    c.exige("60 válidos y 0 ausentes", valor(tablas(zip_), "válid", 60) and valor(tablas(zip_), "ausent|perdid", 0))


def tesis(c):
    import pyreadstat

    archivo = datos.encuesta(c.raiz / "encuesta.sav")
    c.crear("thesis")
    titulo = "Estudio sintético de edades para verificación metodológica"
    c.paso_a("Guardar título metodológico en Contexto")
    c.modulo("Contexto")
    c.rellena(".context-form textarea.one-line", titulo)
    c.pulsa("Revisar antes de guardar")
    c.pulsa("Confirmar y guardar contexto")
    c.texto(".context-actions", "Sin cambios pendientes")
    c.d.refresh()
    c.exige("Contexto conserva el título guardado", c.css(".context-form textarea.one-line").get_attribute("value") == titulo)
    c.modulo("Asistente")
    c.conversacion(tesis=True)
    c.adjuntar(archivo)
    c.analizar("Indica el título de investigación guardado como referencia y calcula edad: media, "
               "número válido y perdidos declarados de SPSS, en una tabla.")
    c.exige("El chat usa el título guardado como referencia", titulo.casefold() in c.css(".transcript").text.casefold())
    zip_ = zip_datos(c.resultados())
    tabla, _ = pyreadstat.read_sav(str(archivo))
    ts = tablas(zip_)
    c.anota(f"Oráculo SAV: válidos {tabla.edad.count()}, perdidos {tabla.edad.isna().sum()}, media {tabla.edad.mean():.12f}.")
    c.exige("La tabla declara 58 válidos y 2 perdidos", valor(ts, "número|válid|^n$", 58) and valor(ts, "perdid|exclu", 2))
    c.exige("La media coincide con la lectura independiente", valor(ts, "media", tabla.edad.mean(), .000001))
    c.exige("El análisis queda enlazado a la conversación con 58 usados y 2 excluidos",
            bool(c.d.find_elements(By.CSS_SELECTOR, ".chat-result-item a[href*='conversacion=']")) and
            "58 usados y 2 excluidos" in c.css(".chat-result-item").text)


def descriptivos(c):
    archivo = datos.descriptivo(c.raiz / "descriptivo.csv")
    c.crear("general")
    c.conversacion(tesis=True)
    c.adjuntar(archivo)
    c.analizar("Usa solo los cuatro primeros IDs (1 a 4). Calcula media y número de observaciones de puntaje. "
               "Muestra tabla de descriptivos e histograma de puntaje.")
    c.exige("La respuesta incluye una tabla respaldada",
            bool(c.d.find_elements(By.CSS_SELECTOR, ".chat-message.assistant .chat-result table")))
    c.paso_a("Comprobar histograma visible en el chat")
    imagen = c.css(".chat-message.assistant .statistical-chart img", 90)
    esperar(c.d, lambda d: d.execute_script("return arguments[0].complete && arguments[0].naturalWidth > 0", imagen))
    c.d.execute_script("arguments[0].scrollIntoView({block:'center'})", imagen)
    titulo = imagen.get_attribute("alt").casefold()
    mensaje = imagen.find_element(By.XPATH, "ancestor::article[contains(@class,'chat-message')]")
    c.exige("Se muestra el histograma", "histograma" in (titulo + " " + mensaje.text.casefold()) and
            "puntaje" in titulo)
    zip_ = zip_datos(c.resultados())
    ts = tablas(zip_)
    c.anota("Oráculo CSV: cuatro observaciones (10, 20, 30, 40), media 25.")
    c.exige("La media es 25 con 4 observaciones", valor(ts, "media", 25) and valor(ts, "número|válid|^n$", 4))
    c.exige("Resultados recupera el registro de la conversación",
            bool(c.d.find_elements(By.CSS_SELECTOR, ".chat-result-item a[href*='conversacion=']")))
    c.exige("El ZIP contiene CSV, PNG válido y resumen", bool(ts) and
            any(n.endswith(".png") and v.startswith(b"\x89PNG\r\n\x1a\n") for n, v in zip_.items()) and
            any(n.endswith("resumen.md") and v.strip() for n, v in zip_.items()))
    return archivo


def corregir(c):
    import openpyxl
    import pyreadstat

    archivo = datos.encuesta(c.raiz / "encuesta.sav")
    huella = hashlib.sha256(archivo.read_bytes()).digest()
    c.crear("general")
    c.paso_a("Diagnosticar SAV sintético")
    c.modulo("Corregir dataset")
    c.correccion = True
    esperar(c.d, EC.presence_of_element_located((By.CSS_SELECTOR, ".file-drop input"))).send_keys(str(archivo))
    c.css(".correction-form", 420)
    c.paso_a("Solicitar únicamente el reemplazo de distrito")
    c.rellena(".correction-form textarea", "En distrito cambia únicamente Arequipa; sur por Arequipa Sur. Conserva lo demás.")
    c.pulsa("Corregir")
    copia = c.descargar(".xlsx", lambda: c.pulsa("Descargar archivo corregido", 420))
    libro = openpyxl.load_workbook(copia, read_only=True, data_only=True)
    c.exige("Se descarga una copia XLSX con hojas Datos y Etiquetas", {"Datos", "Etiquetas"} <= set(libro.sheetnames))
    filas = list(libro["Datos"].values)
    original, meta = pyreadstat.read_sav(str(archivo), user_missing=True)
    esperado = original.copy()
    esperado["distrito"] = esperado["distrito"].replace({"Arequipa; sur": "Arequipa Sur"})
    c.anota(f"Oráculo SAV: {len(esperado)} registros; {int((original.distrito != esperado.distrito).sum())} cambios esperados.")
    c.exige("Cambia solo lo pedido (23 celdas)", filas[0] == tuple(esperado.columns) and
            filas[1:] == list(esperado.itertuples(index=False, name=None)) and
            int((original.distrito != esperado.distrito).sum()) == 23)
    etiquetas = list(libro["Etiquetas"].values)
    cadena = " ".join(str(celda) for fila in etiquetas for celda in fila)
    c.exige("La copia lleva las etiquetas y los perdidos declarados",
            all(str(n) in cadena for n in (9, 99, -1)) and
            all(etiqueta in cadena for etiquetas_ in meta.variable_value_labels.values() for etiqueta in etiquetas_.values()))
    libro.close()
    c.exige("El original queda intacto", hashlib.sha256(archivo.read_bytes()).digest() == huella)


def notebook(c):
    from soporte.cuaderno import IMAGEN

    archivo = descriptivos(c)
    c.paso_a("Descargar notebook de la conversación")
    c.modulo("Notebooks")
    c.clic((By.CSS_SELECTOR, ".chat-result-item > button"))
    nb = c.descargar(".ipynb", lambda: c.pulsa("Descargar notebook (.ipynb)"))
    ejecucion = c.raiz / "aislado"
    ejecucion.mkdir()
    shutil.copy(archivo, ejecucion / archivo.name)
    shutil.copy(nb, ejecucion / "notebook.ipynb")
    c.paso_a("Ejecutar notebook fuera de Statia en Docker")
    (ejecucion / "ejecutar.py").write_text(
        "import nbformat\nfrom nbclient import NotebookClient\n"
        "libro = nbformat.read('notebook.ipynb', as_version=4)\n"
        "NotebookClient(libro, timeout=900, kernel_name='python3').execute()\n", encoding="utf-8")
    orden = "pip install -q nbclient nbformat ipykernel && python ejecutar.py"
    proceso = subprocess.run(["docker", "run", "--rm", "-v", f"{ejecucion}:/trabajo", "-w", "/trabajo",
                              IMAGEN, "sh", "-c", orden], capture_output=True, timeout=2400)
    resultado = ejecucion / "resultados.zip"
    c.exige("El notebook termina fuera de Statia sin credenciales", proceso.returncode == 0 and resultado.is_file())
    if resultado.is_file():
        exportado = zip_datos(resultado)
        ts = tablas(exportado)
        media_y_n = valor(ts, "media", 25) and valor(ts, "número|válid|^n$", 4)
        png = any(n.endswith(".png") and v.startswith(b"\x89PNG\r\n\x1a\n") for n, v in exportado.items())
        c.anota(f"Notebook externo: comprobación media 25 y n=4 {media_y_n}; PNG válido {png}.")
        c.exige("n = 4 y media 25 (tolerancia 1e-8)", media_y_n)
        c.exige("Genera un histograma PNG válido y un ZIP recalculado", png)
    else:
        c.exige("n = 4 y media 25 (tolerancia 1e-8)", False)
        c.exige("Genera un histograma PNG válido y un ZIP recalculado", False)


RECORRIDOS = {"1.4": alta, "1.18": retomar, "2.19": frecuencias, "2.20": tesis,
              "3.20": sin_instrumento, "4.2": descriptivos, "4.13": corregir, "4.14": multihoja, "4.22": notebook}


def ejecutar(ident):
    if ident in CON_IA and "--autorizo-openai" not in sys.argv:
        return None
    with TemporaryDirectory(prefix="statia-e2e-") as temporal:
        raiz = Path(temporal)
        (raiz / "descargas").mkdir()
        c = Caso(ident, raiz)
        c.anota(f"Ejecución Selenium: {c.nombre}")
        evidencia = []
        limpieza = "No se inició el navegador."
        try:
            c.iniciar()
            RECORRIDOS[ident](c)
        except (Exception, KeyboardInterrupt) as fallo:
            # Las excepciones WebDriver pueden contener datos de la página o URLs.
            c.exige(f"{c.paso}: {type(fallo).__name__}", False)
        finally:
            if c.d:
                try:
                    limpieza = c.limpiar()
                except Exception as fallo:
                    limpieza = f"No se verificó la limpieza de {c.nombre}: {type(fallo).__name__}."
                    c.exige("Limpieza verificada", False)
                try:
                    if c.video:
                        c.paso_a("Finalizar evidencia")
                        c.metricas.update(c.video.cerrar())
                        destino = carpeta(ident) / "evidencia" / "recorrido.mp4"
                        destino.parent.mkdir(exist_ok=True)
                        shutil.copy(raiz / "video.mp4", destino)
                        evidencia.append("evidencia/recorrido.mp4")
                        if c.metricas["video_incompleto"]:
                            c.exige("Grabación completa", False)
                except Exception as fallo:
                    c.exige(f"Grabación completa: {type(fallo).__name__}", False)
                finally:
                    if c.canal:
                        c.metricas["turnos_proveedor"] = len(c.canal.enviados)
                        c.metricas["turnos_bloqueados"] = len(c.canal.bloqueados)
                        c.canal.cerrar()
                    c.d.quit()
        c.metricas["intervenciones_manuales"] = c.manual
        estado = "PASE" if c.criterios and all(cumple for _, cumple in c.criterios) else "FALLA"
        obtenido = f"Selenium: {sum(b for _, b in c.criterios)}/{len(c.criterios)} comprobaciones cumplidas."
        if estado == "FALLA":
            obtenido += " Causa: " + "; ".join(nombre for nombre, cumple in c.criterios if not cumple)
        if ident == "1.4" and "--omitir-alta" in sys.argv:
            estado = "NO EJECUTADO"
            obtenido = "Alta, confirmación por correo y primer ingreso de una cuenta nueva omitidos a petición de la propietaria."
            c.criterios = [("El registro avisa que hay que confirmar el correo", None),
                           ("La titular confirma la cuenta desde el enlace recibido", None),
                           ("Puede iniciar sesión y abrir el panel de proyectos", None), *c.criterios]
        return {"estado": estado, "obtenido": obtenido, "criterios": c.criterios,
                "consola": "\n".join(c.lineas), "metricas": c.metricas,
                "limpieza": limpieza, "evidencia": evidencia}
