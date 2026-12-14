"""Casos contra https://api.statia.me y https://app.statia.me por HTTP, con datos ficticios.

Ninguno envía turnos ni correcciones: crear conversaciones y adjuntar archivos no llama a OpenAI.
Los proyectos se crean como los crea la web (Supabase con el JWT de la cuenta) y se eliminan al terminar cada caso.
La consola solo registra códigos de estado y valores sintéticos, nunca identificadores, tokens ni rutas.
"""

import io
import json
import sys
import time
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from soporte.local import BACKEND, resultado
from soporte.registro import CAMPANA, redactar
from soporte.sesion import ARCHIVO
from soporte.sinteticos import libro_xls, tabla_csv

API_URL, WEB_URL = "https://api.statia.me", "https://app.statia.me"
INVENTARIO = ARCHIVO.parent / "inventario.json"
PREFIJO = f"QA-TALLER-{CAMPANA['id'].split('-', 1)[0]}-"


def cliente():
    return httpx.Client(timeout=90, follow_redirects=False, trust_env=False)


class Campana:
    def __init__(self, caso, http):
        valores = dotenv_values(BACKEND / ".env")
        self.caso, self.http = caso, http
        self.supabase = valores["SUPABASE_URL"].rstrip("/")
        self.clave = valores["SUPABASE_PUBLISHABLE_KEY"]
        self.lineas, self.criterios, self.creados = [], [], []
        self.cierre = ""

    # Registro

    def anota(self, texto):
        self.lineas.append(redactar(texto))

    def exige(self, criterio, cumple):
        self.criterios.append((criterio, None if cumple is None else bool(cumple)))
        marca = "NO COMPROBADO" if cumple is None else "CUMPLE" if cumple else "NO CUMPLE"
        self.anota(f"{marca}: {criterio}")

    # Sesiones

    def token(self, cuenta="principal"):
        if not ARCHIVO.is_file():
            raise PermissionError("Falta la sesión de la campaña (pruebas/soporte/sesion.py).")
        sesiones = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        sesion = sesiones[cuenta]
        if sesion["expires_at"] - time.time() < 600:
            r = self.http.post(f"{self.supabase}/auth/v1/token", params={"grant_type": "refresh_token"},
                               json={"refresh_token": sesion["refresh_token"]}, headers={"apikey": self.clave})
            if r.status_code != 200:
                raise PermissionError(f"No se pudo renovar la sesión ({r.status_code}). Vuelve a ejecutar sesion.py.")
            sesion.update({k: r.json()[k] for k in ("access_token", "refresh_token", "expires_at")})
            ARCHIVO.write_text(json.dumps(sesiones), encoding="utf-8")
        return sesion["access_token"], sesion["user_id"]

    # Peticiones

    def api(self, metodo, ruta, cuenta="principal", etiqueta=None, **kwargs):
        cabeceras = kwargs.pop("headers", {})
        if cuenta:
            cabeceras["Authorization"] = f"Bearer {self.token(cuenta)[0]}"
        r = self.http.request(metodo, API_URL + ruta, headers=cabeceras, **kwargs)
        if etiqueta:
            self.anota(f"{metodo} {etiqueta} → {r.status_code}{self.detalle(r)}")
        return r

    @staticmethod
    def detalle(r):
        if r.status_code < 400:
            return ""
        try:
            return f" · {r.json().get('detail')}"
        except ValueError:
            return ""

    def rest(self, metodo, cuenta="principal", **kwargs):
        cabeceras = {"apikey": self.clave, "Authorization": f"Bearer {self.token(cuenta)[0]}",
                     "Prefer": "return=representation"}
        return self.http.request(metodo, f"{self.supabase}/rest/v1/projects", headers=cabeceras, **kwargs)

    # Recursos sintéticos

    def proyecto(self, tipo="general", alias=None):
        nombre = f"{PREFIJO}{alias or self.caso}"
        r = self.rest("POST", json={"name": nombre, "project_type": tipo, "user_id": self.token()[1]})
        if r.status_code != 201:
            raise RuntimeError(f"No se creó el proyecto sintético ({r.status_code}).")
        pid = r.json()[0]["id"]
        self.creados.append(pid)
        inventario = leer_inventario()
        INVENTARIO.write_text(json.dumps([*inventario, {"id": pid, "nombre": nombre}]), encoding="utf-8")
        self.anota(f"Proyecto sintético {tipo} {nombre} creado.")
        return pid

    def conversacion(self, pid):
        r = self.api("POST", f"/projects/{pid}/conversations", json={})
        if r.status_code != 201:
            raise RuntimeError(f"No se creó la conversación ({r.status_code}){self.detalle(r)}.")
        return r.json()["id"]

    def subir(self, pid, nombre, datos, cid=None, rol="dataset"):
        """Adjunta por la ruta normal y espera el final de la ingesta. Devuelve (respuesta, archivo o None)."""
        cid = cid or self.conversacion(pid)
        r = self.api("POST", f"/projects/{pid}/conversations/{cid}/files", files={"file": (nombre, datos)},
                     data={"file_role": rol})
        self.anota(f"Adjuntar {nombre} ({len(datos)} bytes) → {r.status_code}{self.detalle(r)}")
        if r.status_code != 201:
            return r, None
        archivo = r.json()
        for _ in range(30):
            estado = self.api("GET", f"/projects/{pid}/files/{archivo['id']}/ingestion").json()
            if estado.get("status") in ("listo", "fallido"):
                break
            time.sleep(5)
        self.anota(f"Procesamiento de {nombre}: {estado.get('status')}")
        return r, {**archivo, "estado": estado}

    def perfil(self, pid, archivo):
        return self.api("GET", f"/projects/{pid}/files/{archivo['id']}/profile", etiqueta="perfil").json()

    def archivos(self, pid, cuenta="principal"):
        return self.api("GET", f"/projects/{pid}/files", cuenta=cuenta)

    def descarga(self, pid, fid, cuenta="principal", etiqueta="descarga"):
        return self.api("GET", f"/projects/{pid}/files/{fid}/download", cuenta=cuenta, etiqueta=etiqueta)

    def limpiar(self):
        """Elimina por el flujo del producto: primero los archivos privados y después el proyecto."""
        pendientes = []
        for pid in self.creados:
            for _ in range(6):
                r = self.api("DELETE", f"/projects/{pid}/files")
                if r.status_code != 409:
                    break
                time.sleep(10)
            borrado = self.rest("DELETE", params={"id": f"eq.{pid}"}) if r.status_code == 204 else None
            queda = self.rest("GET", params={"id": f"eq.{pid}", "select": "id"})
            acceso = self.archivos(pid).status_code
            limpio = borrado is not None and borrado.status_code == 200 and queda.json() == [] and acceso == 404
            self.anota(f"Limpieza: archivos {r.status_code}, proyecto {borrado.status_code if borrado else 'conservado'}, "
                       f"filas restantes {len(queda.json())}, acceso posterior {acceso}.")
            if limpio:
                INVENTARIO.write_text(json.dumps([p for p in leer_inventario() if p["id"] != pid]), encoding="utf-8")
            else:
                pendientes.append(pid)
        if not self.creados:
            return self.cierre or "No se creó ningún recurso."
        if pendientes:
            return f"INCOMPLETA: quedan {len(pendientes)} proyectos sintéticos en el inventario."
        return f"Eliminados y verificados {len(self.creados)} proyectos sintéticos y sus archivos."


def leer_inventario():
    return json.loads(INVENTARIO.read_text(encoding="utf-8")) if INVENTARIO.is_file() else []


def caso_api(funcion):
    def ejecutar(caso):
        with cliente() as http:
            ctx = Campana(caso, http)
            ctx.token()  # Sin sesión el caso queda NO EJECUTADO, antes de tocar nada.
            fallo, limpieza, obtenido = None, "", ""
            try:
                obtenido = funcion(ctx)
            except Exception as error:  # noqa: BLE001 - se registra lo observado, sin repetir en silencio.
                fallo = redactar(f"{type(error).__name__}: {error}")
                ctx.anota(f"Ejecución interrumpida. {fallo}")
            finally:
                limpieza = ctx.limpiar()
        hecho = resultado(ctx.criterios, obtenido or "", "\n".join(ctx.lineas), limpieza=limpieza)
        incumplidos = [n for n, c in ctx.criterios if c is False]
        if incumplidos:
            hecho["obtenido"] = f"Incumplido: {'; '.join(incumplidos)}. {obtenido or ''}".strip()
        if fallo:
            hecho["obtenido"] = f"{hecho['obtenido']} Ejecución interrumpida: {fallo}".strip()
            hecho["estado"] = "FALLA" if incumplidos else "OBSERVADO"
        return hecho

    return ejecutar


# Humo


def salud_y_cors(caso):
    lineas, criterios = [], []
    with cliente() as c:
        salud = c.get(f"{API_URL}/health")
        cuerpo = salud.json()
        lineas.append(f"GET /health → {salud.status_code} {cuerpo}")
        criterios.append(("Salud 200 e identidad del servicio",
                          salud.status_code == 200 and cuerpo == {"status": "ok", "service": "statia-platform-api"}))
        for origen, esperado, permitido, nombre in [
            (WEB_URL, 200, WEB_URL, "El preflight de la web publicada permite su origen"),
            ("https://origen-ajeno.invalid", 400, None, "El preflight de un origen ajeno se rechaza sin permiso"),
        ]:
            r = c.options(f"{API_URL}/health", headers={"Origin": origen, "Access-Control-Request-Method": "GET",
                                                        "Access-Control-Request-Headers": "authorization"})
            permiso = r.headers.get("access-control-allow-origin")
            lineas.append(f"OPTIONS /health desde {origen} → {r.status_code}, permiso {permiso or 'ausente'}")
            criterios.append((nombre, (r.status_code, permiso) == (esperado, permitido)))
    return resultado(criterios, " · ".join(lineas), "\n".join(lineas), limpieza="Solo lecturas; no se creó nada.")


def disponibilidad(caso):
    lineas, criterios = [], []
    with cliente() as c:
        for url in (f"{API_URL}/health", WEB_URL):
            r = c.get(url)
            tipo = r.headers.get("content-type", "")
            lineas.append(f"GET {url} → {r.status_code} {tipo}")
            correcto = r.status_code == 200 and (
                r.json().get("status") == "ok" if url.endswith("/health") else tipo.startswith("text/html"))
            criterios.append((f"{url} responde lo esperado", correcto))
    return resultado(criterios, " · ".join(lineas), "\n".join(lineas), limpieza="Solo lecturas; no se creó nada.")


def lectura_minima(ctx):
    pid = ctx.proyecto()
    datos = b"id,puntaje\n1,10\n2,20\n"
    _, archivo = ctx.subir(pid, "lectura.csv", datos)
    listado = ctx.rest("GET", params={"select": "id", "id": f"eq.{pid}"})
    ctx.anota(f"Listado propio de proyectos → {listado.status_code}, {len(listado.json())} fila.")
    ctx.exige("El listado propio responde 200 con la fila sintética", listado.status_code == 200 and len(listado.json()) == 1)
    archivos = ctx.archivos(pid)
    ctx.exige("La API lista el archivo con 200", archivos.status_code == 200 and len(archivos.json()) == 1)
    r = ctx.descarga(pid, archivo["id"])
    ctx.exige("La descarga del original responde 200 con los mismos bytes", r.status_code == 200 and r.content == datos)
    return "Listado propio, listado de archivos y descarga del original sintético respondieron 200 con el contenido esperado."


# Lectura y rechazo de archivos


def columnas(perfil):
    return [c["name"] for c in perfil.get("profile", {}).get("columns", [])]


def csv_tolerante(ctx):
    pid = ctx.proyecto()
    for codificacion, separador, nombre in [("utf-8", ",", "coma"), ("utf-16", ";", "puntoycoma"), ("cp1252", "\t", "tab")]:
        filas = [("codigo", "distrito", "", ""), ("007", "Jesús", "3", ""), ("012", "Breña", "4", "")]
        datos = "\n".join([*(separador.join(f) for f in filas), ""]).encode(codificacion)
        _, archivo = ctx.subir(pid, f"{nombre}.csv", datos)
        if not archivo:
            ctx.exige(f"{codificacion}: se admite", False)
            continue
        perfil = ctx.perfil(pid, archivo)
        pagina = ctx.api("GET", f"/projects/{pid}/files/{archivo['id']}/rows", params={"limit": 2}, etiqueta="registros").json()
        ctx.anota(f"{codificacion}: columnas {columnas(perfil)}, filas {pagina.get('rows')}, avisos {len(perfil.get('warnings', []))}")
        ctx.exige(f"{codificacion}: dos filas y la columna sin nombre con datos recibe columna_3",
                  perfil.get("profile", {}).get("row_count") == 2 and columnas(perfil) == ["codigo", "distrito", "columna_3"])
        ctx.exige(f"{codificacion}: conserva 007, 012 y las tildes",
                  [f[:2] for f in pagina.get("rows", [])] == [["007", "Jesús"], ["012", "Breña"]])
        ctx.exige(f"{codificacion}: declara los ajustes", perfil.get("warnings"))
        ctx.exige(f"{codificacion}: el original se conserva", ctx.descarga(pid, archivo["id"]).content == datos)
    return "Los tres CSV se leyeron con sus codificaciones y separadores, con ajustes declarados y originales intactos."


def estadisticos(ctx):
    import pandas as pd
    import pyreadstat

    pid = ctx.proyecto()
    tabla = pd.DataFrame({"id": [1, 2, 3], "grupo": ["A", "B", "A"], "puntaje": [10, 20, 30]})
    with TemporaryDirectory(prefix="statia-formatos-") as temporal:
        raiz = Path(temporal)
        pyreadstat.write_sav(tabla, str(raiz / "datos.sav"))
        pyreadstat.write_dta(tabla, str(raiz / "datos.dta"))
        tabla_csv(raiz / "datos.tsv", 3, "\t")
        libro_xls(raiz / "datos.xls", hojas=2, filas=3)
        for nombre in ("datos.sav", "datos.dta", "datos.tsv", "datos.xls"):
            _, archivo = ctx.subir(pid, nombre, (raiz / nombre).read_bytes())
            perfil = ctx.perfil(pid, archivo) if archivo else {}
            medido = perfil.get("profile", {})
            ctx.anota(f"{nombre}: {medido.get('row_count')} filas, {medido.get('column_count')} columnas")
            ctx.exige(f"{nombre} genera una tabla de 3 filas y 3 columnas",
                      medido.get("row_count") == 3 and medido.get("column_count") == 3)
    ods = io.BytesIO()
    with zipfile.ZipFile(ods, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        z.writestr("content.xml", "<office/>")
    r, _ = ctx.subir(pid, "datos.ods", ods.getvalue())
    ctx.exige("ODS se rechaza con 422 y un mensaje que indica a qué convertir",
              r.status_code == 422 and "ODS" in ctx.detalle(r) and "XLSX" in ctx.detalle(r))
    ctx.exige("El rechazado no queda asociado", len(ctx.archivos(pid).json()) == 4)
    return "SAV, DTA, TSV y XLS generaron tablas y ODS se rechazó sin quedar asociado."


def rechazo(nombre, datos, fragmento):
    def funcion(ctx):
        pid = ctx.proyecto()
        r, _ = ctx.subir(pid, nombre, datos)
        ctx.exige(f"Se rechaza con 422 y menciona «{fragmento}»", r.status_code == 422 and fragmento in ctx.detalle(r))
        ctx.exige("No queda ningún archivo asociado", ctx.archivos(pid).json() == [])
        return f"{nombre}: HTTP {r.status_code}{ctx.detalle(r)}"

    return funcion


def sin_registros(ctx):
    pid = ctx.proyecto()
    r, archivo = ctx.subir(pid, "encabezados.csv", b"codigo,medida\n")
    ctx.exige("Informa que no hay registros", r.status_code == 422 and "registros" in ctx.detalle(r))
    listado = ctx.archivos(pid)
    ctx.exige("No genera un perfil con filas inexistentes",
              archivo is None and listado.status_code == 200 and listado.json() == [])
    return f"Subida: HTTP {r.status_code}{ctx.detalle(r)}."


def duplicados(ctx):
    pid = ctx.proyecto()
    _, archivo = ctx.subir(pid, "duplicados.csv", b"puntaje,puntaje,puntaje\n11,17,23\n13,19,29\n")
    perfil = ctx.perfil(pid, archivo)
    ctx.anota(f"Columnas {columnas(perfil)}; avisos {perfil.get('warnings')}")
    ctx.exige("Distingue los tres nombres", columnas(perfil) == ["puntaje", "puntaje (2)", "puntaje (3)"])
    ctx.exige("Conserva las dos filas", perfil.get("profile", {}).get("row_count") == 2)
    ctx.exige("Anuncia el ajuste", any("repetido" in a for a in perfil.get("warnings", [])))
    return f"Columnas {columnas(perfil)} con dos filas y aviso de encabezado repetido."


def barras(ctx):
    pid = ctx.proyecto()
    for codificacion in ("utf-8-sig", "utf-16-be"):
        _, archivo = ctx.subir(pid, f"barras-{codificacion}.csv",
                               "codigo|distrito\n007|Jesús\n008|Breña\n".encode(codificacion))
        if not archivo:
            ctx.exige(f"{codificacion}: se admite", False)
            continue
        perfil = ctx.perfil(pid, archivo)
        muestras = [m.get("distrito") for m in perfil.get("profile", {}).get("samples", [])]
        ctx.anota(f"{codificacion}: columnas {columnas(perfil)}, muestras {muestras}, avisos {perfil.get('warnings')}")
        ctx.exige(f"{codificacion}: recupera columnas y tildes",
                  columnas(perfil) == ["codigo", "distrito"] and muestras == ["Jesús", "Breña"])
        ctx.exige(f"{codificacion}: avisa del separador",
                  any("barras verticales" in a for a in perfil.get("warnings", [])))
    return "UTF-8 con BOM y UTF-16 BE sin BOM se leyeron con barras verticales y aviso del separador."


# Contexto de tesis


def guardar_contexto(ctx, pid, revision, documento, confirmado=True):
    cuerpo = {"expected_revision": revision, "document": documento}
    if confirmado is not None:
        cuerpo["confirmed"] = confirmado
    return ctx.api("PUT", f"/projects/{pid}/research-context", json=cuerpo)


def contexto(ctx, pid):
    return ctx.api("GET", f"/projects/{pid}/research-context").json().get("context") or {}


def limites_contexto(ctx):
    pid = ctx.proyecto("thesis")
    r = guardar_contexto(ctx, pid, 0, {"research_title": "x" * 2000, "variables": ["v"] * 20})
    ctx.anota(f"2000 caracteres y 20 ítems → {r.status_code}")
    ctx.exige("El límite válido se guarda", r.status_code == 200)
    for nombre, documento, confirmado in [
        ("2001 caracteres", {"research_title": "x" * 2001}, True),
        ("21 ítems", {"variables": ["v"] * 21}, True),
        ("documento de más de 16000", {"additional_fields": {str(i): "x" * 2000 for i in range(8)}}, True),
        ("confirmación omitida", {}, None),
        ("confirmación falsa", {}, False),
    ]:
        r = guardar_contexto(ctx, pid, 1, documento, confirmado)
        ctx.anota(f"{nombre} → {r.status_code}")
        ctx.exige(f"{nombre}: 422", r.status_code == 422)
    guardado = contexto(ctx, pid)
    ctx.exige("La revisión guardada no cambia",
              guardado.get("revision") == 1 and len(guardado["document"]["research_title"]) == 2000)
    return "El límite válido se guardó y los cinco casos inválidos devolvieron 422 sin cambiar la revisión 1."


def longitud_contexto(ctx):
    sys.path.insert(0, str(BACKEND))
    from app.models.research_context import ResearchContext

    def longitud(documento):
        return len(json.dumps(documento, ensure_ascii=False, separators=(",", ":")))

    pid = ctx.proyecto("thesis")
    base = ResearchContext().model_dump(mode="json")
    base["additional_fields"] = {**{f"campo{i}": "x" * 2000 for i in range(7)}, "limite": ""}
    resto = 16_000 - longitud(base)
    estados = []
    for extra, revision, esperado in [(0, 0, 200), (1, 1, 422)]:
        base["additional_fields"]["limite"] = "x" * (resto + extra)
        r = guardar_contexto(ctx, pid, revision, base)
        estados.append(r.status_code)
        ctx.anota(f"JSON canónico de {longitud(base)} caracteres → {r.status_code}{ctx.detalle(r)}")
        ctx.exige(f"{16_000 + extra} caracteres: {esperado}", r.status_code == esperado)
    guardado = contexto(ctx, pid)
    ctx.exige("Hay una sola escritura, de 16000 caracteres",
              guardado.get("revision") == 1 and longitud(guardado["document"]) == 16_000)
    return f"16000 caracteres → {estados[0]}, 16001 → {estados[1]}; queda una sola revisión."


# Autenticación y aislamiento


RUTAS_PRIVADAS = ["conversations", "chat-analyses", "dataset-correction", "research-context"]


def sin_credencial(ctx):
    pid = ctx.proyecto("thesis")
    for ruta in RUTAS_PRIVADAS:
        r = ctx.api("GET", f"/projects/{pid}/{ruta}", cuenta=None, etiqueta=f"{ruta} sin sesión")
        ctx.exige(f"{ruta}: 401 con mensaje de sesión", r.status_code == 401 and "sesión" in ctx.detalle(r).lower())
    return "Las cuatro rutas privadas devolvieron 401 con el mensaje de sesión."


def token_invalido(ctx):
    pid = ctx.proyecto()
    r = ctx.api("GET", f"/projects/{pid}/conversations", cuenta=None, etiqueta="conversaciones con Bearer inválido",
                headers={"Authorization": "Bearer credencial-de-prueba-no-valida"})
    ctx.exige("La credencial inválida recibe 401 «Tu sesión venció. Vuelve a iniciar sesión.»",
              r.status_code == 401 and "Tu sesión venció. Vuelve a iniciar sesión." in ctx.detalle(r))
    propia = ctx.api("GET", f"/projects/{pid}/conversations", etiqueta="conversaciones con la sesión propietaria")
    ctx.exige("La sesión válida recibe 200 en la misma ruta", propia.status_code == 200)
    return "Bearer inválido 401 y sesión propietaria 200 en la misma ruta."


def aislamiento(ctx):
    pid = ctx.proyecto("thesis")
    ctx.subir(pid, "aislamiento.csv", b"id,puntaje\n1,10\n")
    for cuenta, filas, estado, alias in [("principal", 1, 200, "propietaria"), ("segunda", 0, 404, "cuenta ajena")]:
        r = ctx.rest("GET", cuenta, params={"id": f"eq.{pid}", "select": "id"})
        ctx.anota(f"{alias}: proyectos visibles {len(r.json())} ({r.status_code})")
        ctx.exige(f"{alias}: ve {filas} filas del proyecto", r.status_code == 200 and len(r.json()) == filas)
        for ruta in ("files", "research-context", "conversations"):
            r = ctx.api("GET", f"/projects/{pid}/{ruta}", cuenta=cuenta, etiqueta=f"{ruta} ({alias})")
            ctx.exige(f"{alias}: {ruta} responde {estado}", r.status_code == estado)
    return "La cuenta ajena no vio el proyecto ni sus rutas y la propietaria conservó el acceso."


def archivo_ajeno(ctx):
    pid = ctx.proyecto()
    datos = b"id,puntaje\n1,10\n2,20\n"
    _, archivo = ctx.subir(pid, "ajeno.csv", datos)
    for cuenta, estado, alias in [("principal", 200, "propietaria"), ("segunda", 404, "cuenta ajena")]:
        filas = ctx.api("GET", f"/projects/{pid}/files/{archivo['id']}/rows", cuenta=cuenta, etiqueta=f"registros ({alias})")
        original = ctx.descarga(pid, archivo["id"], cuenta, f"descarga ({alias})")
        ctx.exige(f"{alias}: registros y descarga responden {estado}",
                  filas.status_code == estado and original.status_code == estado)
        if cuenta == "segunda":
            ctx.exige("La cuenta ajena no recibe el contenido", datos not in original.content and b"puntaje" not in filas.content)
    return "Registros y descarga: 200 para la propietaria y 404 sin contenido para la cuenta ajena."


def objeto_privado(ctx):
    pid = ctx.proyecto()
    datos = b"id,puntaje\n1,10\n2,20\n3,30\n"
    _, archivo = ctx.subir(pid, "objeto.csv", datos)
    ruta = archivo["storage_path"]

    def storage(modo, cuenta=None, *, nueva=False):
        cabeceras = {"apikey": ctx.clave}
        if cuenta:
            cabeceras["Authorization"] = f"Bearer {ctx.token(cuenta)[0]}"
        parametros = {"qa_nonce": uuid4().hex} if nueva else None
        if nueva:
            cabeceras["Cache-Control"] = "no-cache, no-store"
        return ctx.http.get(f"{ctx.supabase}/storage/v1/object/{modo}/project-files/{ruta}",
                            headers=cabeceras, params=parametros)

    for etiqueta, respuesta, permitido in [
        ("API con la propietaria", ctx.descarga(pid, archivo["id"], etiqueta=None), True),
        ("API con la cuenta ajena", ctx.descarga(pid, archivo["id"], "segunda", None), False),
        ("API sin sesión", ctx.descarga(pid, archivo["id"], None, None), False),
        ("Storage con la propietaria", storage("authenticated", "principal"), True),
        ("Storage con la cuenta ajena", storage("authenticated", "segunda"), False),
        ("Storage por la ruta pública", storage("public"), False),
    ]:
        ctx.anota(f"{etiqueta} → {respuesta.status_code}")
        if permitido:
            ctx.exige(f"{etiqueta}: contenido idéntico", respuesta.status_code == 200 and respuesta.content == datos)
        else:
            ctx.exige(f"{etiqueta}: denegado sin contenido", respuesta.status_code >= 400 and datos not in respuesta.content)
        if etiqueta == "Storage con la propietaria":
            ctx.anota(f"Storage antes de eliminar: Cache-Control {respuesta.headers.get('cache-control', 'ausente')}; "
                      f"estado CDN {respuesta.headers.get('cf-cache-status', 'ausente')}.")
    registros = f"/projects/{pid}/files/{archivo['id']}/rows"
    inicial = ctx.api("GET", registros)
    repetida = ctx.api("GET", registros)
    ctx.exige("La página de registros se pudo leer y repetir antes del borrado",
              inicial.status_code == repetida.status_code == 200 and inicial.content == repetida.content)
    borrado = ctx.api("DELETE", f"/projects/{pid}/files", etiqueta="eliminación de los archivos del proyecto")
    despues = storage("authenticated", "principal")
    nueva = storage("authenticated", "principal", nueva=True)
    api_despues = ctx.descarga(pid, archivo["id"], etiqueta=None)
    filas_despues = ctx.api("GET", registros)
    ctx.anota(f"Storage con la misma URL tras eliminar → {despues.status_code}; "
              f"estado CDN {despues.headers.get('cf-cache-status', 'ausente')}.")
    cache_nueva = nueva.headers.get("cf-cache-status", "").upper()
    try:
        error = nueva.json()
    except ValueError:
        error = {}
    ausente = nueva.status_code == 404 or (
        nueva.status_code == 400 and isinstance(error, dict)
        and (str(error.get("statusCode")) == "404" or error.get("code") == "NoSuchKey")
    )
    ctx.anota(f"Storage con petición nueva tras eliminar → {nueva.status_code}; "
              f"estado CDN {cache_nueva or 'ausente'}; objeto ausente {ausente}.")
    ctx.anota(f"API con la propietaria tras eliminar → {api_despues.status_code}")
    api_confirma = borrado.status_code == 204 and api_despues.status_code == 404 and datos not in api_despues.content
    consulta_nueva = cache_nueva in {"MISS", "BYPASS", "DYNAMIC", "EXPIRED"}
    verificado = ausente and datos not in nueva.content
    lectura = verificado if consulta_nueva or not verificado else None
    ctx.exige("La API confirma la eliminación y el objeto deja de leerse", lectura if api_confirma else False)
    ctx.exige("La página de registros ya leída responde 404 después del borrado", filas_despues.status_code == 404)
    return (f"Storage respondió {nueva.status_code} ({cache_nueva or 'CDN sin estado'}) a una petición nueva "
            f"y la API respondió {api_despues.status_code}. La misma URL respondió {despues.status_code} "
            f"({despues.headers.get('cf-cache-status', 'CDN sin estado')}).")


def notebooks_ajenos(ctx):
    """Usa el notebook que dejó 4.2; no toca ese proyecto, solo crea y borra uno de la segunda cuenta."""
    filas = ctx.rest("GET", params={"name": f"eq.{PREFIJO}agentes", "select": "id"}).json()
    pid = filas[0]["id"]
    listado = ctx.api("GET", f"/projects/{pid}/notebooks", etiqueta="listado (propietaria)")
    cid = next(i["conversation_id"] for i in listado.json()["items"] if i["count"])
    detalle = ctx.api("GET", f"/projects/{pid}/notebooks/{cid}", etiqueta="detalle (propietaria)")
    archivo = ctx.api("GET", f"/projects/{pid}/notebooks/{cid}/download", etiqueta="descarga (propietaria)")
    ctx.exige("La propietaria lista, abre y descarga con 200",
              (listado.status_code, detalle.status_code, archivo.status_code) == (200, 200, 200))
    nombre = f"{PREFIJO}{ctx.caso}-ajeno"
    creado = ctx.rest("POST", "segunda", json={"name": nombre, "project_type": "general",
                                               "user_id": ctx.token("segunda")[1]})
    propio = creado.json()[0]["id"]

    def sin_contenido(r):
        return all(marca not in r.content for marca in (b"statia.cargar", b'"items"', b'"cells"', b"puntaje"))

    try:
        r = ctx.api("GET", f"/projects/{propio}/notebooks", cuenta="segunda", etiqueta="listado propio (ajena)")
        ctx.exige("La segunda cuenta lista su proyecto vacío con 200", r.status_code == 200 and r.json()["items"] == [])
        for base, alias in ((pid, "proyecto ajeno"), (propio, "proyecto propio con conversación ajena")):
            rutas = [f"/projects/{base}/notebooks/{cid}", f"/projects/{base}/notebooks/{cid}/download"]
            if base == pid:
                rutas.insert(0, f"/projects/{base}/notebooks")
            respuestas = [ctx.api("GET", ruta, cuenta="segunda", etiqueta=f"{alias} {n + 1}")
                          for n, ruta in enumerate(rutas)]
            ctx.exige(f"{alias}: 404 sin código, listas ni archivos",
                      all(r.status_code == 404 and sin_contenido(r) for r in respuestas))
        respuestas = [ctx.api("GET", f"/projects/{pid}/notebooks{fin}", cuenta=None, etiqueta=f"sin sesión {n + 1}")
                      for n, fin in enumerate(("", f"/{cid}", f"/{cid}/download"))]
        ctx.exige("Sin sesión: 401 sin contenido",
                  all(r.status_code == 401 and sin_contenido(r) for r in respuestas))
    finally:
        borrado = ctx.rest("DELETE", "segunda", params={"id": f"eq.{propio}"})
        queda = ctx.rest("GET", "segunda", params={"id": f"eq.{propio}", "select": "id"}).json()
        ctx.anota(f"Borrado del proyecto de la segunda cuenta → {borrado.status_code}, filas restantes {len(queda)}.")
        ctx.cierre = (f"Proyecto vacío de la segunda cuenta: borrado {borrado.status_code}, filas restantes {len(queda)}. "
                      "El proyecto de los casos con agente no se modificó.")
    return "La propietaria recibió 200; la cuenta ajena 404 y sin sesión 401, sin contenido."


API = {
    "4.24": caso_api(notebooks_ajenos),
    "1.6": salud_y_cors,
    "1.12": disponibilidad,
    "1.9": caso_api(lectura_minima),
    "1.19": caso_api(sin_credencial),
    "1.20": caso_api(token_invalido),
    "2.2": caso_api(limites_contexto),
    "2.4": caso_api(aislamiento),
    "2.11": caso_api(longitud_contexto),
    "2.21": caso_api(archivo_ajeno),
    "3.2": caso_api(csv_tolerante),
    "3.3": caso_api(estadisticos),
    "3.13": caso_api(rechazo("vacio.csv", b"", "vacío")),
    "3.14": caso_api(sin_registros),
    "3.15": caso_api(rechazo("parece-tabla.csv", b"%PDF-1.7\n\x00\x07\x1f\x00\x02\x00BX\n", "binarios")),
    "3.16": caso_api(duplicados),
    "3.17": caso_api(barras),
    "3.18": caso_api(rechazo("tabla.arff", b"@relation m\n@attribute valor numeric\n@data\n1\n", "CSV")),
    "3.21": caso_api(objeto_privado),
}
