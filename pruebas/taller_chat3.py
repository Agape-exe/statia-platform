"""Ejecuta y documenta los últimos casos del taller en Statia local."""

import argparse
import csv
import io
import json
import math
import os
import re
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4
from zipfile import ZipFile

import httpx
import pyreadstat
from dotenv import dotenv_values
from openpyxl import load_workbook
from PIL import Image
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import expect, sync_playwright
from registro import carpeta, generar, guardar, leer, redactar
from taller_chat2 import ORIGINALES, SETUP, SINTETICOS, Recorridos, turnos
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

AGENTES = ("5.7", "5.8", "5.9")
CASOS = (*AGENTES, "4.12", "4.13")
CSV = SINTETICOS / "coma_decimal.csv"
SAV = ORIGINALES / "encuesta_spss.sav"
SUBCONJUNTO = ("Calcula los descriptivos de peso solo en las filas cuyo id es 0, 1 o 2. "
               "Guarda una tabla verificada con la media y el número de observaciones y muéstrala en el chat.")
OPERACIONES = {
    "5.7": {"chat": "Terra: aclaración de una comparación ambigua"},
    "5.8": {"chat": "Terra: descriptivos de peso en tesis sin instrumento"},
    "5.9": {"chat": "Terra: descriptivos e histograma verificados del subconjunto"},
    "4.13": {"revisión": "E2E: diagnóstico del SAV y conversión a XLSX",
             "corrección": "E2E: aplicar únicamente la sustitución explícita del distrito y descargar XLSX"},
}


class Cierre(Recorridos):
    def __init__(self, *args):
        super().__init__(*args)
        self.autorizada = None
        self.ambiguo = None
        self.subconjuntos = {}
        self.repetir_ambiguo = False

    def habilitada(self):
        Taller.habilitada(self)

    def limitar(self, route):
        req = route.request
        path = urlsplit(req.url).path
        operacion = None
        if req.method == "POST":
            if path.endswith("/turns") and req.post_data_json.get("action") not in SETUP:
                operacion = "chat"
            elif path.endswith("/dataset-correction"):
                operacion = "revisión"
            elif path.endswith("/corrections"):
                operacion = "corrección"
            elif path.endswith("/retry"):
                operacion = "reintento"
        if operacion is None:
            route.continue_()
            return
        esperada = self.autorizada == operacion
        if operacion == "chat":
            esperada = esperada and req.post_data_json.get("action") == "message"
        if esperada:
            self.autorizada = None
            registros = turnos()
            reservado = any(t["caso"] == self.caso and t["operación"] == operacion for t in registros)
            repeticion = self.repetir_ambiguo and self.caso == "5.7" and operacion == "chat"
            if len(registros) < (TOPE_TURNOS if repeticion else 27) and (repeticion or not reservado):
                numero = len(registros) + 1
                motivo = OPERACIONES[self.caso][operacion]
                if repeticion:
                    motivo = "Repetición 5.7 tras reforzar la aclaración previa al análisis"
                dato = {"n": numero, "caso": self.caso, "operación": operacion, "motivo": motivo,
                        "hora_utc": datetime.now(UTC).isoformat(timespec="seconds")}
                with LEDGER.open("a", encoding="utf-8") as registro:
                    registro.write(json.dumps(dato, ensure_ascii=False) + "\n")
                    registro.flush()
                    os.fsync(registro.fileno())
                self.evento(f"Turno #{numero} reservado antes del POST. {motivo}.")
                route.continue_()
                return
        self.evento(f"Intento de {operacion} interceptado antes de FastAPI: envío automático, repetido "
                    "o fuera del presupuesto del caso. Cero turnos para esta solicitud interceptada.")
        route.fulfill(status=409, json={"detail": "Envío suspendido por el presupuesto de la prueba."},
                      headers={"Access-Control-Allow-Origin": self.web})

    def mensaje(self, mensaje):
        self.autorizada = "chat"
        self.usar_ia = True
        try:
            return self.turno(mensaje)
        finally:
            self.autorizada = None
            self.usar_ia = False

    def dataset(self, tipo):
        self.conversacion_limpia(tipo)
        detalle = self.archivos_conocidos(CSV)
        assert [f["file_role"] for f in detalle["files"]] == ["dataset"], "No quedó un dataset como único adjunto."
        self.evento(f"Un dataset de {CSV.stat().st_size} bytes y cero instrumentos en esta conversación.")

    def pregunta_ambigua(self):
        self.dataset("general")
        self.ambiguo = self.conversacion
        respuesta = self.mensaje("¿Hay diferencias?")
        analisis = [a for a in self.resultados() if a["conversation_id"] == self.conversacion]
        self.evento(f"Resultados guardados para la petición ambigua: {len(analisis)}.")
        self.captura("repeticion-aclaracion" if self.repetir_ambiguo else "aclaracion-en-chat")
        for item in analisis:
            consulta = self.api_get("/chat-analyses/" + item["id"])
            self.codigo(consulta, 200, "Detalle del análisis generado antes de aclarar")
            self.evento(json.dumps({"manifest": consulta.json()["manifest"]}, ensure_ascii=False))
        assert not analisis, "Terra guardó un análisis para una comparación sin definir."
        assert re.search(r"¿[^?]*(qu[eé]|cu[aá]l|entre|compar)[^?]*\?", respuesta, re.IGNORECASE), (
            "La respuesta no contiene una pregunta que aclare la comparación solicitada.")
        assert not re.search(r"\d|\{\{(?:tabla|grafico):", respuesta), "La aclaración incluye cifras o resultados."
        if self.repetir_ambiguo:
            assert re.search(r"\b(peso|talla)\b", respuesta, re.IGNORECASE), "Faltan opciones basadas en las columnas."
            generacion = next(m["metadata"]["generation"] for m in reversed(self.detalle_chat()["messages"])
                              if m["role"] == "assistant" and m["content"] == respuesta)
            assert (generacion.get("provider"), generacion.get("requests")) == ("openai", 1), (
                "La traza no acredita una sola solicitud de decisión sin ejecución posterior.")
        return "Terra pidió precisar la comparación. El listado real confirmó cero análisis guardados para la conversación."

    def resultado_subconjunto(self, respuesta):
        filas = list(csv.DictReader(io.StringIO(CSV.read_text(encoding="utf-8-sig")), delimiter=";"))
        valores = [float(r["peso"].replace(",", ".")) for r in filas if r["id"] in {"0", "1", "2"}]
        media = sum(valores) / len(valores)
        listado = [a for a in self.resultados() if a["conversation_id"] == self.conversacion]
        self.evento(f"CSV independiente: {len(valores)} válidos, media {media}, {len(filas) - len(valores)} fuera del filtro.")
        assert len(listado) == 1, f"Se esperaba un análisis guardado para la conversación y hay {len(listado)}."
        consulta = self.api_get("/chat-analyses/" + listado[0]["id"])
        self.codigo(consulta, 200, "Detalle persistido del análisis")
        dato = consulta.json()
        manifest = dato["manifest"]
        self.evento(json.dumps({"manifest": manifest}, ensure_ascii=False))
        assert dato["conversation_id"] == self.conversacion and "code" not in dato and "code" not in manifest
        assert (manifest["n_usado"], manifest["n_excluido"]) == (len(valores), len(filas) - len(valores))
        assert manifest["filtros"] and "peso" in manifest["variables"]
        resumenes = [
            dict(zip(tabla["columnas"], fila, strict=True))
            for tabla in manifest["tablas"] if "Media" in tabla["columnas"]
            for fila in tabla["filas"]
        ]
        assert any(
            fila.get("Variable", "peso").casefold() == "peso"
            and math.isclose(fila["Media"], media)
            and fila.get("n", fila.get("Observaciones")) == len(valores)
            for fila in resumenes
        ), "Ninguna tabla del manifiesto coincide con la media y el número de observaciones de peso."
        self.subconjuntos[self.caso] = (self.id, self.conversacion, dato)
        assert "{{tabla:" in respuesta, "El mensaje no enlaza la tabla persistida."
        expect(self.page.locator(".chat-panel table").first).to_be_visible(timeout=20000)
        return dato

    def sin_instrumento(self):
        self.dataset("tesis")
        dato = self.resultado_subconjunto(self.mensaje(SUBCONJUNTO + " No hagas gráficos."))
        assert not dato["manifest"]["graficos"]
        self.captura("tesis-sin-instrumento")
        return "La tesis conservó un dataset y cero instrumentos. Terra mostró la tabla persistida de peso con n=3 y media 61,5."

    def imagen_cargada(self, scope):
        imagen = scope.get_by_role("img", name=re.compile("^Gráfico: ")).first
        expect(imagen).to_be_visible(timeout=30000)
        imagen.evaluate("(img) => img.decode()", timeout=20000)
        dimensiones = imagen.evaluate("(img) => [img.naturalWidth, img.naturalHeight]")
        assert min(dimensiones) > 0
        return dimensiones

    def resultado_visible(self, dato):
        return self.page.locator(".chat-result-item").filter(
            has=self.page.get_by_text(dato["title"], exact=True),
        )

    def grafico(self):
        self.dataset("general")
        respuesta = self.mensaje(SUBCONJUNTO + " En el mismo análisis guarda y muestra un histograma PNG de peso.")
        dato = self.resultado_subconjunto(respuesta)
        return self.verificar_grafico(dato, respuesta)

    def verificar_grafico(self, dato, respuesta):
        graficos = dato["manifest"]["graficos"]
        assert len(graficos) == 1 and "histogram" in graficos[0]["titulo"].casefold() and "{{grafico:" in respuesta
        dims_chat = self.imagen_cargada(self.page.locator(".chat-panel"))
        self.captura("histograma-en-chat")
        self.enlace("Resultados").click()
        bloque = self.resultado_visible(dato)
        bloque.locator("button[aria-expanded]").click(timeout=30000)
        dims_resultados = self.imagen_cargada(bloque)
        archivo = self.bajar(self.boton("Descargar todo (ZIP)"), "chat3-resultado.zip")
        with ZipFile(io.BytesIO(archivo)) as zip_resultado:
            miembros = zip_resultado.namelist()
            png, = [m for m in miembros if m.endswith(".png")]
            with Image.open(io.BytesIO(zip_resultado.read(png))) as imagen:
                assert imagen.format == "PNG" and list(imagen.size) == dims_chat == dims_resultados
                imagen.load()
            assert "resumen.md" in miembros and any(m.endswith(".csv") for m in miembros)
        self.evento(f"PNG decodificado en Chat, Resultados y ZIP: {dims_chat}. Entradas ZIP: {miembros}.")
        self.captura("histograma-en-resultados")
        return "La tabla con n=3 y media 61,5 y el histograma figuran en el manifiesto. El PNG cargó en Chat y Resultados y abrió desde el ZIP."

    def filtrar(self, reinsertado=False):
        fuente = next((caso for caso in ("5.9", "5.8") if caso in self.subconjuntos), None)
        if fuente is None:
            raise Bloqueo("El análisis histórico ya se eliminó y este bloque no produjo un manifiesto equivalente.")
        self.id, chat, dato = self.subconjuntos[fuente]
        self.evento(f"Se usa el análisis real recién guardado en {fuente} para las comprobaciones de interfaz de 4.12.")
        self.acceso(f"/proyectos/{self.id}/resultados")
        bloque = self.resultado_visible(dato)
        filtro = self.page.locator(".chat-results-filters label").filter(
            has_text=re.compile("^Conversación"),
        ).locator("select")
        expect(bloque).to_be_visible(timeout=30000)
        expect(filtro).to_be_visible()
        self.evento(f"Opciones recuperadas del selector: {filtro.locator('option').all_inner_texts()}.")

        def seleccionar(conversacion):
            expect(filtro.locator(f'option[value="{conversacion}"]')).to_have_count(1, timeout=30000)
            def lista(respuesta):
                url = urlsplit(respuesta.url)
                return (respuesta.request.method == "GET" and url.path.endswith("/chat-analyses")
                        and parse_qs(url.query).get("conversation_id") == [conversacion])
            with self.page.expect_response(lista, timeout=30000) as evento:
                filtro.select_option(conversacion)
            respuesta = evento.value
            self.codigo(respuesta, 200, "Listado de Resultados filtrado por conversación")
            items = respuesta.json()["items"]
            assert all(item["conversation_id"] == conversacion for item in items)
            return [item["id"] for item in items]

        if self.ambiguo:
            assert dato["id"] not in seleccionar(self.ambiguo)
            expect(bloque).to_have_count(0, timeout=30000)
            self.captura("filtro-otra-conversacion")
        assert dato["id"] in seleccionar(chat)
        expect(bloque).to_be_visible(timeout=30000)
        self.page.reload()
        expect(bloque).to_be_visible(timeout=30000)
        assert dato["id"] in seleccionar(chat)
        expect(bloque).to_be_visible(timeout=30000)
        bloque.locator("button[aria-expanded]").click()
        expect(bloque.get_by_role("table").first).to_be_visible(timeout=30000)
        self.captura("filtro-tras-recargar")
        bloque.get_by_role("link", name=re.compile("^Abrir la conversación")).click()
        self.page.wait_for_url(re.compile(re.escape("conversacion=" + chat)))
        expect(self.boton("Renombrar conversación")).to_be_visible(timeout=30000)
        if not reinsertado:
            expect(self.page.locator(".chat-panel table").first).to_be_visible(timeout=30000)
        self.captura("origen-recuperado")
        if reinsertado:
            return (f"Se recuperó el manifiesto real de {fuente} (n=3, media 61,5) cargado como dato de prueba. "
                    "El filtro excluyó la otra conversación, volvió a mostrar la tabla tras recargar y abrió la "
                    "conversación de origen del dato de prueba. Cero turnos nuevos.")
        return (f"Con el manifiesto real de {fuente} (n=3, media 61,5), el filtro volvió a mostrar el análisis "
                "tras recargar y el enlace abrió su conversación y tabla. La comprobación consumió cero turnos nuevos.")

    def completar_filtro(self):
        carpeta_fuente = carpeta("5.8")
        trazas = carpeta_fuente / "seguimiento.txt"
        if not trazas.is_file():
            trazas = carpeta_fuente / "consola.txt"
        manifiestos = [
            json.loads(linea)["manifest"]
            for linea in trazas.read_text(encoding="utf-8").splitlines()
            if linea.startswith('{"manifest":')
        ]
        manifest, = manifiestos
        assert manifest["n_usado"] == 3 and manifest["tablas"] and not manifest["graficos"]
        self.conversacion_limpia("general")
        self.ambiguo = self.conversacion
        self.conversacion_limpia("general")
        chat = self.conversacion
        mensaje = next(m for m in self.detalle_chat()["messages"] if m["role"] == "assistant")
        datos = {
            "project_id": self.id, "conversation_id": chat, "message_id": mensaje["id"],
            "request_id": str(uuid4()), "position": 1, "analysis_type": manifest["tipo"],
            "title": manifest["titulo"], "manifest": manifest,
        }
        respuesta = self.cliente.post(
            self.supabase + "/rest/v1/chat_analyses",
            headers={**self.autorizacion(self.token), "Prefer": "return=representation"}, json=datos,
        )
        self.codigo(respuesta, 201, "Carga del manifiesto verificado de 5.8 como dato de prueba con el JWT de su propietaria")
        dato, = respuesta.json()
        recuperado = self.api_get("/chat-analyses/" + dato["id"])
        self.codigo(recuperado, 200, "Detalle de FastAPI para el manifiesto cargado")
        assert recuperado.json()["manifest"] == manifest
        self.subconjuntos["5.8"] = (self.id, chat, recuperado.json())
        self.evento("Se usa un manifiesto real sin gráficos. La carga de prueba se vincula a una bienvenida local; "
                    "el mensaje original de Terra queda en la evidencia de 5.8.")
        return self.filtrar(reinsertado=True)

    def correccion_sav(self):
        if TOPE_TURNOS - len(turnos()) < 2:
            raise Bloqueo("Quedan menos de dos turnos de OpenAI para diagnóstico y corrección.")
        self.habilitada()
        assert SAV.is_file() and SAV.resolve().is_relative_to(ORIGINALES.resolve())
        original = SAV.read_bytes()
        tabla, metadata = pyreadstat.read_sav(str(SAV), user_missing=True)
        antes, despues = "Arequipa; sur", "Arequipa Sur"
        cantidad = int((tabla["distrito"] == antes).sum())
        assert cantidad and despues not in tabla["distrito"].values
        self.ir_proyecto("general", "corregir-dataset")
        carga = self.page.locator(".dataset-correction input[type=file]")
        with self.page.expect_response(lambda r: r.url.endswith("/dataset-correction") and
                                       r.request.method == "GET", timeout=30000) as consulta:
            self.page.reload()
        self.codigo(consulta.value, 200, "Disponibilidad de diagnóstico")
        estado = consulta.value.json()
        if estado["job"] or not estado["available"]:
            raise Bloqueo("La herramienta está ocupada o no está disponible para la cuenta de pruebas.")
        expect(carga).to_be_visible()
        error = self.page.locator(".dataset-correction [role=alert]")
        formulario = self.page.locator(".correction-form")
        descarga = self.boton("Descargar archivo corregido")
        job = None
        try:
            with self.page.expect_response(lambda r: r.url.endswith("/dataset-correction")
                                           and r.request.method == "POST", timeout=90000) as inicio:
                self.autorizada = "revisión"
                carga.set_input_files(str(SAV))
            self.codigo(inicio.value, 202, "Inicio del diagnóstico SAV")
            job = inicio.value.json()["id"]
            expect(formulario.or_(error).first).to_be_visible(timeout=240000)
            assert formulario.is_visible(), "Falló el diagnóstico SAV. " + " ".join(error.all_inner_texts())
            expect(self.page.get_by_text("Conserva los códigos", exact=False)).to_be_visible()
            self.captura("diagnostico-sav")
            self.page.get_by_label("Indicación adicional (opcional)").fill(
                f'En la columna distrito reemplaza únicamente el valor exacto "{antes}" por "{despues}". '
                "Conserva las filas, las demás celdas y la hoja Etiquetas.")
            with self.page.expect_response(lambda r: r.url.endswith("/corrections")
                                           and r.request.method == "POST", timeout=90000) as correccion:
                self.autorizada = "corrección"
                self.boton("Corregir").click()
            self.codigo(correccion.value, 202, "Inicio de la corrección elegida")
            assert correccion.value.request.post_data_json["selected"] == []
            expect(descarga.or_(error).first).to_be_visible(timeout=240000)
            assert descarga.is_visible(), "No se entregó la copia XLSX. " + " ".join(error.all_inner_texts())
            self.captura("copia-xlsx-disponible")
            with self.page.expect_download(timeout=60000) as evento:
                descarga.click()
            descarga_real = evento.value
            assert descarga_real.suggested_filename.lower().endswith(".xlsx")
            copia = Path(descarga_real.path()).read_bytes()
            libro = load_workbook(io.BytesIO(copia), read_only=True, data_only=True)
            try:
                assert libro.sheetnames == ["Datos", "Etiquetas"], f"Hojas de la copia: {libro.sheetnames}."
                encabezado, *filas = libro["Datos"].values
                etiquetas = list(libro["Etiquetas"].iter_rows(max_col=5, values_only=True))
                assert list(encabezado) == list(tabla.columns) and len(filas) == len(tabla)
                indice = list(encabezado).index("distrito")
                cambios = 0
                for fuente, corregida in zip(tabla.itertuples(index=False, name=None), filas, strict=True):
                    for columna, (valor, nuevo) in enumerate(zip(fuente, corregida, strict=True)):
                        if columna == indice and valor == antes:
                            assert nuevo == despues
                            cambios += 1
                        elif isinstance(valor, float) and math.isnan(valor):
                            assert nuevo is None
                        elif isinstance(valor, (int, float)) and isinstance(nuevo, (int, float)):
                            assert math.isclose(valor, nuevo)
                        else:
                            assert valor == nuevo
                assert cambios == cantidad
                assert any(f[0] in metadata.variable_value_labels and f[3] for f in etiquetas[1:])
                assert any(f[0] in metadata.missing_ranges and f[4] == "Sí" for f in etiquetas[1:])
            finally:
                libro.close()
            self.evento(f"XLSX {descarga_real.suggested_filename}: {len(filas)} filas y {cambios} celdas elegidas; "
                        f"{len(etiquetas) - 1} entradas de Etiquetas. SHA-256 SAV {digesto(original)}, XLSX {digesto(copia)}.")
            return (f"Se descargó y abrió el XLSX con Datos y Etiquetas. Cambiaron las {cambios} celdas elegidas, "
                    "se conservaron las demás y el SAV quedó intacto.")
        finally:
            self.autorizada = None
            if job:
                descartar = self.boton("Revisar otro archivo").or_(self.boton("Cancelar")).first
                with self.page.expect_response(lambda r: r.url.endswith(job) and r.request.method == "DELETE",
                                               timeout=40000) as borrado:
                    descartar.click()
                self.codigo(borrado.value, 204, "Descarte de la revisión desde la interfaz")
            assert SAV.read_bytes() == original, "El archivo SAV original cambió."

    def cerrar_ejecucion(self):
        # La política de lectura necesita el proyecto vivo para verificar la ausencia en Storage.
        # Cada prefijo se lista y valida con el JWT propio antes de eliminar los objetos exactos.
        for caso, archivo in self.subidos.values():
            try:
                texto = self.limpiar_objeto(archivo)
            except (AssertionError, httpx.HTTPError, KeyError, ValueError) as error:
                texto = "Storage pendiente: " + redactar(str(error), self.secretos)
            self.limpieza.append(texto)
            nombre_log = "repeticion.txt" if self.repetir_ambiguo else "consola.txt"
            with (carpeta(caso) / nombre_log).open("a", encoding="utf-8") as log:
                log.write(texto + "\n")
        # La eliminación de la conversación llama al borrado de sus gráficos antes de que RLS oculte los objetos.
        self.archivos.clear()
        self.limpiar()
        self.cliente.close()


METODOS = {
    "5.7": "pregunta_ambigua", "5.8": "sin_instrumento", "5.9": "grafico",
    "4.12": "filtrar", "4.13": "correccion_sav",
}


def registrar(taller, caso, funcion):
    destino = carpeta(caso)
    destino.mkdir(parents=True, exist_ok=True)
    nombre_log = ("recarga.txt" if caso == "4.12" and funcion.__name__ == "completar_filtro" else
                  "seguimiento.txt" if caso == "4.12" or isinstance(taller, Relectura) else
                  "repeticion.txt" if taller.repetir_ambiguo else "consola.txt")
    taller.caso, taller.registros, taller.evidencia = caso, [], []
    estado = "PASE"
    try:
        detalle = funcion()
    except Bloqueo as error:
        estado, detalle = "NO EJECUTADO", str(error)
    except (AssertionError, BrowserError, httpx.HTTPError, OSError, LookupError, ValueError,
            TypeError, StopIteration) as error:
        estado = "OBSERVADO"
        mensaje = redactar(str(error), taller.secretos)
        detalle = next((l.strip() for l in mensaje.splitlines() if l.strip()), type(error).__name__)
        taller.evento(f"{type(error).__name__}\n{mensaje}")
        try:
            taller.captura(Path(nombre_log).stem + "-observado" if nombre_log != "consola.txt" else "observacion")
        except BrowserError:
            taller.evento("El navegador no pudo generar una captura.")
    detalle = redactar(detalle, taller.secretos)
    if caso == "4.12" and estado == "NO EJECUTADO":
        print(f"{caso} · Sin comprobación adicional: {detalle}", flush=True)
        return
    (destino / nombre_log).write_text(
        f"Local: {taller.web} y {taller.api}.\n" + "\n".join(taller.registros + [detalle]) + "\n",
        encoding="utf-8",
    )
    previa = leer(caso)
    evidencias = previa.get("evidencia", []) if nombre_log != "consola.txt" else []
    if caso == "4.12" and estado == "OBSERVADO":
        detalle = "El manifiesto histórico se verificó. El seguimiento del filtro y recarga quedó observado. " + detalle
    guardar(caso, estado, detalle, list(dict.fromkeys([*evidencias, nombre_log, *taller.evidencia])))


class Relectura(Cierre):
    """Vuelve a leer los resultados de esta ejecución antes del borrado desde la interfaz."""

    def releer(self, proyecto, con_grafico):
        self.acceso("/dashboard")
        enlace = self.enlace(proyecto)
        expect(enlace).to_be_visible(timeout=30000)
        self.id = enlace.get_attribute("href").split("/proyectos/")[1].split("/")[0]
        listado = self.api_get("/conversations")
        self.codigo(listado, 200, "Conversaciones del proyecto de esta ejecución")
        mensaje = SUBCONJUNTO + (
            " En el mismo análisis guarda y muestra un histograma PNG de peso." if con_grafico else " No hagas gráficos."
        )
        chat, respuestas = None, []
        for item in listado.json():
            self.conversacion = item["id"]
            detalle = self.detalle_chat()
            textos = [m["content"] for m in detalle["messages"] if m["role"] == "user"]
            if "¿Hay diferencias?" in textos:
                self.ambiguo = self.conversacion
            if mensaje in textos:
                chat = self.conversacion
                respuestas = [m["content"] for m in detalle["messages"] if m["role"] == "assistant"]
                roles = [f["file_role"] for f in detalle["files"]]
                assert roles == ["dataset"], f"Adjuntos recuperados: {roles}."
        assert chat, "No se recuperó la conversación con la solicitud de este caso."
        self.conversacion = chat
        self.acceso(f"/proyectos/{self.id}/asistente?conversacion={chat}")
        respuesta = next(texto for texto in respuestas if "{{tabla:" in texto)
        self.evento("Relectura de un turno ya registrado, sin reenviar a Terra.")
        dato = self.resultado_subconjunto(respuesta)
        if con_grafico:
            return self.verificar_grafico(dato, respuesta)
        assert not dato["manifest"]["graficos"]
        self.captura("tesis-sin-instrumento")
        return ("La tesis registró un dataset y cero instrumentos. El manifiesto y la tabla recuperados "
                "confirmaron n=3 y media 61,5. La relectura consumió cero turnos nuevos.")


def relectura(web, api, referencia, casos):
    config = dotenv_values(BACKEND / ".env")
    assert all(re.fullmatch(r"http://127\.0\.0\.1:\d+", url) for url in (web, api))
    assert re.fullmatch(r"[a-f0-9]{8}", referencia)
    with TemporaryDirectory(prefix="statia-chat3-relectura-") as temporal, sync_playwright() as playwright:
        edge = playwright.chromium.launch(executable_path=str(EDGE), headless=True)
        taller = Relectura(edge, api, web, None, config, Path(temporal), set(casos))
        taller.ref = "Taller Statia " + referencia
        try:
            taller.asegurar_sesion()
            for caso in casos:
                if caso == "4.12":
                    registrar(taller, caso, taller.filtrar)
                else:
                    tipo = "tesis" if caso == "5.8" else "general"
                    registrar(taller, caso, partial(taller.releer, f"{taller.ref} {tipo}", caso == "5.9"))
        finally:
            taller.cliente.close()
            edge.close()


def ejecutar(casos, autorizar, completar_filtro=False, repetir_ambiguo=False):
    config = dotenv_values(BACKEND / ".env")
    with (
        TemporaryDirectory(prefix="statia-chat3-", ignore_cleanup_errors=True) as temporal,
        reservar_navegador(),
        patch.dict(os.environ, {"LEGACY_CHAT": "false", "GEMINI_API_KEY": ""}),
        servidores(config, Path(temporal)) as (api, web, pid),
        sync_playwright() as playwright,
    ):
        edge = playwright.chromium.launch(executable_path=str(EDGE), headless=True)
        taller = Cierre(edge, api, web, pid, config, Path(temporal), set(casos))
        taller.repetir_ambiguo = repetir_ambiguo
        try:
            for caso in casos:
                if completar_filtro:
                    registrar(taller, caso, taller.completar_filtro)
                    continue
                registros = turnos()
                reservado = any(t["caso"] == caso for t in registros)
                if caso in OPERACIONES and (not autorizar or (reservado and not repetir_ambiguo)
                                             or len(registros) >= (TOPE_TURNOS if repetir_ambiguo else 27)):
                    print(f"{caso} · Sin envío. Requiere autorización explícita y operaciones sin reserva previa.", flush=True)
                    continue
                registrar(taller, caso, getattr(taller, METODOS[caso]))
        finally:
            try:
                taller.cerrar_ejecucion()
            finally:
                edge.close()


def fichas():
    generar([caso for caso in CASOS if (carpeta(caso) / "resultado.json").is_file()], ejecutor="taller_chat3")
    for caso in CASOS:
        destino = carpeta(caso)
        ficha = destino / "README.md"
        if not ficha.is_file():
            continue
        with ficha.open("a", encoding="utf-8") as salida:
            if caso == "4.12":
                salida.write("\nLa [ejecución previa](consola.txt) registró el análisis y observó una espera del "
                             "selector. Se conservan su captura y el [intento previo sin turno](previo-sin-turno.txt). "
                             "La comprobación `--completar-filtro` carga el manifiesto real de 5.8 como dato de "
                             "prueba y consulta el listado real de FastAPI sin enviar otro turno.\n"
                             "\n## Hallazgo del selector\n\n"
                             "Las dos conversaciones nuevas figuran con el mismo nombre. Añadir fecha y hora al "
                             "título de la opción permitiría distinguirlas. El filtro por ID completó la prueba.\n")
            elif caso in {"5.8", "5.9"}:
                salida.write("\nLa primera validación del ejecutor esperaba columnas distintas. La relectura "
                             "de la respuesta ya registrada comprobó la tabla personalizada del manifiesto "
                             "y completó las verificaciones de esta ficha sin otro turno.\n")
            elif caso == "4.13":
                salida.write("\nEl diagnóstico y la corrección requieren `--autorizar-turno`. La primera "
                             "lectura de Etiquetas trató filas de ancho variable como si tuvieran "
                             "cinco columnas. La relectura rellenó las celdas vacías al abrir la misma descarga "
                             "real y completó el cotejo sin reenviar el SAV.\n")
            else:
                salida.write("\nEl envío requiere `--autorizar-turno` y se registra en el contador antes del POST. "
                             "Los envíos automáticos y los reintentos se interceptan.\n")


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso", nargs="*", choices=CASOS)
    parser.add_argument("--autorizar-turno", action="store_true")
    parser.add_argument("--repetir-5-7", action="store_true")
    parser.add_argument("--actualizar-fichas", action="store_true")
    parser.add_argument("--completar-filtro", action="store_true")
    parser.add_argument("--releer", nargs=3, metavar=("WEB", "API", "REFERENCIA"))
    opciones = parser.parse_args(args)
    if opciones.repetir_5_7:
        if opciones.caso != ["5.7"] or not opciones.autorizar_turno:
            parser.error("--repetir-5-7 requiere seleccionar solo 5.7 y --autorizar-turno.")
        ejecutar(["5.7"], True, repetir_ambiguo=True)
    elif opciones.actualizar_fichas:
        fichas()
    elif opciones.completar_filtro:
        ejecutar(["4.12"], False, completar_filtro=True)
    elif opciones.releer:
        casos = opciones.caso or ("5.8", "5.9", "4.12")
        if not set(casos) <= {"5.8", "5.9", "4.12"}:
            parser.error("La relectura admite únicamente 5.8, 5.9 y 4.12.")
        relectura(*opciones.releer, casos)
    else:
        ejecutar([caso for caso in CASOS if not opciones.caso or caso in opciones.caso], opciones.autorizar_turno)


if __name__ == "__main__":
    main()
