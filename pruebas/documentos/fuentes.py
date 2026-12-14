"""Única fuente de los entregables: matriz.json, las fichas, resultado.json y consola.txt."""

import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from textos import REDACCION

PRUEBAS = Path(__file__).resolve().parents[1]
REPO = PRUEBAS.parent
RESPONSABLE = "Melissa Yengle"
FECHA = "14 de diciembre de 2026"
HISTORICA = "108606e"  # revisión con las capturas de la campaña anterior
AREAS = ("Acceso", "Proyectos y contexto", "Ingesta e instrumentos", "Datos y resultados", "Terra")
TIPOS = {
    "humo": "Humo", "e2e": "E2E", "funcional": "Funcional", "unitaria": "Unitaria",
    "caja-blanca": "Caja blanca", "caja-negra": "Caja negra", "carga": "Carga",
    "integracion": "Integración", "agentes": "Agentes",
}
INFORMES = (
    ("HU", "Pruebas de Humo Statia", "humo"),
    ("E2E", "Pruebas E2E Statia", "e2e"),
    ("FU", "Pruebas Funcionales Statia", "funcional"),
    ("UN", "Pruebas Unitarias Statia", "unitaria"),
    ("CB", "Pruebas de Caja blanca Statia", "caja-blanca"),
    ("CN", "Pruebas de Caja negra Statia", "caja-negra"),
    ("CA", "Pruebas de Carga Statia", "carga"),
    ("IN", "Pruebas de Integración Statia", "integracion"),
    ("AG", "Pruebas de Agentes (Terra) Statia", "agentes"),
)
# Los prefijos compartidos se conservan para no cambiar los identificadores ya entregados.
PREFIJOS = {
    "humo": "HU", "e2e": "EF", "funcional": "EF", "unitaria": "UB", "caja-blanca": "UB",
    "caja-negra": "CN", "carga": "CA", "integracion": "IT", "agentes": "IT",
}
ESTADOS = {
    "PASE": "PASE", "OBSERVADO": "PASE CON OBSERVACIÓN", "FALLA": "FALLA", "NO EJECUTADO": "NO EJECUTADA",
}
PRIVADO = re.compile(
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}"
    r"|\beyJ[A-Za-z0-9_-]{15,}\.|\bsk-(?:proj-)?[\w-]{15,}|\bsb_secret_[\w-]{8,}"
    r"|\bBearer\s+[\w./+=-]{16,}|\b[A-Z]:[/\\]Users[/\\]",
    re.IGNORECASE,
)
ANONIMOS = {"1", "1.1", "1.6", "1.7", "1.12", "1.13", "1.19", "4.4"}
DOS_CUENTAS = {"2.4", "2.21", "3.21", "4.24"}

# Capturas existentes: ninguna se tomó en esta campaña y ninguna cambia el estado de un caso.
# ("previa", archivo en la carpeta del caso en HISTORICA, descripción) o ("manual", número de figura, descripción).
_PREVIAS = {
    "1": [("acceso-local", "Pantalla de acceso tras abrir una ruta privada")],
    "1.7": [("acceso", "Formulario de acceso tras la redirección desde Datos")],
    "1.10": [("panel-enmascarado", "Panel de proyectos tras el inicio de sesión")],
    "1.1": [("validacion-local", "Validación local del formulario de acceso"),
            ("credencial-rechazada", "Rechazo de una credencial incorrecta")],
    "1.2": [("contraseñas-discrepantes", "Aviso al confirmar una contraseña distinta")],
    "1.13": [("validacion-enmascarada", "Validación de contraseña vacía")],
    "2.8": [("nombre-vacio", "Validación del nombre de proyecto")],
    "2.9": [("longitud-limite", "Nombre de proyecto en su longitud límite")],
    "2.10": [("longitud-limite", "Descripción en su longitud límite")],
    "4.3": [("tabla-ancha-en-datos", "Aviso de Datos para una tabla demasiado ancha")],
    "1.18": [("conversacion-recuperada", "Conversación recuperada tras volver a entrar")],
    "1.4": [("1_formulario", "Formulario de registro"), ("2_correo", "Correo de confirmación recibido"),
            ("3_confirmado_panel", "Panel tras confirmar la cuenta")],
    "2.19": [("frecuencias-en-resultados", "Frecuencias guardadas en Resultados")],
    "2.20": [("tesis-con-contexto", "Chat del proyecto de tesis; la pantalla de Resultados que falla no tiene captura")],
    "3.20": [("dataset-sin-instrumento", "Dataset adjunto sin instrumento")],
    "4.13": [("diagnostico-sav", "Revisión del archivo SAV"), ("copia-xlsx-disponible", "Copia XLSX disponible")],
    "4.14": [("segunda-hoja-recuperada", "Segunda hoja recuperada tras recargar")],
    "4.2": [("chat-analisis", "Análisis en el chat"), ("resultados-y-zip", "Resultados y descarga del ZIP")],
    "1.5": [("cierre-de-sesion", "Pantalla tras cerrar la sesión")],
    "2.1": [("proyectos-guardados", "Proyectos general y de tesis en el panel")],
    "2.16": [("descripcion-persistida", "Descripción conservada tras recargar")],
    "2.17": [("enlace-eliminado", "Enlace de un proyecto eliminado")],
    "2.18": [("tipo-bloqueado", "Tipo de proyecto bloqueado al editar")],
    "2.3": [("revisar-contexto", "Revisión del contexto importado"), ("limite-de-importacion", "Límite de importación"),
            ("contexto-confirmado", "Contexto confirmado")],
    "3.4": [("instrumento-y-dataset", "Instrumento y dataset adjuntos")],
    "4": [("datos-y-registros", "Perfil y registros en Datos")],
    "4.1": [("revision-correccion", "Revisión previa a la corrección"), ("archivo-corregido", "Archivo corregido")],
    "4.10": [("filtro-sin-tildes", "Búsqueda que ignora tildes"), ("sin-coincidencias", "Filtro sin coincidencias")],
    "4.11": [("doc-rechazado", "Rechazo de un DOC"), ("ods-rechazado", "Rechazo de un ODS")],
    "4.12": [("filtro-tras-recargar", "Resultados filtrados tras recargar")],
    "4.7": [("datos-vacio", "Datos sin archivos"), ("resultados-vacio", "Resultados sin análisis")],
    "4.8": [("error-listado", "Error al listar archivos"), ("listado-recuperado", "Listado recuperado al reintentar")],
    "4.9": [("descarga-instrumento", "Descarga del instrumento")],
    "5.1": [("bienvenida-sin-analisis", "Bienvenida sin análisis"), ("descripcion-sin-calculo", "Descripción sin cálculo")],
    "5.2": [("codigo-no-expuesto", "Respuesta sin código")],
    "5.3": [("instrumento-correspondiente", "Instrumento que corresponde"),
            ("instrumento-no-correspondiente", "Instrumento que no corresponde")],
    "5.4": [("columna-inexistente", "Columna inexistente")],
    "5.5": [("ajustes-de-lectura", "Ajustes de lectura declarados")],
    "5.7": [("repeticion-aclaracion", "Terra pide aclarar la comparación")],
    "5.8": [("tesis-sin-instrumento", "Análisis de tesis sin instrumento")],
    "5.9": [("histograma-en-chat", "Histograma en el chat"), ("histograma-en-resultados", "Histograma en Resultados")],
}
_MANUAL = {
    "4.19": [(11, "Notebooks: conversación, código, resultados guardados y descarga")],
    "4.20": [(14, "Confirmación de la carga del archivo original en el notebook")],
    "4.22": [(16, "Tabla y gráfico calculados por el notebook en Google Colab")],
}
FIGURAS = {caso: [("previa", a, d) for a, d in lista] for caso, lista in _PREVIAS.items()}
FIGURAS.update({caso: [("manual", n, d) for n, d in lista] for caso, lista in _MANUAL.items()})


def leer(ruta):
    return ruta.read_text(encoding="utf-8-sig")


def privado(texto, donde):
    if PRIVADO.search(texto):
        raise ValueError(f"{donde}: hay un correo, token o ruta personal que debe enmascararse.")
    return texto


def plano(markdown):
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown).replace("**", "").replace("`", "").strip()


def fecha_larga(iso):
    meses = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
             "octubre", "noviembre", "diciembre")
    d = date.fromisoformat(iso[:10])
    return f"{d.day} de {meses[d.month - 1]} de {d.year}"


def campana():
    return json.loads(leer(PRUEBAS / "campana.json"))


def metadatos():
    datos = campana()
    return {"responsable": RESPONSABLE, "fecha": FECHA, "campaña": datos["id"],
            "revision": datos["revision_despliegue"][:7]}


def consola(carpeta):
    """Cuerpo de consola.txt, sin la cabecera ni el cierre que repiten la ficha."""
    lineas = leer(carpeta / "consola.txt").splitlines()
    inicio = next(i for i, linea in enumerate(lineas) if linea.startswith("Precondiciones:")) + 1
    cuerpo = [linea for linea in lineas[inicio:] if not linea.startswith(("Estado: ", "Limpieza: "))]
    return "\n".join(cuerpo).strip()


def _rol(caso, entorno):
    if entorno != "despliegue":
        return "Ejecución aislada, sin cuenta"
    if caso == "1.4":
        return "Usuaria nueva"
    if caso in DOS_CUENTAS:
        return "Propietaria y segunda cuenta"
    return "Visitante sin sesión" if caso in ANONIMOS else "Cuenta principal de pruebas"


def cargar_casos():
    casos, por_area, por_prefijo = [], Counter(), Counter()
    for ident, tipo, area, titulo, severidad, _, _ in json.loads(leer(PRUEBAS / "matriz.json")):
        carpeta = PRUEBAS / tipo / ident
        ficha = leer(carpeta / "README.md")
        secciones = {nombre: cuerpo.strip() for nombre, cuerpo in
                     re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", ficha, re.S | re.M)}
        r = json.loads(leer(carpeta / "resultado.json"))
        if f"**{r['estado']}**" not in secciones["Resultado obtenido y evidencia"]:
            raise ValueError(f"{ident}: la ficha y resultado.json no coinciden.")
        por_area[area] += 1
        por_prefijo[PREFIJOS[tipo]] += 1
        figuras = FIGURAS.get(ident, [])
        casos.append({
            "id": ident, "tipo": tipo, "clase": TIPOS[tipo], "area": area, "titulo": titulo,
            "severidad": severidad, "estado": r["estado"], "resultado": r,
            "cp": f"CP-{AREAS.index(area) + 1}.{por_area[area]}",
            "informe_id": f"{PREFIJOS[tipo]}-{por_prefijo[PREFIJOS[tipo]]:02}",
            "rol": _rol(ident, r["entorno"]), "entorno": r["entorno"],
            "precondiciones": plano(secciones["Entorno y precondiciones"]).split(". ", 1)[-1],
            "escenario": plano(secciones["Escenario y entradas"]),
            "procedimiento": plano(secciones["Procedimiento y comando"].split("Desde la raíz")[0]),
            "esperado": plano(secciones["Resultado esperado"]),
            "real": REDACCION.get(ident, r["resultado_obtenido"]), "criterios": r["criterios"], "limpieza": r["limpieza"],
            "consola": consola(carpeta), "figuras": figuras,
            "ruta": carpeta.relative_to(REPO).as_posix(),
            "archivos": r["evidencia"],
        })
    for caso in casos:
        privado("\n".join([caso["escenario"], caso["procedimiento"], caso["esperado"], caso["real"],
                           caso["consola"]]), caso["id"])
    return casos


def contar(casos):
    """PASE, OBSERVADO, FALLA, NO EJECUTADO y total."""
    estados = Counter(caso["estado"] for caso in casos)
    return [estados[estado] for estado in ESTADOS] + [len(casos)]


def total_texto(casos):
    pase, observado, falla, no_ejecutado, total = contar(casos)
    return (f"{total} casos · {pase} PASE · {observado} OBSERVADO · {falla} FALLA · "
            f"{no_ejecutado} NO EJECUTADO")


def total_excel(casos):
    pase, observado, falla, no_ejecutado, total = contar(casos)
    return (f"{total} casos · {pase} PASE · {observado} PASE CON OBSERVACIÓN · {falla} FALLA · "
            f"{no_ejecutado} NO EJECUTADA")
