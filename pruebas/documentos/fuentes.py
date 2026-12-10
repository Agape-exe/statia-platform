"""Lee las fichas de ejecución y prepara una sola fuente para los entregables."""

import json
import re
from collections import Counter
from pathlib import Path

PRUEBAS = Path(__file__).resolve().parents[1]
AREAS = ("Acceso", "Proyectos y contexto", "Ingesta e instrumentos", "Datos y resultados", "Terra")
TIPOS = {
    "humo": "Humo", "e2e": "E2E", "funcional": "Funcional", "unitaria": "Unitaria",
    "caja-blanca": "Caja blanca", "caja-negra": "Caja negra", "carga": "Carga",
    "integracion": "Integración", "agentes": "Agentes",
}
INFORMES = (
    ("Humo", "HU", ("humo",)),
    ("E2E y funcional", "EF", ("e2e", "funcional")),
    ("Unitarias y caja blanca", "UB", ("unitaria", "caja-blanca")),
    ("Caja negra", "CN", ("caja-negra",)),
    ("Carga", "CA", ("carga",)),
    ("Integración y Agentes (Terra)", "IT", ("integracion", "agentes")),
)
ESTADOS = {
    "PASE": "PASE", "OBSERVADO": "PASE CON OBSERVACIÓN", "FALLA": "FALLA", "NO EJECUTADO": "NO EJECUTADA",
}
CUENTAS = {
    "1.1": "Visitante", "1.3": "Usuaria autenticada", "1.4": "Usuaria nueva",
    "1.5": "Usuaria autenticada", "2.1": "Propietaria del proyecto",
    "2.3": "Propietaria de proyecto de tesis", "2.4": "Propietaria y segunda cuenta",
    "3.4": "Propietaria del proyecto", "4": "Propietaria del proyecto",
    "4.1": "Propietaria del proyecto", "4.2": "Propietaria del proyecto",
    "5": "Propietaria del proyecto", "5.1": "Propietaria del proyecto",
    "5.2": "Propietaria del proyecto", "5.3": "Propietaria del proyecto",
    "5.4": "Propietaria del proyecto", "5.5": "Propietaria del proyecto",
    "5.7": "Propietaria de proyecto general", "5.8": "Propietaria de proyecto de tesis",
    "5.9": "Propietaria de proyecto general",
    "1.9": "Usuaria autenticada", "1.10": "Usuaria autenticada",
    "2.8": "Usuaria autenticada", "2.9": "Usuaria autenticada", "2.10": "Usuaria autenticada",
    "1.18": "Usuaria autenticada", "1.20": "Propietaria con credencial válida e inválida",
    "2.16": "Propietaria del proyecto", "2.17": "Propietaria del proyecto",
    "2.18": "Propietaria del proyecto", "2.19": "Propietaria de proyecto general",
    "2.20": "Propietaria de proyecto de tesis", "2.21": "Propietaria y segunda cuenta",
    "3.20": "Propietaria de proyecto de tesis", "3.21": "Propietaria, segunda cuenta y visitante",
    "4.7": "Propietaria del proyecto", "4.8": "Propietaria del proyecto",
    "4.9": "Propietaria del proyecto", "4.10": "Propietaria del proyecto",
    "4.11": "Propietaria del proyecto", "4.12": "Propietaria del proyecto",
    "4.13": "Propietaria del proyecto", "4.14": "Propietaria del proyecto", "4.16": "Propietaria del proyecto",
    "4.17": "Propietaria del proyecto",
}
SIN_SESION = {"1", "1.2", "1.6", "1.7", "1.8", "1.12", "1.13", "1.19", "4.4"}
ASEGURAR_PRIVACIDAD = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b(?:eyJ[A-Za-z0-9_-]{15,}\.|sk-(?:proj-)?[\w-]{15,})", re.IGNORECASE)


def leer(ruta):
    return ruta.read_text(encoding="utf-8-sig")


def texto(markdown):
    texto_plano = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown)
    texto_plano = texto_plano.replace("**", "").replace("`", "")
    texto_plano = re.sub(r"\s*=+\s*", " ", texto_plano).strip()
    if ASEGURAR_PRIVACIDAD.search(texto_plano):
        raise ValueError("Una ficha contiene texto que requiere enmascaramiento antes de generar.")
    return texto_plano


def metadatos():
    indice = leer(PRUEBAS / "README.md")
    campos = dict(re.findall(r"^- \*\*(.+?)\*\* · (.+)$", indice, re.MULTILINE))
    return {
        "plan": campos["Plan"], "fecha": campos["Fecha"],
        "autora": campos["Autoría del repositorio"].split(" (")[0],
        "base": texto(campos["Base"]), "rama": texto(campos["Rama"]),
    }


def cargar_casos():
    casos = []
    por_area = Counter()
    por_informe = Counter()
    por_tipo = {tipo: (nombre, prefijo) for nombre, prefijo, tipos in INFORMES for tipo in tipos}
    identificadores = set()
    for anterior, tipo, area, titulo, severidad, _, _ in json.loads(leer(PRUEBAS / "matriz.json")):
        if anterior in identificadores:
            raise ValueError(f"Identificador duplicado en la matriz: {anterior}")
        identificadores.add(anterior)
        carpeta = PRUEBAS / tipo / anterior
        ficha = leer(carpeta / "README.md")
        partes = re.split(r"^## (.+)$", ficha, flags=re.MULTILINE)
        secciones = dict(zip(partes[1::2], partes[2::2]))
        estado, real = re.match(r"\*\*(.+?)\*\* · (.+)", secciones["Resultado y estado final"].strip()).groups()
        if real.endswith('..') and not real.endswith('...'):
            real = real[:-1]
        registro = json.loads(leer(carpeta / "resultado.json"))
        if registro["estado"] != estado:
            raise ValueError(f"Estado distinto entre README y resultado.json en {anterior}")

        evidencias = list(dict.fromkeys(registro.get("evidencia", []) + [
            enlace for enlace in re.findall(r"\]\(([^)]+)\)", secciones["Resultado y estado final"])
            if Path(enlace).suffix.lower() in (".png", ".txt", ".jpg", ".jpeg")
        ]))
        for archivo in evidencias:
            if Path(archivo).name != archivo or not (carpeta / archivo).is_file():
                raise ValueError(f"Evidencia ausente o fuera de la ficha: {anterior} / {archivo}")

        procedimiento = secciones["Procedimiento"].strip()
        pasos = re.split(r"\n\s*(?:\d+[.)]|-)\s+|\n\s*\n", procedimiento)
        pasos = [texto(re.sub(r"^(?:\d+[.)]|-)\s+", "", paso)) for paso in pasos if paso.strip()]
        # La ficha del alta manual documenta dos acciones en un solo párrafo.
        if anterior == "1.4" and len(pasos) == 1:
            pasos = re.split(r"(?<=\.) (?=Abrió )", pasos[0])
        notas = {titulo: texto(contenido) for titulo, contenido in secciones.items() if titulo not in (
            "Escenario, datos de entrada y entorno", "Salida esperada", "Resultado y estado final", "Procedimiento",
        )}
        informe, prefijo = por_tipo[tipo]
        por_area[area] += 1
        por_informe[prefijo] += 1
        casos.append({
            "anterior": anterior, "cp": f"CP-{AREAS.index(area) + 1}.{por_area[area]}",
            "id_informe": f"{prefijo}-{por_informe[prefijo]:02}", "informe": informe,
            "tipo": tipo, "clase": TIPOS[tipo], "area": area, "titulo": texto(titulo),
            "severidad": severidad, "estado": estado, "estado_excel": ESTADOS[estado],
            "datos": texto(secciones["Escenario, datos de entrada y entorno"]),
            "esperado": texto(secciones["Salida esperada"]), "real": texto(real),
            "pasos": pasos, "notas": notas, "evidencias": evidencias,
            "rol": CUENTAS.get(anterior, "Visitante" if anterior in SIN_SESION else "No aplica"),
            "login": "cuenta de pruebas" if anterior in CUENTAS else (
                "Sin sesión" if anterior in SIN_SESION else "No aplica"
            ),
            "ruta": carpeta.relative_to(PRUEBAS.parent).as_posix(),
        })
    return casos


def contar(casos):
    estados = Counter(caso["estado"] for caso in casos)
    return [estados[estado] for estado in ESTADOS] + [sum(estados.values())]
