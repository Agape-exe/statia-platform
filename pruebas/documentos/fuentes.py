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
INFORMES_INICIALES = (
    ("Humo", "HU", ("humo",)),
    ("E2E y funcional", "EF", ("e2e", "funcional")),
    ("Unitarias y caja blanca", "UB", ("unitaria", "caja-blanca")),
    ("Caja negra", "CN", ("caja-negra",)),
    ("Carga", "CA", ("carga",)),
    ("Integración y Agentes (Terra)", "IT", ("integracion", "agentes")),
)
INFORMES = (
    ("Humo", "HU", ("humo",)),
    ("E2E", "E2E", ("e2e",)),
    ("Funcionales", "FU", ("funcional",)),
    ("Unitarias", "UN", ("unitaria",)),
    ("Caja blanca", "CB", ("caja-blanca",)),
    ("Caja negra", "CN", ("caja-negra",)),
    ("Carga", "CA", ("carga",)),
    ("Integración", "IN", ("integracion",)),
    ("Agentes (Terra)", "AG", ("agentes",)),
)


def titulo_informe(nombre):
    preposicion = "" if nombre in ("E2E", "Funcionales", "Unitarias") else " de"
    return f"Pruebas{preposicion} {nombre} Statia"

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

# Síntesis del resultado registrado cuando la primera frase omite el hallazgo
# o el resultado original es una salida de consola o una medición extensa.
RESUMENES_EXCEL = {
    "1.2": "Se verificaron las longitudes de 7 y 8 caracteres y el rechazo de una confirmación distinta",
    "1.4": "El enlace recibido por correo confirmó el registro y abrió el panel con la sesión iniciada",
    "1.6": "La salud devolvió HTTP 200 y CORS admitió el origen de Vite y rechazó el ajeno",
    "1.10": "El inicio de sesión abrió el panel y el listado de proyectos devolvió HTTP 200",
    "1.12": "La API pública y la aplicación web devolvieron HTTP 200",
    "1.16": "La selección cubrió las 28 líneas y las 4 ramas de auth.py",
    "1.17": "La selección cubrió las 50 líneas y las 4 ramas de config.py",
    "1.18": "La ruta exigió iniciar sesión y luego recuperó la conversación con su título",
    "1.20": "FastAPI devolvió HTTP 401 con el token inválido y HTTP 200 con la sesión válida",
    "2": "Vitest aprobó las 131 pruebas de los 18 archivos ejecutados",
    "2.2": "La comprobación local de bordes aprobó el caso seleccionado",
    "2.3": "El navegador admitió 100.000 bytes, rechazó 100.001 y recuperó el contexto guardado al recargar",
    "2.5": "PGlite aprobó las 11 comprobaciones de la suite local",
    "2.11": "El contexto de 16.000 caracteres obtuvo HTTP 200 y el de 16.001 obtuvo 422",
    "2.13": "Vitest aprobó la prueba seleccionada",
    "2.15": "Se midió la cobertura de líneas y ramas de la API, el modelo y el servicio de contexto",
    "2.16": "La descripción editada persistió al recargar y cancelar no envió un PATCH",
    "2.17": "Cancelar conservó el proyecto y confirmar lo eliminó sin afectar al proyecto testigo",
    "2.18": "El tipo quedó bloqueado en la interfaz y el proyecto conservó el modo general",
    "2.20": "El chat recuperó el contexto de tesis y el manifiesto confirmó 58 observaciones y 2 perdidos",
    "2.22": "Aplicaron las 13 migraciones y reaplicar la última conservó las restricciones y la privacidad",
    "3": "Suite de Windows aislada por módulo. Pasaron 1.047 pruebas con una omisión",
    "3.1": "El lector registró 39 % de cobertura en la selección y 64 % en la medición directa de perfilado y lectura",
    "3.2": "Pasaron las tres comprobaciones locales de bordes seleccionadas",
    "3.3": "Pasaron las cinco comprobaciones locales de bordes seleccionadas",
    "3.4": "Se asociaron el DOCX y el CSV con roles distintos y el CSV mostró cuatro filas en Datos",
    "3.5": "Pasó la comprobación local de bordes seleccionada",
    "3.8": "El lector de texto cubrió 160 de 292 líneas y 54 de 132 ramas",
    "3.9": "Se midió la cobertura del lector de formatos estadísticos y de su detección de formatos",
    "3.10": "Se midió la cobertura de líneas y ramas de la ingesta y su proceso de trabajo",
    "3.11": "El perfilado cubrió 265 de 356 líneas y 78 de 130 ramas",
    "3.12": "El servicio de instrumentos cubrió 199 de 217 líneas y 88 de 106 ramas",
    "3.13": "El archivo vacío recibió HTTP 422 con el mensaje correspondiente",
    "3.14": "El CSV con encabezados y sin registros recibió HTTP 422",
    "3.15": "El contenido binario con extensión CSV se rechazó con HTTP 422",
    "3.16": "Se recuperaron dos filas y tres nombres distintos, con aviso de encabezado repetido",
    "3.17": "Las dos codificaciones conservaron las tildes y las columnas y reconocieron el separador vertical",
    "3.18": "El archivo ARFF recibió HTTP 422 con la lista de formatos admitidos",
    "3.19": "La lectura perfiló dos filas y rechazó la tercera con HTTP 422",
    "3.21": "Storage devolvió el original a la propietaria y rechazó tanto la cuenta ajena como la lectura pública",
    "4": "Datos mostró el puntaje y la descarga coincidió con el original byte a byte",
    "4.3": "Cinco CSV explorables. Para 1.000 columnas, aviso y descarga del original",
    "4.4": "La carga concurrente registró 15 respuestas HTTP 200 y 15 respuestas HTTP 401",
    "4.5": "Pasó la comprobación aislada del contrato de resultados",
    "4.6": "Se midió la cobertura de líneas y ramas de las exportaciones de chat y análisis",
    "4.8": "La interfaz mostró el error inyectado y el reintento recuperó el estado vacío con HTTP 200",
    "4.12": "El filtro aisló el resultado de la conversación, lo recuperó tras recargar y abrió su conversación de origen",
    "4.13": "El XLSX conservó las 60 filas y cambió solo 23 celdas de distrito, con el SAV original intacto",
    "4.14": "La hoja Mediciones conservó sus registros tras recargar y la descarga XLS conservó los bytes",
    "4.15": "La ingesta completó los tres tamaños y registró tiempo y memoria en CSV, TSV y XLS",
    "4.17": "Las cuatro consultas devolvieron el mismo perfil con HTTP 200",
    "4.18": "Los recuentos de las dos hojas permanecieron estables durante tres rondas",
    "5": "Se reutilizó el cálculo registrado y FastAPI devolvió el manifiesto persistido",
    "5.1": "Terra describió el dataset al adjuntarlo y ambas descripciones dejaron cero análisis guardados",
    "5.2": "La cifra coincidió con el manifiesto y la respuesta omitió el código Python solicitado",
    "5.6": "Las dos variantes registradas coincidieron en media, tamaño muestral, marcadores y contenido del ZIP",
    "5.7": "La repetición de la petición ambigua dejó cero análisis guardados",
    "5.8": "La tesis usó un dataset sin instrumento y confirmó tres observaciones con media 61,5",
    "5.9": "El histograma se vio en Chat y Resultados y se abrió desde el ZIP descargado",
}

RESULTADOS_EXCEL = {
    "3": "Windows · 49 módulos aislados · 83 min 59 s. De 1.048 pruebas: 1.047 aprobadas, 0 fallos, 0 errores y 1 omisión (STATIA_WELCH_CSV).",
    "4.3": "Vista previa con 300 y 500 columnas (7,2 y 17,6 s). Con 1.000 columnas (7,7 s), aviso en Datos y descarga idéntica al original (10.044.001 bytes).",
    "5.7": "Turno 28. Terra pidió aclarar qué comparar. Una solicitud al proveedor y 0 análisis guardados.",
}

EVIDENCIAS_EXCEL = {
    "1.20": ("repeticion.txt",),
    "3": ("suite-estabilizada.txt", "diagnostico-estabilidad.txt"),
    "4.3": ("medicion-repetida.txt", "aviso-y-descarga.txt", "limpieza-verificada.txt"),
    "5.7": ("repeticion.txt", "repeticion-aclaracion.png"),
}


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
        "responsable": campos["Autoría del repositorio"].split(" (")[0],
        "base": texto(campos["Base"]),
        "rama": texto(campos.get("Rama del taller") or campos["Rama"]),
        "fecha_repeticion": campos.get("Repetición", campos["Fecha"]).split(",", 1)[0],
        "fecha_estabilizacion": campos["Estabilización del caso 3"].split(",", 1)[0],
    }


def cargar_casos(informes=INFORMES):
    casos = []
    por_area = Counter()
    por_informe = Counter()
    por_tipo_evidencia = Counter()
    por_tipo = {tipo: nombre for nombre, _, tipos in informes for tipo in tipos}
    prefijos = {tipo: prefijo for _, prefijo, tipos in INFORMES_INICIALES for tipo in tipos}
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
        informe, prefijo = por_tipo[tipo], prefijos[tipo]
        por_area[area] += 1
        por_informe[prefijo] += 1
        por_tipo_evidencia[tipo] += 1
        resultado = texto(real)
        ruta = carpeta.relative_to(PRUEBAS.parent).as_posix()
        frase = RESUMENES_EXCEL.get(anterior, re.split(r"\. (?=[A-ZÁÉÍÓÚÑ])", resultado, maxsplit=1)[0])
        salidas = sorted(archivo.name for archivo in carpeta.iterdir() if archivo.is_file()
                         and archivo.suffix.lower() in (".json", ".txt", ".png", ".jpg", ".jpeg"))
        archivos_excel = dict.fromkeys(["README.md", *EVIDENCIAS_EXCEL[anterior]]) if anterior in EVIDENCIAS_EXCEL else (
            dict.fromkeys(["README.md", "resultado.json", *evidencias, *salidas])
        )
        comentario_excel = f"{TIPOS[tipo]} — {frase.rstrip('.')}. Evidencia: {ruta}/ ({', '.join(archivos_excel)})"
        casos.append({
            "anterior": anterior, "cp": f"CP-{AREAS.index(area) + 1}.{por_area[area]}",
            "id_informe": f"{prefijo}-{por_informe[prefijo]:02}", "informe": informe,
            "numero_evidencia": por_tipo_evidencia[tipo], "tipo": tipo, "clase": TIPOS[tipo], "area": area, "titulo": texto(titulo),
            "severidad": severidad, "estado": estado, "estado_excel": ESTADOS[estado],
            "datos": texto(secciones["Escenario, datos de entrada y entorno"]),
            "esperado": texto(secciones["Salida esperada"]), "real": resultado,
            "real_excel": RESULTADOS_EXCEL.get(anterior, resultado),
            "comentario_excel": comentario_excel,
            "pasos": pasos, "notas": notas, "evidencias": evidencias,
            "rol": CUENTAS.get(anterior, "Visitante" if anterior in SIN_SESION else "No aplica"),
            "login": "cuenta de pruebas" if anterior in CUENTAS else (
                "Sin sesión" if anterior in SIN_SESION else "No aplica"
            ),
            "ruta": ruta,
        })
    return casos


def contar(casos):
    estados = Counter(caso["estado"] for caso in casos)
    return [estados[estado] for estado in ESTADOS] + [sum(estados.values())]


def total_excel(casos):
    pase, observado, falla, no_ejecutado, total = contar(casos)
    return (
        f'{total} casos · {pase} PASE · {observado} PASE CON OBSERVACIÓN · '
        f'{falla} FALLA · {no_ejecutado} NO EJECUTADA'
    )
