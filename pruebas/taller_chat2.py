"""Ejecuta los casos del Chat 2 sin modificar el producto ni los archivos de entrada."""

import argparse
import asyncio
import csv
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch
from urllib.parse import quote
from uuid import uuid4

import httpx
import psutil
from dotenv import dotenv_values
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import expect, sync_playwright
from registro import MATRIZ, RAIZ, REPO, carpeta, generar, guardar, leer, redactar
from vivo import (
    BACKEND,
    EDGE,
    LEDGER,
    TOPE_TURNOS,
    Bloqueo,
    Taller,
    digesto,
    reservar_navegador,
    servidores,
)

ORIGINALES = Path.home() / "OneDrive" / "Escritorio" / "DatasetPrueba" / "Formatos"
SINTETICOS = ORIGINALES / "Dificiles"
CASOS = tuple(MATRIZ)[67:93]
IA = {
    "2.19": "E2E general: frecuencias de distrito en encuesta TSV",
    "2.20": "E2E tesis: descriptivos de edad con contexto y perdidos declarados",
    "4.12": "Funcional: descriptivos de un subconjunto y recuperación del resultado",
}
SETUP = {"instrument_yes", "instrument_no", "instruments_done", "new_files", "reuse"}
CORRECCION = {"no_admitido.doc", "no_admitido.ods"}


def turnos():
    return [json.loads(linea) for linea in LEDGER.read_text(encoding="utf-8").splitlines() if linea.strip()]


def aceptar_turno(caso, motivo):
    registrados = turnos()
    if len(registrados) >= TOPE_TURNOS - 5 or any(t["caso"] == caso for t in registrados):
        return None
    turno = len(registrados) + 1
    with LEDGER.open("a", encoding="utf-8") as registro:
        registro.write(json.dumps({
            "n": turno, "caso": caso, "operación": "chat", "motivo": motivo,
            "hora_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        }, ensure_ascii=False) + "\n")
        registro.flush()
        os.fsync(registro.fileno())
    return turno


class Recorridos(Taller):
    def __init__(self, *args):
        super().__init__(*args)
        self.cliente = httpx.Client(timeout=90, trust_env=False)
        self.turno_autorizado = False
        self.subidos = {}
        self.origenes = {}
        self.propietaria = ""
        self.segunda = ""
        self.limpieza_casos = {}
        self.page.on("response", self.registrar_subida)

    def limitar(self, route):
        req = route.request
        path = req.url.split("?", 1)[0]
        if req.method != "POST":
            route.continue_()
            return
        if path.endswith("/turns"):
            accion = req.post_data_json.get("action")
            if accion in SETUP:
                route.continue_()
                return
            if accion == "message" and self.turno_autorizado and self.caso in IA:
                self.turno_autorizado = False
                numero = aceptar_turno(self.caso, IA[self.caso])
                if numero:
                    self.evento(f"Reserva #{numero} antes del POST: {IA[self.caso]}.")
                    route.continue_()
                    return
        elif path.endswith("/dataset-correction"):
            # Solo pasan muestras cuyo formato se rechaza antes de iniciar el diagnóstico.
            coincidencia = re.search(rb'filename="([^"]+)"', req.post_data_buffer or b"")
            if (self.caso == "4.11" and coincidencia
                    and coincidencia.group(1).decode("ascii", errors="replace") in CORRECCION):
                route.continue_()
                return
        elif not re.search(r"/(?:turns/[^/]+/retry|dataset-correction/[^/]+/(?:retry|corrections))$", path):
            route.continue_()
            return
        self.evento("Operación de IA bloqueada por el ejecutor antes de FastAPI.")
        route.fulfill(status=409, json={"detail": "Operación de IA fuera del presupuesto de esta prueba."},
                      headers={"Access-Control-Allow-Origin": self.web})

    def habilitada(self):
        super().habilitada()
        if len(turnos()) >= TOPE_TURNOS - 5 or any(t["caso"] == self.caso for t in turnos()):
            raise Bloqueo("El presupuesto del caso ya está reservado o consumido. Consultar el registro antes de repetir.")

    def llamada(self, ruta, token=None, **kwargs):
        headers = {} if token is None else {"Authorization": f"Bearer {token}"}
        return self.cliente.get(self.api + ruta, headers=headers, **kwargs)

    def autorizacion(self, token):
        return {"apikey": self.config["SUPABASE_PUBLISHABLE_KEY"], "Authorization": f"Bearer {token}"}

    def asegurar_sesion(self):
        super().asegurar_sesion()
        if not self.propietaria:
            resultado = self.cliente.get(self.supabase + "/auth/v1/user", headers=self.autorizacion(self.token))
            assert resultado.status_code == 200, "No se pudo verificar la propietaria de los objetos de prueba."
            self.propietaria = resultado.json()["id"]

    def segunda_cuenta(self):
        if self.segunda:
            return self.segunda
        correo, password = self.config.get("STATIA_RLS_EMAIL"), self.config.get("STATIA_RLS_PASSWORD")
        if not correo or not password or correo.casefold() == self.email.casefold():
            raise Bloqueo("Falta una segunda cuenta autorizada distinta.")
        with self.browser.new_context() as ctx:
            self.segunda = self.actor(correo, password, ctx.new_page())
        return self.segunda

    def registrar_subida(self, respuesta):
        if respuesta.request.method != "POST" or not respuesta.url.endswith("/files") or respuesta.status != 201:
            return
        datos = respuesta.json()
        if datos.get("storage_path"):
            self.subidos[datos["id"]] = (self.caso, datos)

    def archivos_conocidos(self, *rutas):
        archivos = []
        for ruta in rutas:
            if not ruta.is_file() or not ruta.resolve().is_relative_to(ORIGINALES.resolve()):
                raise Bloqueo("Falta un archivo de entrada en DatasetPrueba/Formatos.")
            archivos.append(self.csv(ruta.name, ruta.read_bytes()))
        detalle = self.adjuntar(*archivos)
        for ruta, archivo in zip(rutas, archivos, strict=True):
            assert digesto(ruta.read_bytes()) == digesto(archivo["buffer"]), "Cambió el archivo original."
            self.origenes[ruta.name] = ruta
        return detalle

    def conversacion_limpia(self, tipo="general", instrumento=False):
        self.ir_proyecto(tipo)
        self.conversacion_nueva()
        nuevo = self.boton("Cargar archivos nuevos")
        if nuevo.is_visible():
            nuevo.click()
            self.esperar_compositor(30000)
        declaracion = self.boton("Sí, utilicé un instrumento" if instrumento else "No tengo instrumento")
        if tipo == "tesis" or declaracion.is_visible():
            declaracion.click()
            self.esperar_compositor(30000)

    def proyecto_card(self, tipo):
        return self.page.locator("article.project-card").filter(has_text=self.proyectos[tipo]["nombre"])

    def datos_archivo(self, nombre):
        self.enlace("Datos").click()
        bloque = self.page.locator("article.project-file").filter(has_text=nombre).first
        expect(bloque).to_be_visible(timeout=30000)
        return bloque

    def abrir_filas(self, bloque):
        bloque.get_by_role("button", name="Ver datos", exact=True).click()
        tabla = self.page.get_by_role("region", name="Tabla de registros originales")
        expect(tabla).to_be_visible(timeout=45000)
        return tabla

    def codigo(self, respuesta, esperado, etiqueta):
        codigo = respuesta.status_code if isinstance(respuesta, httpx.Response) else respuesta.status
        self.evento(f"{etiqueta} → HTTP {codigo}.")
        assert codigo == esperado, f"{etiqueta}: se esperaba HTTP {esperado}; devolvió {codigo}."

    def edicion(self):
        self.ir_proyecto("general")
        self.acceso("/dashboard")
        proyecto = self.proyectos["general"]
        expect(self.proyecto_card("general")).to_be_visible()
        patch_proyecto = lambda r: r.request.method == "PATCH" and "/rest/v1/projects" in r.url
        descripcion = "Descripción de prueba guardada"
        self.boton("Editar " + proyecto["nombre"]).click()
        self.page.get_by_label("Descripción (opcional)").fill(" " + descripcion + " ")
        with self.page.expect_response(patch_proyecto) as evento:
            self.boton("Guardar cambios").click()
        self.codigo(evento.value, 200, "Guardar descripción")
        assert evento.value.request.post_data_json["description"] == descripcion
        expect(self.proyecto_card("general")).to_contain_text(descripcion)
        peticiones = []
        observar = lambda r: peticiones.append(r.method) if r.method == "PATCH" and "/rest/v1/projects" in r.url else None
        self.page.on("request", observar)
        try:
            self.boton("Editar " + proyecto["nombre"]).click()
            self.page.get_by_label("Descripción (opcional)").fill("Borrador que se cancela")
            self.boton("Cancelar").click()
            self.page.reload()
            expect(self.proyecto_card("general")).to_contain_text(descripcion)
            assert not peticiones, "Cancelar disparó un PATCH."
        finally:
            self.page.remove_listener("request", observar)
        self.captura("descripcion-persistida")
        return "La descripción recortada se guardó con HTTP 200. Cancelar no envió PATCH y la edición guardada reapareció tras recargar."

    def borrado(self):
        self.ir_proyecto("general")
        self.ir_proyecto("borrado")
        proyecto = self.proyectos["borrado"]
        self.acceso("/dashboard")
        self.boton("Eliminar " + proyecto["nombre"]).click()
        self.boton("Cancelar").click()
        expect(self.proyecto_card("borrado")).to_be_visible()
        self.borrar_proyecto(self.page, proyecto["nombre"])
        self.proyectos.pop("borrado")
        expect(self.proyecto_card("general")).to_be_visible()
        self.acceso(f"/proyectos/{proyecto['id']}/asistente")
        expect(self.page.get_by_role("heading", name="Proyecto no disponible")).to_be_visible()
        self.captura("enlace-eliminado")
        return "Cancelar conservó el proyecto. Confirmar lo eliminó sin afectar al testigo y el enlace antiguo mostró Proyecto no disponible."

    def tipo_fijo(self):
        self.ir_proyecto("general")
        self.acceso("/dashboard")
        self.boton("Editar " + self.proyectos["general"]["nombre"]).click()
        formulario = self.page.get_by_role("dialog")
        expect(formulario.locator('input[value="general"]')).to_be_checked()
        for radio in formulario.get_by_role("radio").all():
            expect(radio).to_be_disabled()
        self.captura("tipo-bloqueado")
        formulario.get_by_label("Descripción (opcional)").fill("Edición sin cambio de tipo")
        with self.page.expect_response(lambda r: r.request.method == "PATCH" and "/rest/v1/projects" in r.url) as evento:
            self.boton("Guardar cambios").click()
        self.codigo(evento.value, 200, "Guardar sin cambiar tipo")
        assert "project_type" not in evento.value.request.post_data_json
        self.ir_proyecto("general")
        expect(self.enlace("Contexto")).to_have_count(0)
        return "Ambos radios quedaron deshabilitados. El PATCH omitió el tipo y el proyecto siguió en modo general."

    def sin_sesion(self):
        base = f"/projects/{uuid4()}"
        for ruta in ("/conversations", "/chat-analyses", "/dataset-correction", "/research-context"):
            respuesta = self.llamada(base + ruta)
            self.codigo(respuesta, 401, ruta)
            assert "Inicia sesión" in respuesta.json()["detail"]
        return "Conversaciones, resultados, corrección y contexto devolvieron HTTP 401 con la indicación de iniciar sesión."

    def token_invalido(self):
        self.ir_proyecto("general")
        ruta = f"/projects/{self.id}/conversations"
        invalido = self.llamada(ruta, "invalid-test-token")
        valido = self.llamada(ruta, self.token)
        self.codigo(valido, 200, "Bearer válido")
        self.evento(f"Bearer inválido → HTTP {invalido.status_code}.")
        assert invalido.status_code == 401, (
            f"El token inválido fue rechazado con HTTP {invalido.status_code} y se esperaba 401. "
            "La sesión válida obtuvo 200 en la misma ruta.")
        mensaje = invalido.json()["detail"]
        assert mensaje == "Tu sesión venció. Vuelve a iniciar sesión."
        self.evento(mensaje)
        return "En la misma ruta, el token inválido fue rechazado con 401 y el de la propietaria obtuvo 200."

    def vacios(self):
        self.ir_proyecto("general", "datos")
        expect(self.page.get_by_text(re.compile("^Aún no hay archivos"))).to_be_visible()
        self.captura("datos-vacio")
        self.enlace("Resultados").click()
        expect(self.page.get_by_text("Aún no hay resultados", exact=True)).to_be_visible()
        self.captura("resultados-vacio")
        return "Datos mostró el estado sin archivos y Resultados el estado sin análisis."

    def error_datos(self):
        self.ir_proyecto("general", "asistente")
        ruta = f"{self.api}/projects/{self.id}/files"

        def temporal(route):
            if route.request.method == "GET":
                route.fulfill(status=503, json={"detail": "Fallo temporal de prueba al cargar archivos."},
                              headers={"Access-Control-Allow-Origin": self.web})
            else:
                route.continue_()

        self.page.route(ruta, temporal)
        try:
            self.enlace("Datos").click()
            expect(self.page.get_by_role("alert")).to_contain_text("Fallo temporal de prueba")
            self.evento("El navegador devolvió HTTP 503 a los GET de montaje hasta mostrar el error.")
            self.captura("error-listado")
        finally:
            self.page.unroute(ruta, temporal)
        with self.page.expect_response(lambda r: r.url == ruta and r.request.method == "GET") as evento:
            self.boton("Reintentar").click()
        self.codigo(evento.value, 200, "Reintento real de GET archivos")
        expect(self.page.get_by_text(re.compile("^Aún no hay archivos"))).to_be_visible()
        self.captura("listado-recuperado")
        return "La respuesta 503 inyectada mostró el error. Reintentar consultó FastAPI, obtuvo 200 y recuperó el estado vacío."

    def formatos_correccion(self):
        if not self.config.get("OPENAI_API_KEY") or self.config.get("OPENAI_TERRA_ENABLED", "").lower() != "true":
            raise Bloqueo("La API valida la disponibilidad de Terra antes de comprobar el formato.")
        self.ir_proyecto("general", "corregir-dataset")
        principal = self.page.get_by_role("region", name="Corregir dataset")
        campo = principal.locator('input[type="file"]')
        for nombre in sorted(CORRECCION):
            ruta = ORIGINALES / nombre
            antes = digesto(ruta.read_bytes())
            with self.page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("dataset-correction")) as evento:
                campo.set_input_files(str(ruta))
            self.codigo(evento.value, 422, nombre)
            expect(principal.get_by_role("alert")).to_contain_text(re.compile("dataset|formato", re.IGNORECASE))
            assert digesto(ruta.read_bytes()) == antes
            assert self.api_get("/dataset-correction").json()["job"] is None
            self.captura(ruta.suffix[1:] + "-rechazado")
        return "DOC y ODS se rechazaron con HTTP 422 antes del diagnóstico. La API no creó trabajos y los originales conservaron su SHA-256."

    def sesion_reabierta(self):
        self.conversacion_limpia("general")
        titulo = "Conversación de continuidad del taller"
        self.boton("Renombrar conversación").click()
        self.page.get_by_label("Título de la conversación").fill(titulo)
        self.boton("Guardar título").click()
        expect(self.page.get_by_role("dialog")).to_have_count(0)
        detalle = self.detalle_chat()
        assert detalle["conversation"]["title"] == titulo
        ruta = f"/proyectos/{self.id}/asistente?conversacion={self.conversacion}"
        self.acceso("/dashboard")
        self.boton("Cerrar sesión").click()
        self.page.wait_for_url("**/login")
        self.token = ""
        self.acceso(ruta)
        self.page.wait_for_url("**/login")
        self.asegurar_sesion()
        self.acceso(ruta)
        expect(self.boton("Renombrar conversación")).to_be_visible(timeout=30000)
        actual = self.detalle_chat()
        assert actual["conversation"]["title"] == titulo and actual["conversation"]["id"] == self.conversacion
        self.captura("conversacion-recuperada")
        return "Sin sesión el enlace redirigió al login. Tras volver a entrar, se recuperó la misma conversación con su título guardado."

    def dataset_solo(self):
        self.conversacion_limpia("tesis")
        ruta = SINTETICOS / "coma_decimal.csv"
        detalle = self.archivos_conocidos(ruta)
        roles = [archivo["file_role"] for archivo in detalle["files"]]
        assert roles == ["dataset"], f"Roles observados: {roles}."
        assert self.archivos[ruta.name]["metadata"]["ingestion"]["status"] == "listo"
        tabla = self.abrir_filas(self.datos_archivo(ruta.name))
        expect(tabla).to_contain_text("peso")
        self.captura("dataset-sin-instrumento")
        return "La opción No tengo instrumento dejó un solo dataset listo y los registros de peso se abrieron en Datos."

    def instrumento_excel(self):
        self.conversacion_limpia("tesis", instrumento=True)
        ruta = ORIGINALES / "xlsform_kobo.xls"
        self.archivos_conocidos(ruta)
        assert self.archivos[ruta.name]["file_role"] == "instrument", "El libro no quedó como instrumento."
        bloque = self.datos_archivo(ruta.name)
        expect(bloque).to_contain_text("Instrumento")
        recibido = self.bajar(bloque.get_by_role("button", name="Descargar original"), "instrumento.xls")
        assert recibido == ruta.read_bytes(), "Los bytes descargados no corresponden al instrumento original."
        self.evento(f"Instrumento XLS: {len(recibido)} bytes y SHA-256 {digesto(recibido)}.")
        self.captura("descarga-instrumento")
        return f"Datos mostró el rol Instrumento y devolvió un XLS de {len(recibido)} bytes idéntico al original."

    def archivar_encuesta(self):
        nombre = "encuesta.tsv"
        if nombre not in self.archivos:
            self.conversacion_limpia()
            self.archivos_conocidos(ORIGINALES / nombre)
        self.id = self.archivos[nombre]["project_id"]
        return self.archivos[nombre]

    def busqueda_datos(self):
        nombre = "encuesta.tsv"
        self.archivar_encuesta()
        if "utf8_bom_barras.csv" not in self.archivos:
            self.conversacion_limpia()
            self.archivos_conocidos(SINTETICOS / "utf8_bom_barras.csv")
        self.acceso(f"/proyectos/{self.id}/datos")
        filtro = self.page.get_by_role("searchbox", name="Buscar archivo por nombre")
        expect(filtro).to_be_visible(timeout=30000)
        bloques = self.page.locator("article.project-file:visible")
        filtro.fill("ÉNCUESTÁ")
        expect(bloques).to_have_count(1)
        expect(bloques.first).to_contain_text(nombre)
        self.captura("filtro-sin-tildes")
        filtro.fill("no-existe-en-este-proyecto")
        expect(self.page.get_by_role("status")).to_contain_text("Ningún archivo coincide")
        expect(bloques).to_have_count(0)
        self.captura("sin-coincidencias")
        filtro.fill("")
        self.boton("Actualizar archivos").click()
        expect(bloques).not_to_have_count(0)
        expect(bloques.filter(has_text=nombre)).to_have_count(1)
        expect(bloques.filter(has_text="utf8_bom_barras.csv")).to_have_count(1)
        return "La consulta con tildes encontró solo el TSV, la búsqueda ajena mostró cero coincidencias y Actualizar recuperó los dos archivos."

    def libro_recargado(self):
        self.conversacion_limpia("general")
        ruta = ORIGINALES / "libro_varias_hojas.xls"
        self.archivos_conocidos(ruta)
        bloque = self.datos_archivo(ruta.name)
        selector = self.page.get_by_label("Hoja visible de " + ruta.name)

        def elegir(valor=None):
            self.abrir_filas(bloque)
            expect(selector).to_be_visible(timeout=45000)
            opciones = selector.locator("option").all_text_contents()
            assert len(opciones) >= 2, f"Opciones de hoja observadas: {opciones}."
            destino = valor or opciones[1]
            selector.select_option(label=destino)
            estado = bloque.get_by_text(re.compile("Hoja: " + re.escape(destino) + r"\. Filas"))
            expect(estado).to_be_visible(timeout=45000)
            return destino, estado.inner_text()

        hoja, antes = elegir()
        self.page.reload()
        expect(bloque).to_be_visible(timeout=30000)
        _, despues = elegir(hoja)
        assert despues == antes
        descarga = self.bajar(bloque.get_by_role("button", name="Descargar original"), "libro.xls")
        assert descarga == ruta.read_bytes()
        self.evento(f"Antes y después: {despues}. XLS: {len(descarga)} bytes, SHA-256 {digesto(descarga)}.")
        self.captura("segunda-hoja-recuperada")
        return f"La segunda hoja, {hoja}, tuvo los mismos registros antes y después de recargar. La descarga XLS conservó los bytes."

    def recurso_ajeno(self):
        archivo = self.archivar_encuesta()
        cuenta2 = self.segunda_cuenta()
        base = f"/projects/{self.id}/files/{archivo['id']}"
        for sufijo in ("/rows", "/download"):
            ruta = base + sufijo
            local = self.llamada(ruta, self.token)
            ajeno = self.llamada(ruta, cuenta2)
            self.codigo(local, 200, "Propietaria " + sufijo)
            self.codigo(ajeno, 404, "Segunda cuenta " + sufijo)
            if sufijo == "/download":
                assert local.content == self.origenes[archivo["original_name"]].read_bytes()
        return "La propietaria obtuvo 200 en registros y descarga. La segunda cuenta obtuvo 404 en ambas rutas."

    def objeto_privado(self):
        archivo = self.archivar_encuesta()
        cuenta2 = self.segunda_cuenta()
        base = self.supabase + "/storage/v1/object/"
        objeto = quote(archivo["storage_path"], safe="/")
        autenticada = base + "authenticated/project-files/" + objeto
        propietaria = self.cliente.get(autenticada, headers=self.autorizacion(self.token))
        ajena = self.cliente.get(autenticada, headers=self.autorizacion(cuenta2))
        publica = self.cliente.get(base + "public/project-files/" + objeto)
        self.codigo(propietaria, 200, "Objeto privado con propietaria")
        self.evento(f"Objeto con otra cuenta: HTTP {ajena.status_code}; URL pública: HTTP {publica.status_code}.")
        assert propietaria.content == self.origenes[archivo["original_name"]].read_bytes()
        assert ajena.status_code in {400, 401, 403, 404} and publica.status_code in {400, 401, 403, 404}
        return f"Storage devolvió los bytes originales a la propietaria con 200 y rechazó la cuenta ajena ({ajena.status_code}) y la lectura pública ({publica.status_code})."

    def manifiesto(self, mensaje):
        self.turno_autorizado = self.usar_ia = True
        try:
            respuesta = self.turno(mensaje)
        finally:
            self.turno_autorizado = self.usar_ia = False
        resultados = [a for a in self.resultados() if a["conversation_id"] == self.conversacion]
        assert resultados, "Terra no dejó un resultado para esta conversación."
        detalle = self.api_get("/chat-analyses/" + resultados[0]["id"])
        self.codigo(detalle, 200, "Manifiesto persistido")
        dato = detalle.json()
        manifiesto = dato["manifest"]
        assert "code" not in dato and "{{tabla:" in respuesta
        self.evento(json.dumps({"manifiesto": manifiesto}, ensure_ascii=False))
        return dato

    def general_e2e(self):
        self.habilitada()
        self.conversacion_limpia()
        expect(self.enlace("Contexto")).to_have_count(0)
        ruta = ORIGINALES / "encuesta.tsv"
        self.archivos_conocidos(ruta)
        perfil = self.archivos[ruta.name]["metadata"]["profile"]
        distrito = next(columna for columna in perfil["columns"] if columna["name"] == "distrito")
        ausentes = set(distrito.get("missing_markers") or {}) - set(distrito.get("ambiguous_missing") or {})
        with ruta.open(encoding="utf-8-sig", newline="") as datos:
            conteos = Counter((r["distrito"] or "").strip() for r in csv.DictReader(datos, delimiter="\t"))
        sin_dato = sum(conteos.pop(marca, 0) for marca in ausentes | {""})
        self.evento(f"Recuento independiente TSV: {dict(conteos)}; ausentes según el perfil: {sin_dato}.")
        dato = self.manifiesto("Calcula en una tabla verificada las frecuencias absolutas del distrito, sin unificar "
                               "categorías y sin filtros. Respeta los marcadores de ausencia del perfil. Usa el dataset "
                               "adjunto, guarda el análisis y muestra la tabla en el chat. No hagas gráficos.")
        tablas = dato["manifest"]["tablas"]
        tabla = next(t for t in tablas if t["columnas"][0].casefold() == "distrito")
        freq = tabla["columnas"].index("Frecuencia")
        actual = {fila[0]: fila[freq] for fila in tabla["filas"]}
        assert actual.pop("Ausentes", 0) == sin_dato
        assert actual == dict(conteos), f"Frecuencias esperadas {dict(conteos)}, reales {actual}."
        self.enlace("Resultados").click()
        expect(self.page.locator(".chat-result-item").filter(has_text=dato["title"])).to_be_visible(timeout=30000)
        self.captura("frecuencias-en-resultados")
        return (f"El proyecto general guardó {len(conteos)} frecuencias, {sum(conteos.values())} registros válidos y "
                f"{sin_dato} ausentes, iguales al recuento TSV.")

    def tesis_e2e(self):
        self.habilitada()
        self.ir_proyecto("tesis", "contexto")
        titulo = "Taller: edades declaradas"
        self.page.get_by_label("Título de investigación").fill(titulo)
        self.page.get_by_label("Objetivo general").fill("Describir la edad registrada en la encuesta.")
        self.boton("Revisar antes de guardar").click()
        self.boton("Confirmar y guardar contexto").click()
        expect(self.page.get_by_role("dialog")).to_have_count(0)
        self.page.reload()
        expect(self.page.get_by_label("Título de investigación")).to_have_value(titulo)
        self.conversacion_limpia("tesis")
        ruta = ORIGINALES / "encuesta_spss.sav"
        self.archivos_conocidos(ruta)
        dato = self.manifiesto("Usa mi título guardado de investigación como referencia explícita en tu respuesta. "
                               "Calcula descriptivos de edad, respeta los perdidos declarados y guarda una tabla "
                               "verificada. No hagas gráficos.")
        tablas = dato["manifest"]["tablas"]
        resumen = next(
            dict(zip(t["columnas"], fila, strict=True))
            for t in tablas if {"Variable", "n", "Ausentes"} <= set(t["columnas"])
            for fila in t["filas"] if str(fila[t["columnas"].index("Variable")]).casefold() == "edad"
        )
        assert (resumen["n"], resumen["Ausentes"]) == (58, 2), (
            f"La tabla de edad registró {resumen['n']} válidos y {resumen['Ausentes']} ausentes.")
        expect(self.page.locator(".chat-panel").get_by_text(titulo, exact=False).first).to_be_visible()
        self.captura("tesis-con-contexto")
        return "El título guardado se recuperó y se usó en chat. El manifiesto de edad verificó 58 observaciones y 2 perdidos declarados."

    def analisis_filtrado(self):
        self.habilitada()
        self.conversacion_limpia("general")
        ruta = SINTETICOS / "coma_decimal.csv"
        self.archivos_conocidos(ruta)
        dato = self.manifiesto("Calcula descriptivos de peso solo en las filas cuyo id es 0, 1 o 2. "
                               "Guarda y muestra una tabla verificada del subconjunto. No hagas gráficos.")
        manifiesto = dato["manifest"]
        assert manifiesto["n_usado"] == 3 and manifiesto["filtros"]
        assert any(math.isclose(float(c), 61.5) for t in manifiesto["tablas"] for fila in t["filas"]
                   for c in fila if isinstance(c, (int, float)))
        self.enlace("Resultados").click()
        filtro = self.page.get_by_label("Conversación", exact=True)
        expect(filtro.locator(f'option[value="{self.conversacion}"]')).to_have_count(1)
        filtro.select_option(self.conversacion)
        resultado = self.page.locator(".chat-result-item").filter(has_text=dato["title"])
        expect(resultado).to_be_visible(timeout=30000)
        self.page.reload()
        expect(resultado).to_be_visible(timeout=30000)
        filtro.select_option(self.conversacion)
        expect(resultado).to_be_visible(timeout=30000)
        resultado.get_by_role("link", name=re.compile("^Abrir la conversación")).click()
        self.page.wait_for_url(re.compile(re.escape("conversacion=" + self.conversacion)))
        self.captura("analisis-filtrado-recuperado")
        return "El manifiesto registró tres filas y media 61,5. El filtro por conversación volvió a mostrar el análisis tras recargar y abrió su origen."

    def medir_http(self, ruta, solicitadas, concurrencia):
        proceso = psutil.Process(self.pid)
        fin = Event()
        muestras = []

        def muestrear():
            while not fin.is_set():
                total = 0
                for actual in [proceso, *proceso.children(recursive=True)]:
                    try:
                        total += actual.memory_info().rss
                    except psutil.NoSuchProcess:
                        continue
                muestras.append(total / 2**20)
                fin.wait(0.025)

        def consulta(_):
            inicio = time.perf_counter()
            respuesta = self.llamada(ruta, self.token)
            return respuesta, (time.perf_counter() - inicio) * 1000

        hilo = Thread(target=muestrear)
        hilo.start()
        try:
            with ThreadPoolExecutor(max_workers=concurrencia) as grupo:
                resultados = list(grupo.map(consulta, range(solicitadas)))
        finally:
            fin.set()
            hilo.join()
        tiempos = [round(medida, 1) for _, medida in resultados]
        pico = max(muestras)
        self.evento(f"Latencias ms: {tiempos}; pico RSS API+hijos {pico:.1f} MiB; {len(muestras)} muestras.")
        for respuesta, _ in resultados:
            self.codigo(respuesta, 200, "GET autenticado")
        return [r.json() for r, _ in resultados], tiempos, pico

    def filas_concurrentes(self):
        archivo = self.archivar_encuesta()
        ruta = f"/projects/{self.id}/files/{archivo['id']}/rows?offset=0&limit=20"
        cuerpos, tiempos, pico = self.medir_http(ruta, 8, 4)
        assert all(cuerpo == cuerpos[0] for cuerpo in cuerpos)
        assert len(cuerpos[0]["rows"]) == 20
        p95 = sorted(tiempos)[math.ceil(0.95 * len(tiempos)) - 1]
        return f"Ocho HTTP 200 con 20 filas idénticas, concurrencia 4, mediana {median(tiempos):.1f} ms, p95 {p95:.1f} ms y pico {pico:.1f} MiB."

    def exploracion_repetida(self):
        self.conversacion_limpia()
        ruta = SINTETICOS / "fechas_ambiguas.csv"
        self.archivos_conocidos(ruta)
        archivo = self.archivos[ruta.name]
        url = f"/projects/{self.id}/files/{archivo['id']}/exploration"
        cuerpos, tiempos, pico = self.medir_http(url, 4, 1)
        assert cuerpos[0] and all(cuerpo == cuerpos[0] for cuerpo in cuerpos)
        return f"Cuatro perfiles idénticos con HTTP 200. Primera consulta {tiempos[0]:.1f} ms, mediana de repetición {median(tiempos[1:]):.1f} ms y pico {pico:.1f} MiB."

    def limpiar_objeto(self, archivo):
        # Consultar antes de eliminar el proyecto: SELECT exige que todavía exista.
        proyecto, fid = archivo["project_id"], archivo["id"]
        assert archivo.get("uploaded_by") == self.propietaria
        assert proyecto in {p["id"] for p in self.proyectos.values() if p["id"]}
        base = f"{self.propietaria}/{proyecto}/{fid}/"
        original = archivo["storage_path"]
        assert original.startswith(base) and "/" not in original.removeprefix(base)
        storage = self.supabase + "/storage/v1/object/"
        headers = self.autorizacion(self.token)

        def listar():
            respuesta = self.cliente.post(storage + "list/project-files", headers=headers,
                                          json={"prefix": base.rstrip("/"), "limit": 100})
            assert respuesta.status_code == 200, f"Storage list devolvió HTTP {respuesta.status_code}."
            return {base + item["name"] for item in respuesta.json()}

        def mascara(path):
            return path.replace(self.propietaria, "[propietaria]", 1)

        observadas = listar()
        if not observadas:
            return f"Storage: el prefijo {mascara(base)} devolvió cero objetos. Cero borrados por API."
        assert len(observadas) < 100 and all(
            p == original or re.fullmatch(r"statia-derivado-\d+\.parquet", p.removeprefix(base))
            for p in observadas
        ), f"El listado de {mascara(base)} incluye nombres que no corresponden a la subida conocida."
        verificadas = ", ".join(mascara(p) for p in sorted(observadas))
        linea = f"Storage listado y vinculado a la subida de esta ejecución antes de borrar: {verificadas}."
        print(linea, flush=True)
        borrado = self.cliente.request("DELETE", storage + "project-files", headers=headers,
                                       json={"prefixes": sorted(observadas)})
        if borrado.status_code != 200:
            return f"{linea} DELETE HTTP {borrado.status_code}; pendiente con el token autorizado."
        quedan = listar()
        codigos = [
            self.cliente.get(storage + "authenticated/project-files/" + quote(p, safe="/"),
                             headers={**headers, "Cache-Control": "no-cache, no-store"},
                             params={"taller": uuid4().hex}).status_code
            for p in sorted(observadas)
        ]
        if quedan or not all(c in {400, 404, 410} for c in codigos):
            return f"{linea} DELETE 200; verificación pendiente: {len(quedan)} objetos en listado y GET {codigos}."
        return f"{linea} DELETE 200, listado posterior vacío y GET directo {codigos}."

    def cerrar_ejecucion(self):
        try:
            self.asegurar_sesion()
            for caso, archivo in self.subidos.values():
                try:
                    texto = self.limpiar_objeto(archivo)
                except (AssertionError, httpx.HTTPError, KeyError, ValueError) as error:
                    texto = f"Storage pendiente para una subida de {caso}: {redactar(str(error), self.secretos)}."
                self.limpieza.append(texto)
                self.limpieza_casos.setdefault(caso, []).append(texto)
                if archivo["original_name"] == "encuesta.tsv":
                    for relacionado in ("2.21", "3.21", "4.10", "4.16"):
                        if relacionado != caso:
                            self.limpieza_casos.setdefault(relacionado, []).append(texto)
        finally:
            # La limpieza histórica borra conversaciones y proyectos por la interfaz.
            # Su aviso genérico de archivos huérfanos no corresponde a este bloque.
            self.archivos.clear()
            self.limpiar()
            self.cliente.close()
        for caso, lineas in self.limpieza_casos.items():
            if caso not in self.elegidos or not (carpeta(caso) / "resultado.json").is_file():
                continue
            log = carpeta(caso) / "consola.txt"
            with log.open("a", encoding="utf-8") as archivo:
                archivo.write("\n" + "\n".join(lineas) + "\n")
            salida = leer(caso)
            if caso == "3.21" and salida["estado"] == "PASE" and any("pendiente" in linea for linea in lineas):
                guardar(caso, "OBSERVADO", salida["detalle"] + " La eliminación no se confirmó.", salida["evidencia"])


def ejecutar_caso(caso, funcion, secretos=(), navegador=None):
    destino = carpeta(caso)
    destino.mkdir(parents=True, exist_ok=True)
    registros = StringIO()
    nombre_log = "repeticion.txt" if caso == "1.20" else "consola.txt"
    estado, evidencia = "PASE", [nombre_log]
    if caso == "1.20":
        evidencia += [nombre for nombre in ("consola.txt", "observacion.png") if (destino / nombre).is_file()]
    try:
        with redirect_stdout(registros):
            detalle = funcion()
    except Bloqueo as error:
        estado, detalle = "NO EJECUTADO", str(error)
    except (AssertionError, BrowserError, httpx.HTTPError, OSError, LookupError, ValueError,
            TypeError, StopIteration, subprocess.SubprocessError) as error:
        estado = "OBSERVADO"
        mensaje = redactar(str(error), secretos)
        detalle = next((l.strip() for l in mensaje.splitlines() if l.strip()), type(error).__name__)
        registros.write(f"{type(error).__name__}\n{mensaje}\n")
        if navegador:
            try:
                navegador.captura("observacion")
            except BrowserError:
                registros.write("El navegador no pudo generar una captura del hallazgo.\n")
    if navegador:
        evidencia += navegador.evidencia
        registros.write("\n".join(navegador.registros) + "\n")
    detalle = redactar(detalle, secretos)
    with (destino / nombre_log).open("w", encoding="utf-8") as log:
        log.write((f"Local: {navegador.web} · {navegador.api}.\n" if navegador else "")
                  + redactar(registros.getvalue(), secretos) + detalle + "\n")
    guardar(caso, estado, detalle, evidencia)


VIVOS = {
    "1.19": "sin_sesion", "2.16": "edicion", "2.17": "borrado", "2.18": "tipo_fijo",
    "1.20": "token_invalido", "4.7": "vacios", "4.8": "error_datos", "4.11": "formatos_correccion",
    "1.18": "sesion_reabierta", "3.20": "dataset_solo", "4.9": "instrumento_excel",
    "2.19": "general_e2e", "4.10": "busqueda_datos", "2.21": "recurso_ajeno", "3.21": "objeto_privado",
    "4.14": "libro_recargado", "4.16": "filas_concurrentes", "4.17": "exploracion_repetida",
    "2.20": "tesis_e2e", "4.12": "analisis_filtrado",
}


def navegador(casos, ia):
    config = dotenv_values(BACKEND / ".env")
    secretos = tuple(str(v) for v in config.values() if v)
    if not ia:
        casos = [caso for caso in casos if caso not in IA]
    if not casos:
        return
    try:
        if not config.get("SUPABASE_URL") or not config.get("SUPABASE_PUBLISHABLE_KEY"):
            raise Bloqueo("Falta la configuración de Supabase para la API local.")
        with (
            TemporaryDirectory(prefix="statia-chat2-", ignore_cleanup_errors=True) as directorio,
            reservar_navegador(),
            patch.dict(os.environ, {"LEGACY_CHAT": "false", "GEMINI_API_KEY": ""}),
            servidores(config, Path(directorio)) as (api, web, pid),
            sync_playwright() as playwright,
        ):
            edge = playwright.chromium.launch(
                executable_path=str(EDGE), headless=True, args=["--disable-features=msEdgeSidebarV2"],
            )
            taller = Recorridos(edge, api, web, pid, config, Path(directorio), set(casos))
            try:
                for caso in casos:
                    taller.caso, taller.registros, taller.evidencia = caso, [], []
                    ejecutar_caso(caso, getattr(taller, VIVOS[caso]), taller.secretos, taller)
            finally:
                try:
                    if taller.proyectos:
                        taller.cerrar_ejecucion()
                    else:
                        taller.cliente.close()
                finally:
                    edge.close()
    except (Bloqueo, BrowserError, OSError, subprocess.SubprocessError) as error:
        texto = redactar(str(error), secretos).splitlines()[0]
        for caso in casos:
            if not (carpeta(caso) / "resultado.json").exists():
                ejecutar_caso(caso, lambda: bloqueo(f"El entorno local no arrancó: {texto}"), secretos)


def bloqueo(motivo):
    raise Bloqueo(motivo)


def sql(modo):
    resultado = subprocess.run(["node", str(RAIZ / "taller_chat2_sql.mjs"), modo],
                               cwd=REPO / "supabase", capture_output=True, timeout=120, check=False,
                               text=True, encoding="utf-8", errors="replace")
    print(resultado.stdout)
    if resultado.stderr:
        print(resultado.stderr)
    assert resultado.returncode == 0, f"PostgreSQL local terminó con código {resultado.returncode}."
    return {
        "migraciones": "Las 13 migraciones aplicaron en una base nueva. Reaplicar 013 mantuvo las restricciones, MIME y privacidad.",
        "politicas": "En PostgreSQL local, la cuenta ajena borró cero filas. La propietaria borró una y confirmó su ausencia.",
    }[modo]


def traza_previa():
    directorio = RAIZ / "e2e" / "4.2"
    registros = [t["n"] for t in turnos() if t["caso"] == "4.2"]
    assert registros == [1, 15, 17]
    for nombre, graficos in (("consola.txt", 1), ("consola-tabla.txt", 0)):
        fuente = (directorio / nombre).read_text(encoding="utf-8")
        assert "Traza persistida de Terra: 2 solicitudes al proveedor." in fuente
        assert re.search(r"\bmedia\b[^\n]{0,100}\b25(?:\.0)?\b", fuente, re.IGNORECASE)
        assert "{{tabla:1.1}}" in fuente and "descriptivo, 4 observaciones, 1 tablas" in fuente
        assert ("{{grafico:1.1}}" in fuente) == bool(graficos)
        assert f" y {graficos} gráficos." in fuente
        zip_linea = next(l for l in fuente.splitlines() if l.startswith("Miembros del ZIP"))
        assert "resumen.md" in zip_linea and ".csv" in zip_linea
        assert (".png" in zip_linea) == bool(graficos)
        print(f"4.2/{nombre}: traza de OpenAI, media 25, n=4, 1 tabla, {graficos} gráfico(s), {zip_linea}.")
    print(f"Turnos históricos del caso: {registros}. Evidencia: proyección del manifiesto recuperado, en la consola; sin JSON crudo histórico.")
    return "La evidencia real de 4.2 concilió media, n, marcadores y contenido del ZIP en las dos variantes. Cero turnos nuevos."


def carga_local(modo):
    sys.path.insert(0, str(BACKEND))
    from app.core.config import Settings
    from app.services.ingestion_worker import limits
    from scripts.measure_large_datasets import run_child

    async def medir():
        ajustes = limits(Settings(_env_file=None))
        libro = ORIGINALES / "libro_varias_hojas.xls"
        fuentes = (SINTETICOS / "coma_decimal.csv", ORIGINALES / "encuesta.tsv", libro) if modo == "tamanos" else (libro,)
        balance = []
        with TemporaryDirectory(prefix="statia-chat2-carga-") as temp:
            for ruta in fuentes:
                antes = digesto(ruta.read_bytes())
                destino = Path(temp) / ruta.stem
                destino.mkdir()
                trabajo = {"name": ruta.name, "path": str(ruta), "workdir": str(destino), "limits": ajustes}
                salida, lapso, rss, total = await run_child("app.services.ingestion_worker", trabajo, 90)
                print(f"{ruta.name}: {ruta.stat().st_size} bytes, {lapso:.3f} s, RSS hijo {rss/2**20:.1f} MiB, combinado {total/2**20:.1f} MiB.")
                assert salida.get("tables"), f"{ruta.name}: {salida.get('error', 'sin derivados')}."
                assert digesto(ruta.read_bytes()) == antes
                balance.append(f"{ruta.suffix.upper()[1:]} {ruta.stat().st_size} B, {lapso:.2f} s, {total/2**20:.1f} MiB")
            if modo == "tamanos":
                return "Ingesta de tres tamaños, con pico RSS combinado: " + " · ".join(balance) + "."
            tablas = [t for t in salida["tables"] if t.get("path")]
            assert len(tablas) >= 2
            anteriores = {}
            picos = []
            for ronda in range(1, 4):
                for tabla in tablas:
                    trabajo = {"table": {"path": tabla["path"]}, "file_type": "xls", "sheet": tabla["sheet"],
                               "offset": 0, "limit": 50, "omit": [], "limits": ajustes}
                    data, duracion, hijo, total = await run_child("app.services.table_worker", trabajo, 90)
                    assert "rows" in data, f"No se recuperaron filas: {data.get('error', 'causa no indicada')}."
                    clave = tabla["sheet"]
                    conteo = len(data["columns"]), data["total_rows"]
                    assert conteo == anteriores.setdefault(clave, conteo)
                    picos.append(total / 2**20)
                    print(f"Ronda {ronda}, hoja {clave}: {conteo[0]} columnas, {conteo[1]} filas, {duracion:.3f} s, "
                          f"RSS hijo {hijo/2**20:.1f} MiB, combinado {total/2**20:.1f} MiB.")
            return f"Tres rondas y {len(tablas)} hojas. Conteos estables y RSS combinado máximo {max(picos):.1f} MiB."

    cwd = Path.cwd()
    try:
        os.chdir(BACKEND)
        return asyncio.run(medir())
    finally:
        os.chdir(cwd)


def fichas():
    generar(CASOS, "taller_chat2")
    for caso in CASOS:
        directorio = carpeta(caso)
        consola = directorio / "consola.txt"
        if not consola.is_file():
            continue
        historica = directorio / "previo-sin-turno.txt"
        registros = [consola, historica] if historica.is_file() else [consola]
        lineas = [
            linea for registro in registros for linea in registro.read_text(encoding="utf-8").splitlines()
            if linea.startswith(("Storage listado y vinculado", "Storage pendiente", "Storage: el prefijo"))
        ]
        with (directorio / "README.md").open("a", encoding="utf-8") as ficha:
            if caso == "1.19" and (directorio / "arranque-inicial.txt").is_file():
                ficha.write("\n## Primer arranque\n\n"
                            "Edge no abrió en el entorno restringido. Se conserva la "
                            "[salida inicial](arranque-inicial.txt) y se repitió en Edge con acceso permitido.\n")
            if caso == "4.8" and (directorio / "intento-inicial.txt").is_file():
                ficha.write("\n## Primer intento\n\n"
                            "La primera intercepción se limitó a una solicitud y la pantalla mostró el estado vacío. "
                            "Se conserva la [salida inicial](intento-inicial.txt) y su "
                            "[captura](intento-inicial.png). La repetición cubre el montaje completo.\n")
            if caso in IA:
                ficha.write("\n## Presupuesto de OpenAI\n\n"
                            "La ejecución con IA requiere `--autorizar-turno` y registra el intento antes del envío. "
                            "El ejecutor bloquea cualquier repetición de un caso que ya tenga un turno en el registro.\n")
                if historica.is_file():
                    ficha.write("\nEl [primer intento](previo-sin-turno.txt) se detuvo antes del envío explícito. "
                                "El ejecutor bloqueó la descripción automática y la primera ejecución se interrumpió "
                                "al recibir ese bloqueo. El registro de turnos permaneció en 19 en ese intento.\n")
            if caso == "5.6":
                ficha.write("\n## Evidencia reutilizada\n\n"
                            "[Salida de tabla y gráfico de 4.2](../../e2e/4.2/consola.txt) · "
                            "[Salida de solo tabla](../../e2e/4.2/consola-tabla.txt). "
                            "Las consolas conservan la proyección del manifiesto, la traza y los nombres del ZIP.\n")
            if lineas:
                ficha.write("\n## Limpieza de Storage\n\n" + "\n\n".join(lineas) + "\n")


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso", nargs="*", metavar="CASO")
    parser.add_argument("--bloque", choices=["local", "navegador"])
    parser.add_argument("--autorizar-turno", action="store_true", help="Permite registrar y enviar como máximo un turno por caso de IA.")
    parser.add_argument("--actualizar-fichas", action="store_true")
    opciones = parser.parse_args(args)
    if desconocidos := set(opciones.caso) - set(CASOS):
        parser.error("Casos desconocidos: " + ", ".join(sorted(desconocidos)))
    if opciones.actualizar_fichas:
        fichas()
        return
    locales = {
        "2.22": lambda: sql("migraciones"), "2.23": lambda: sql("politicas"), "5.6": traza_previa,
        "4.15": lambda: carga_local("tamanos"), "4.18": lambda: carga_local("hojas"),
        "4.13": lambda: bloqueo("La revisión y la corrección requieren dos turnos de OpenAI; este bloque reserva sus turnos para chat E2E y análisis funcional."),
    }
    elegidos = set(opciones.caso or CASOS)
    if not opciones.autorizar_turno and opciones.caso and elegidos & IA.keys():
        print("Los casos de IA seleccionados requieren --autorizar-turno. Se preservó la evidencia anterior.")
    if opciones.bloque != "navegador":
        for caso, funcion in locales.items():
            if caso in elegidos:
                ejecutar_caso(caso, funcion)
    if opciones.bloque != "local":
        navegador([caso for caso in VIVOS if caso in elegidos], opciones.autorizar_turno)


if __name__ == "__main__":
    main()
