"""Única fuente de los entregables: matriz.json, las fichas, resultado.json y consola.txt."""

import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from textos import REDACCION

PRUEBAS = Path(__file__).resolve().parents[1]
REPO = PRUEBAS.parent
RESPONSABLE = "Andrea Yengle"
FECHA = "14 de diciembre de 2026"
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

# Capturas tomadas el 14 de diciembre de 2026 en la web publicada, guardadas fuera del repositorio.
# (archivo, descripción, tomada durante la comprobación del caso). Ninguna cambia el estado de un caso.
FIGURAS = {
    "1": [("1_acceso_desde_dashboard", "Pantalla de acceso tras abrir el panel sin sesión", False)],
    "1.1": [("1.1_correo_no_valido", "Validación del correo en el formulario de acceso", False)],
    "1.3": [("1.3_panel_con_sesion_iniciada", "Panel después de recargar con la sesión iniciada", False)],
    "1.4": [("1.4_formulario_y_aviso", "Registro con el aviso de confirmación", True),
            ("1.4_panel_tras_confirmar", "Panel tras confirmar la cuenta", True)],
    "1.5": [("1.5_ruta_privada_sin_sesion", "Acceso al abrir una ruta privada tras cerrar sesión", False)],
    "1.7": [("1.7_acceso_desde_datos", "Formulario de acceso tras la redirección desde Datos", False)],
    "1.10": [("1.10_panel_de_proyectos", "Panel de proyectos tras iniciar sesión", False)],
    "1.13": [("1.13_contrasena_vacia", "Validación de contraseña vacía", False)],
    "1.18": [("1.18_conversacion_recuperada", "Conversación con su tabla recuperada al volver a entrar", False)],
    "2.1": [("2.1_panel_con_ambos_tipos", "Panel con un proyecto de tesis y otro general", False)],
    "2.3": [("2.3_revision_del_contexto", "Revisión del contexto antes de guardarlo", False),
            ("2.3_contexto_confirmado", "Contexto confirmado después de recargar", False)],
    "2.8": [("2.8_nombre_vacio", "Aviso al crear un proyecto sin nombre", False)],
    "2.9": [("2.9_nombre_en_el_limite", "Nombre detenido en 120 caracteres", False)],
    "2.10": [("2.10_descripcion_en_el_limite", "Descripción detenida en 2.000 caracteres", False)],
    "2.16": [("2.16_proyecto_actualizado", "Descripción guardada en el panel", False)],
    "2.17": [("2.17_confirmacion_de_borrado", "Confirmación antes de eliminar un proyecto", False),
             ("2.17_enlace_antiguo", "Enlace de un proyecto ya eliminado", False)],
    "2.18": [("2.18_tipo_bloqueado", "Tipo de proyecto bloqueado al editar", False)],
    "2.19": [("2.19_frecuencias_en_el_chat", "Frecuencias de distrito en el chat", False),
             ("2.19_frecuencias_en_resultados", "Las mismas frecuencias en Resultados", False)],
    "2.20": [("2.20_descriptivos_con_titulo", "Título del contexto y descriptivos de edad en el chat", False)],
    "3.4": [("3.4_dataset_e_instrumento_en_datos", "Dataset e instrumento en Datos", False)],
    "3.20": [("3.20_sin_instrumento", "Conversación sin instrumento", False),
             ("3.20_registros_y_perfil", "Registros y perfil del dataset en Datos", False)],
    "4": [("4_registros_en_datos", "Registros originales en Datos", False)],
    "4.1": [("4.1_revision_de_cambios", "Revisión con el cambio sugerido, sin aplicar", False),
            ("4.1_dataset_corregido", "Archivo corregido con su lista de cambios", False)],
    "4.2": [("4.2_histograma_chat", "Histograma en el chat publicado", True)],
    "4.7": [("4.7_datos_vacio", "Datos sin archivos", False),
            ("4.7_resultados_vacio", "Resultados sin análisis", False)],
    "4.9": [("4.9_instrumento_en_datos", "Instrumento Excel con su descarga original", False)],
    "4.10": [("4.10_filtro_con_tilde", "Búsqueda con mayúsculas y tilde", False),
             ("4.10_filtro_sin_coincidencias", "Búsqueda sin coincidencias", False)],
    "4.11": [("4.11_formato_doc_rechazado", "Aviso ante un archivo DOC", False),
             ("4.11_formato_ods_rechazado", "Aviso ante un archivo ODS", False)],
    "4.12": [("4.12_analisis_recuperado", "Análisis guardado en Resultados, con sus filtros", False)],
    "4.13": [("4.13_cambio_indicado", "Cambio indicado para un archivo SAV", False),
             ("4.13_xlsx_corregido", "Archivo corregido, que se entrega en XLSX", False)],
    "4.14": [("4.14_hoja2_despues_de_recargar", "Hoja2 en Datos después de recargar", True)],
    "4.19": [("4.19_notebook_de_la_conversacion", "Notebook de una conversación con su descarga", False)],
    "4.22": [("4.22_notebook_listo_para_descargar", "Notebook de un análisis, listo para descargar", False)],
    "4.23": [("4.23_notebooks_vacio", "Notebooks sin análisis", True)],
    "5.1": [("5.1_descripcion_sin_calculos", "Descripción de los datos al adjuntarlos", False)],
    "5.2": [("5.2_cifra_y_codigo_no_mostrado", "Resultado guardado y respuesta a la petición de código", False)],
    "5.3": [("5.3_instrumento_y_columnas", "Correspondencia y discrepancia del instrumento", False)],
    "5.4": [("5.4_columna_inexistente", "Respuesta ante una columna que no existe", False)],
    "5.5": [("5.5_ajustes_de_lectura", "Ajustes de lectura declarados en el chat", False)],
    "5.7": [("5.7_pide_aclarar", "Pregunta de aclaración ante una petición ambigua", False)],
    "5.8": [("5.8_descriptivos_sin_instrumento", "Descriptivos de tres casos en una tesis sin instrumento", False)],
    "5.9": [("5.9_grafico_en_el_chat", "Gráfico de barras en el chat", False)],
}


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
        selenium = tipo == "e2e" and r["campaña"].startswith("E2E-")
        if f"**{r['estado']}**" not in secciones["Resultado obtenido y evidencia"]:
            raise ValueError(f"{ident}: la ficha y resultado.json no coinciden.")
        por_area[area] += 1
        por_prefijo[PREFIJOS[tipo]] += 1
        figuras = [] if selenium else FIGURAS.get(ident, [])
        casos.append({
            "id": ident, "tipo": tipo, "clase": TIPOS[tipo], "area": area, "titulo": titulo,
            "severidad": severidad, "estado": r["estado"], "resultado": r,
            "cp": f"CP-{AREAS.index(area) + 1}.{por_area[area]}",
            "informe_id": f"{PREFIJOS[tipo]}-{por_prefijo[PREFIJOS[tipo]]:02}",
            "rol": _rol(ident, r["entorno"]), "entorno": r["entorno"],
            "revision": (r["revisión_despliegue"] or r["revisión_pruebas"])[:7],
            "precondiciones": plano(secciones["Entorno y precondiciones"]).split(". ", 1)[-1],
            "escenario": plano(secciones["Escenario y entradas"]),
            "procedimiento": plano(secciones["Procedimiento y comando"].split("Desde la raíz")[0]),
            "esperado": plano(secciones["Resultado esperado"]),
            "real": r["resultado_obtenido"] if selenium else REDACCION.get(ident, r["resultado_obtenido"]),
            "criterios": r["criterios"], "limpieza": r["limpieza"], "selenium": selenium,
            "consola": consola(carpeta), "figuras": figuras,
            "ruta": carpeta.relative_to(REPO).as_posix(),
            "archivos": r["evidencia"],
        })
    for caso in casos:
        privado("\n".join([caso["escenario"], caso["procedimiento"], caso["esperado"], caso["real"],
                           caso["consola"]]), caso["id"])
    return casos


def procedencia(caso):
    """Entorno, campaña, revisión y momento de la ejecución que respalda el resultado."""
    r = caso["resultado"]
    inicio = r["inicio_utc"]
    lugar, revision = (("Despliegue", "revisión desplegada") if r["entorno"] == "despliegue"
                       else ("Local o integración continua", "revisión de pruebas"))
    return (f"{lugar} · campaña {r['campaña']} · {revision} {caso['revision']} · "
            f"{inicio[8:10]}/{inicio[5:7]}/{inicio[:4]}, {inicio[11:16]} UTC")


def procedencias(casos):
    """Casos agrupados por campaña y revisión probada; el despliegue va primero."""
    grupos = {}
    for caso in casos:
        r = caso["resultado"]
        lugar = f"Despliegue {caso['revision']}" if r["entorno"] == "despliegue" else "Local o integración continua"
        grupos.setdefault((r["campaña"], lugar), []).append(caso)
    return dict(sorted(grupos.items(), key=lambda g: (g[0][0], g[0][1].startswith("Local"), g[1][0]["resultado"]["inicio_utc"])))


def ruta_captura(carpeta, nombre):
    rutas = [carpeta / f"{nombre}{final}" for final in ("_2026-12-14.png", ".png", ".jpg")]
    encontrada = next((ruta for ruta in rutas if ruta.is_file()), None)
    if encontrada is None:
        raise FileNotFoundError(f"Falta la captura {nombre} en {carpeta}.")
    return encontrada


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
