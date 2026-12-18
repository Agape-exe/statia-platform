"""Qué se ejecuta, dónde y cómo en cada caso. El oráculo de referencia está en ../matriz.json."""

from soporte.registro import MATRIZ, SOPORTE

BLANCA = f"{SOPORTE / 'caja_blanca.py'}"
NEGRA = f"{SOPORTE / 'caja_negra.py'}"

REQUISITOS = {
    "funcional": "Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.",
    "caja-negra": "Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.",
    "unitaria": "Funciones y componentes aislados. Corrección y mantenibilidad.",
    "caja-blanca": "Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.",
    "humo": "Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.",
    "integracion": "React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.",
    "agentes": "Objetivos, herramientas, consistencia, límites y trazabilidad del asistente.",
    "e2e": "Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.",
    "carga": "Sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad.",
}

# Sustituyen el texto de la matriz cuando el entorno o los datos cambian en esta campaña.
CAMBIOS = {
    # Casos cuyo texto de la matriz describía otro entorno; la ficha declara lo que se ejecutó.
    "1.7": ("Abrir en el navegador integrado, sin sesión, la URL profunda de Datos de un ID sintético.", None),
    "1.8": ("Auth del despliegue: ajustes públicos con la clave publicable y el inicio de sesión hecho a mano.", None),
    "1.9": ("Con la sesión de la cuenta de pruebas, listar los proyectos propios y descargar un original sintético.",
            "El listado propio responde 200 con la fila sintética y la descarga 200 con los mismos bytes."),
    "1.10": ("Entrar en el navegador integrado con la cuenta autorizada y observar el GET de proyectos del panel.", None),
    "1.13": (("Formulario de acceso publicado, sin sesión: arroba doble, dominio sin punto, espacio interno y correo "
              "válido con etiqueta pero contraseña vacía."), None),
    "1.18": (("Cuenta principal y conversación de prueba renombrada. Cerrar sesión, abrir su enlace directo y entrar "
              "de nuevo en el navegador integrado."), None),
    "1.20": ("Ruta de conversaciones de la API publicada con un Bearer inválido y con la sesión de la propietaria.", None),
    "2.2": (("PUT de contexto contra la API publicada en un proyecto de tesis sintético: 2000/2001 caracteres, 20/21 "
             "ítems, documento de más de 16000 y confirmación omitida o falsa."), None),
    "2.8": ("Creación de proyecto general en la web publicada: nombre vacío y nombre formado solo por espacios.", None),
    "2.9": ("Escribir 119, 120 y 121 caracteres en el nombre y observar la solicitud de alta de la web publicada.",
            "Admite 120, impide ingresar el carácter 121 y envía 120 en la solicitud de alta."),
    "2.10": (("Escribir 1.999, 2.000 y 2.001 caracteres en la descripción y observar la solicitud de alta de la web "
              "publicada."), "Admite 2.000, impide ingresar el carácter 2.001 y envía 2.000 en la solicitud de alta."),
    "2.11": (("PUT contra la API publicada de dos documentos con JSON canónico de 16.000 y 16.001 caracteres, con cada "
              "campo bajo su límite."), None),
    "2.16": (("Guardar la descripción de un proyecto temporal en la web publicada, cancelar una segunda edición y "
              "recargar."), None),
    "3.2": (("CSV sintéticos en UTF-8, UTF-16 y Windows-1252, con coma, punto y coma y tabulador, encabezados vacíos "
             "e ID 007, subidos por la API publicada."), None),
    "3.3": ("SAV, DTA, TSV, XLS y ODS sintéticos subidos por la API publicada.", None),
    "3.13": ("CSV de cero bytes subido por la API publicada.", None),
    "3.14": ("CSV con dos encabezados y ninguna fila de datos subido por la API publicada.", None),
    "3.15": ("Bytes binarios con cabecera PDF y extensión CSV subidos por la API publicada.", None),
    "3.16": ("CSV sintético con tres encabezados del mismo nombre y dos filas, subido por la API publicada.", None),
    "3.17": (("La misma tabla de dos filas, separada por barras verticales, como UTF-8 con BOM y como UTF-16 BE sin "
              "BOM, subida por la API publicada."), None),
    "3.18": ("Muestra mínima ARFF subida por la API publicada.", None),
    "3.21": (("Subir un dataset sintético por la API publicada. Leer el objeto exacto con la propietaria, una cuenta "
              "ajena, sin sesión y por la ruta pública, y después eliminarlo."), None),
    "4.2": (("Pedir en la web publicada descriptivos y un histograma sobre una columna con media conocida, abrir "
             "Resultados y descargar el ZIP."), None),
    "4.4": (("Treinta solicitudes al despliegue con diez concurrentes, a salud y a la lista de archivos sin "
             "credencial."), None),
    "4.7": ("Proyecto nuevo sin archivos ni análisis: abrir Datos y Resultados en la web publicada.", None),
    "4.11": ("En Corregir dataset de la web publicada, seleccionar un DOC y un ODS sintéticos, sin envío a OpenAI.",
             ("Ambos formatos se rechazan con indicación de los admitidos, no se abre revisión y el original se "
              "conserva.")),
    "4.16": (("Sesiones virtuales sobre la API publicada con la cuenta principal, en escalones de 10, 25, 30 y 50: "
              "lecturas continuas, ingestas y turnos de IA."),
             ("Cada escalón: error ≤ 1 %, p50 de lectura ≤ 800 ms, p95 por tipo de lectura ≤ 2500 ms, ingesta ≤ 45 s "
              "y turno ≤ 120 s. El escalón de 30 decide la aceptación y el de 50 mide el margen.")),
    "4.17": ("Cuatro exploraciones del mismo derivado recién subido a la API publicada.",
             None),
    "1": ("https://api.statia.me y https://app.statia.me sin sesión: salud, ruta privada y pantalla de acceso.", None),
    "1.2": (("Formulario de registro en jsdom con el alta sustituida por un doble: mínimo menos uno, mínimo exacto y "
            "confirmación distinta."), ("El formulario rechaza la longitud inferior y la confirmación distinta. La longitud "
            "exacta produce una sola llamada de alta al doble.")),
    "1.6": ("API publicada: GET /health y OPTIONS desde https://app.statia.me y desde un origen ajeno.",
            ("Salud HTTP 200 e identidad del servicio. El preflight de la web publicada responde 200 con permiso de "
            "origen y el ajeno responde 400 sin él.")),
    "1.19": ("API publicada, peticiones sin Authorization a conversaciones, resultados, corrección y contexto.", None),
    "3": (("Suite completa de backend/tests en GitHub Actions (Linux), un proceso de pytest por módulo, sobre el "
          "commit de la campaña."), "Todos los módulos terminan sin fallos ni errores y se declara el recuento y las omisiones."),
    "3.5": (None, None),
    "4.3": (("Ingesta real en subproceso con CSV sintéticos de 1.700, 6.300 y 200.000 filas y de 300, 500 y 1.000 "
            "columnas; aviso de Datos en jsdom."), ("Se registran tiempo y RSS. Los de 300 y 500 columnas generan perfil, "
            "última página y exploración. El de 1.000 conserva su original y queda sin vista previa. La interfaz "
            "explica el aviso.")),
    "4.8": ("Datos en jsdom con el listado de archivos fallando la primera vez.",
            "Se muestra el error y Reintentar recupera el estado vacío con una segunda consulta."),
    "4.15": ("Ingesta en subproceso de un CSV, un TSV y un XLS sintéticos de tamaños distintos.", None),
    "4.18": ("Ingesta de un XLS sintético de dos hojas y lectura alternada de sus tablas en tres rondas.", None),
}

# Ejecución aislada: (método, argumentos).
LOCAL = {
    "1.11": ("clave", None),
    "1.2": ("vitest", ["src/test/registro-limites.test.tsx"]),
    "1.14": ("pytest", ["tests/test_app.py::test_health", "tests/test_app.py::test_missing_route",
                        "tests/test_app.py::test_authorized_cors_preflight_and_diagnostic_headers"]),
    "1.15": ("pytest", ["tests/test_app.py::test_rejects_non_exact_origins", f"{BLANCA}::test_auth_dependency_releases_store"]),
    "1.16": ("cobertura", (["core/auth.py"], ["tests/test_deployment.py::test_heroku_health_auth_and_cors"],
                           ["auth_dependency_releases_store"])),
    "1.17": ("cobertura", (["core/config.py"], ["tests/test_app.py::test_origins_and_cors"],
                           ["settings_rejects_origin_credentials_query_and_fragment", "settings_from_process"])),
    "2": ("vitest", []),
    "2.5": ("supabase", None),
    "2.6": ("pytest", ["tests/test_research_context.py::test_unknown_information_and_discipline_specific_fields",
                       f"{BLANCA}::test_context_version_is_strict"]),
    "2.7": ("vitest", ["src/test/chat-results.test.tsx", "src/test/excel-multihoja.test.tsx"]),
    "2.12": ("vitest", ["src/test/flows.test.tsx", "-t", "formularios de autenticación|^proyectos |espacio de trabajo"]),
    "2.13": ("vitest", ["src/test/correction.test.tsx", "-t", "la lista de cambios en CSV"]),
    "2.14": ("vitest", ["src/test/api.test.ts", "src/test/providers.test.tsx"]),
    "2.15": ("cobertura", (["api/research_context.py", "models/research_context.py", "services/research_context.py"],
                           ["tests/test_research_context.py"],
                           ["context_normalizes_valid_and_invalid_saved_documents", "context_version_is_strict"])),
    "2.22": ("sql", "migraciones"),
    "2.23": ("sql", "politicas"),
    "3": ("ci", None),
    "3.1": ("lectores", None),
    "3.5": ("pytest", [f"{NEGRA}::test_limite_de_tamano"]),
    "3.6": ("pytest", ["tests/test_profiling.py::test_json_sparse_tabular_and_sample",
                       "tests/test_profiling.py::test_numeric_missing_markers_preserve_source_and_infer_number",
                       "tests/test_profiling.py::test_legitimate_category_na_mixed_empty_ids_and_year",
                       f"{BLANCA}::test_profile_numeric_conversion"]),
    "3.7": ("pytest", ["tests/test_instruments.py::test_layout_equivalent_codes_retrieve_real_text",
                       "tests/test_instruments.py::test_retrieval_distinguishes_no_text_and_no_match_and_keeps_codes_exact",
                       "tests/test_instruments.py::test_docx_tables_headers_unicode_sections_and_original_unchanged"]),
    "3.8": ("cobertura", (["services/text_tables.py"], ["tests/test_profiling.py::test_decimal_comma_is_numeric_and_declared"],
                          ["text_encoding_without_bom", "delimiter_ignores_incomplete_sample_line"])),
    "3.9": ("cobertura", (["services/formats.py", "services/statfiles.py"],
                          ["tests/test_formats.py::test_statistical_files_use_labels_and_declared_missing"],
                          ["statistical_dispatch", "statistical_values_and_damaged_read"])),
    "3.10": ("cobertura", (["services/ingestion.py", "services/ingestion_worker.py"],
                           ["tests/test_app.py::test_health", "tests/test_profiling.py::test_json_sparse_tabular_and_sample"],
                           ["ingestion_states_and_progress", "ingestion_worker_reports_limit_error"])),
    "3.11": ("cobertura", (["services/profiling.py"], ["tests/test_profiling.py::test_csv_columns_missing_duplicates_and_types",
                                                     "tests/test_profiling.py::test_decimal_comma_is_numeric_and_declared"],
                           ["profile_numeric_conversion", "profile_empty_and_duplicate_groups"])),
    "3.12": ("cobertura", (["services/instruments.py"], ["tests/test_instruments.py"],
                           ["instrument_dispatch_public_error", "instrument_workbook_dispatch_reads_labels"])),
    "3.19": ("pytest", [f"{NEGRA}::test_tope_filas"]),
    "4.3": ("carga", "grandes"),
    "4.5": ("pytest", ["tests/test_chat_terra.py::test_results_module_lists_filters_and_exports_without_code"]),
    "4.6": ("cobertura", (["services/chat_exports.py", "services/analysis_exports.py"],
                          ["tests/test_chat_terra.py::test_results_module_lists_filters_and_exports_without_code"],
                          ["export_rounding_escaping_and_zip", "export_historical_resources_keep_hashes_and_full_precision"])),
    "4.8": ("vitest", ["src/test/datos-reintento.test.tsx"]),
    "4.15": ("carga", "tamanos"),
    "4.18": ("carga", "hojas"),
    "4.25": ("notebooks", None),
    "4.26": ("cobertura", (["services/notebooks.py", "api/notebooks.py", "services/notebook_runtime.py"],
                           ["tests/test_notebooks.py"], [])),
}

# Contra el despliegue: (modo, procedimiento). Modos: api, navegador, manual, agente, carga o compartido.
DESPLIEGUE = {
    "1": ("navegador", "GET /health y GET anónimo de una ruta privada; en el navegador sin sesión, abrir /dashboard."),
    "1.1": ("navegador", ("Enviar el acceso con correo vacío, correo inválido y contraseña vacía; después la propietaria "
                         "escribe a mano una contraseña incorrecta, una sola vez.")),
    "1.3": ("navegador", "La propietaria inicia sesión a mano; comprobar el panel y recargar."),
    "1.4": ("manual", "La propietaria hace a mano el alta, la confirmación por correo y el primer ingreso, cuando se le pida."),
    "1.5": ("navegador", "Cerrar sesión desde el panel y abrir una ruta privada."),
    "1.6": ("api", "GET /health y dos OPTIONS con Access-Control-Request-Method."),
    "1.7": ("navegador", "Abrir /proyectos/<uuid sintético>/datos sin sesión."),
    "1.8": ("navegador", "Iniciar sesión a mano y observar la respuesta de Auth y del listado propio."),
    "1.9": ("api", "Con la sesión de la campaña, leer el listado propio y descargar por FastAPI un original sintético."),
    "1.10": ("navegador", "Observar el GET de proyectos del panel en el mismo inicio de sesión que 1.3."),
    "1.12": ("api", "Un GET a https://api.statia.me/health y otro a https://app.statia.me, sin credenciales ni redirecciones."),
    "1.13": ("navegador", "Probar arroba doble, dominio sin punto, espacio interno y correo con etiqueta sin contraseña."),
    "1.18": ("navegador", "Cerrar sesión, abrir el enlace de una conversación propia renombrada y volver a entrar a mano."),
    "1.19": ("api", "Cuatro GET sin Authorization sobre el UUID del proyecto sintético de la campaña."),
    "1.20": ("api", "GET de conversaciones con un Bearer inválido de prueba y con la sesión de la propietaria."),
    "2.1": ("navegador", "Crear un proyecto de cada tipo, editar un nombre, abrir ambos y borrarlos al cierre."),
    "2.2": ("api", "PUT de contexto en un proyecto de tesis sintético con los límites del contrato."),
    "2.3": ("navegador", "Importar los JSON de 100.001 y 100.000 bytes, confirmar y recargar."),
    "2.4": ("api", "Con dos sesiones, consultar un proyecto sintético de la propietaria desde la otra cuenta."),
    "2.8": ("navegador", "Probar el nombre vacío y de solo espacios en el alta."),
    "2.9": ("navegador", "Escribir 119, 120 y 121 caracteres; guardar solo el valor válido."),
    "2.10": ("navegador", "Escribir 1.999, 2.000 y 2.001 caracteres; guardar solo el valor válido."),
    "2.11": ("api", "PUT de contexto con JSON canónico de 16.000 y 16.001 caracteres y lectura posterior."),
    "2.16": ("navegador", "Guardar una descripción, cancelar una segunda edición y recargar."),
    "2.17": ("navegador", "Cancelar y luego confirmar el borrado de un proyecto temporal, con otro propio como testigo."),
    "2.18": ("navegador", "Editar un proyecto general y revisar los radios de tipo."),
    "2.19": ("agente", "Proyecto general, TSV sintético y un turno de frecuencias; recuperar desde Resultados."),
    "2.20": ("agente", "Tesis con título guardado, SAV sintético y un turno de descriptivos."),
    "2.21": ("api", "Subir un archivo sintético y pedir registros y descarga con las dos cuentas."),
    "3.2": ("api", "Subir los CSV sintéticos con sus codificaciones y separadores y leer perfil y registros."),
    "3.3": ("api", "Subir SAV, DTA, TSV, XLS sintéticos y un ODS."),
    "3.4": ("navegador", "Adjuntar instrumento y CSV sintéticos desde el clip sin enviar mensaje."),
    "3.13": ("api", "Subir un CSV de cero bytes."),
    "3.14": ("api", "Subir un CSV con encabezados y sin filas."),
    "3.15": ("api", "Subir bytes binarios con extensión CSV."),
    "3.16": ("api", "Subir un CSV con tres encabezados iguales."),
    "3.17": ("api", "Subir la tabla con barras verticales en UTF-8 con BOM y en UTF-16 BE sin BOM."),
    "3.18": ("api", "Subir un ARFF mínimo."),
    "3.20": ("navegador", "Elegir No tengo instrumento, adjuntar un CSV sintético y abrir Datos."),
    "3.21": ("api", "Descargar el original con la propietaria, con otra cuenta y sin sesión, y confirmar su eliminación."),
    "4": ("navegador", "Abrir Datos de un CSV sintético, ver perfil y registros y descargar el original."),
    "4.1": ("agente", "Corregir dataset: diagnóstico y aplicación explícita (dos operaciones de corrección)."),
    "4.2": ("agente", "Guion canónico de descriptivos e histograma; Resultados y ZIP."),
    "4.4": ("carga", "Treinta solicitudes con diez concurrentes a la salud y a la lista de archivos sin credencial."),
    "4.7": ("navegador", "Abrir Datos y Resultados de un proyecto sin archivos."),
    "4.9": ("navegador", "Adjuntar un XLSForm sintético como instrumento y descargarlo en Datos."),
    "4.10": ("navegador", "Filtrar por nombre con tildes, sin coincidencias, limpiar y actualizar."),
    "4.11": ("navegador", "Elegir DOC y ODS sintéticos en Corregir dataset."),
    "4.12": ("compartido", "Usa el análisis real de 4.2: recargar Resultados y filtrar por conversación."),
    "4.13": ("agente", "Corregir un SAV sintético y descargar XLSX (dos operaciones de corrección)."),
    "4.14": ("navegador", "Adjuntar un XLS de dos hojas, abrir la segunda, recargar y descargar."),
    "4.16": ("carga", "Escalones de 10, 25, 30 y 50 usuarios virtuales con permiso previo para cada uno."),
    "4.17": ("carga", "Subir un CSV y pedir cuatro veces su exploración, midiendo cada consulta."),
    "4.19": ("navegador", "Abrir Notebooks, revisar conversación, código y resultados, recargar y descargar el .ipynb."),
    "4.20": ("compartido", "Ejecutar el notebook de 4.22 con el original renombrado y con una copia alterada."),
    "4.21": ("compartido", "Conciliar manifiesto, Resultados, detalle y descarga de Notebooks del análisis de 4.2."),
    "4.22": ("compartido", "Recorrido completo con el guion de 4.2 y ejecución del notebook en un entorno aislado."),
    "4.23": ("navegador", "Abrir Notebooks de un proyecto vacío con sesión y sin ella."),
    "4.24": ("api", "Lista, detalle y descarga con la propietaria, la segunda cuenta y sin sesión."),
    "5": ("compartido", "Usa el turno de 4.2: comprobar manifiesto recuperado desde la API."),
    "5.1": ("agente", "Adjuntar datos (envío automático) y pedir descripción sin calcular."),
    "5.2": ("agente", "Usa el cálculo de 4.2 y pide el código Python en un turno."),
    "5.3": ("agente", "Un turno con instrumento correspondiente y otro que discrepa."),
    "5.4": ("agente", "Pedir la media de una columna inexistente."),
    "5.5": ("agente", "Preguntar cómo se leyó un CSV con coma decimal, NA y columna vacía."),
    "5.6": ("compartido", "Conciliar el registro, el manifiesto y el ZIP de 4.2, sin turno nuevo."),
    "5.7": ("agente", "Preguntar «¿Hay diferencias?» sin variable ni grupo."),
    "5.8": ("agente", "Tesis sin instrumento y descriptivos de tres identificadores."),
    "5.9": ("agente", "Guion canónico repetido en conversación nueva y gráfico recuperable."),
}

ALTO = {"2.4", "2.17", "2.21", "3.21", "4.4", "4.16", "4.17", "4.24"}
MEDIO = {"1.4", "2.1", "2.2", "2.3", "2.8", "2.9", "2.10", "2.11", "2.16", "2.18", "2.19", "2.20", "3.2", "3.3",
         "3.4", "3.13", "3.14", "3.15", "3.16", "3.17", "3.18", "3.20", "4", "4.1", "4.2", "4.3", "4.13", "4.14",
         "4.15", "4.18", "4.20", "4.21", "4.22", "5", "5.1", "5.2", "5.3", "5.4", "5.5", "5.7", "5.8", "5.9"}

METODOS = {
    "pytest": "pytest con la selección {}, sin credenciales ni proveedores.",
    "vitest": "Vitest ({}) en jsdom con dobles de los servicios.",
    "cobertura": "Coverage.py con ramas: selección base y ampliada.",
    "lectores": "Coverage.py con ramas sobre las suites de lectura y contexto y el proceso de ingesta.",
    "supabase": "`npm test` en supabase/ con PGlite.",
    "sql": "PGlite con las migraciones del repositorio (soporte/sql.mjs, modo {}).",
    "ci": "Lee el job de backend de GitHub Actions del commit publicado en la PR.",
    "clave": "Lee backend/.env y registra solo si OPENAI_API_KEY tiene valor. Sin llamadas.",
    "carga": "Procesos locales de ingesta y lectura con archivos sintéticos generados en una carpeta temporal.",
    "notebooks": "tests/test_notebooks.py completo y src/test/notebooks.test.tsx.",
}

PASOS_E2E = {
    "1.4": "Abrir Registro desde una sesión cerrada. Pausar grabación mientras la propietaria completa y envía el "
           "formulario. Comprobar y grabar el aviso de confirmación. Pausar para que la propietaria abra el enlace "
           "recibido e inicie sesión con la cuenta nueva. Comprobar el panel vacío. Restaurar la sesión principal.",
    "1.18": "Crear un proyecto sintético y renombrar su conversación. Cerrar sesión. Abrir el enlace directo y "
            "comprobar la redirección al acceso. Pausar el video para el reingreso manual. Abrir el mismo enlace "
            "y comprobar el título y mensajes. Eliminar y comprobar la ausencia del proyecto.",
    "2.19": "Crear un proyecto general y una conversación. Adjuntar la encuesta TSV de 60 filas. Solicitar "
            "frecuencias sin unificar categorías. Abrir Resultados y descargar ZIP. Comparar las frecuencias "
            "y los totales con el recuento independiente. Eliminar el proyecto.",
    "2.20": "Crear tesis y guardar un título en Contexto. Recargar y cotejar el título. Crear conversación sin "
            "instrumento, adjuntar SAV y pedir descriptivos de edad con referencia al contexto. Recuperar Resultados "
            "y comprobar 58 válidos, 2 perdidos, media y enlace de conversación. Eliminar el proyecto.",
    "3.20": "Crear tesis y una conversación. Elegir No tengo instrumento. Adjuntar el CSV de 3 filas, bloquear "
            "la solicitud automática de descripción antes de que salga al proveedor y abrir Datos. Comprobar "
            "los registros y la ausencia de instrumentos. Eliminar el proyecto.",
    "4.2": "Crear proyecto general y conversación. Adjuntar descriptivo.csv y pedir media y n de los cuatro "
           "primeros IDs, tabla e histograma. Comprobar el gráfico cargado en el chat. Recuperar Resultados; "
           "descargar ZIP y cotejar media 25, n=4, PNG y resumen. Eliminar proyecto.",
    "4.13": "Crear proyecto temporal y abrir Corregir dataset. Adjuntar SAV sintético para diagnosticar. Solicitar "
            "únicamente el cambio de categoría de distrito. Descargar XLSX, cotejar datos y Etiquetas con el "
            "oráculo y comprobar la huella del original. Descartar revisión y eliminar proyecto.",
    "4.14": "Crear proyecto general, conversación y adjuntar el XLS. Bloquear la descripción automática. Abrir "
            "Datos y comparar Hoja1 y Hoja2. Recargar Datos y repetir la consulta de las hojas. Descargar el "
            "original y comparar los bytes. Eliminar el proyecto.",
    "4.22": "Crear proyecto, adjuntar descriptivo.csv y solicitar tabla e histograma de los primeros cuatro IDs. "
            "Comprobar Resultados. Abrir Notebooks y descargar el cuaderno. Ejecutarlo con el CSV original "
            "en un contenedor desechable y comprobar media 25, n=4 y PNG en el ZIP recalculado. Eliminar proyecto.",
}


def _ficha(caso):
    _, tipo, area, _titulo, _, escenario, esperado = MATRIZ[caso]
    cambio = CAMBIOS.get(caso, (None, None))
    ficha = {
        "requisito": f"{area}. {REQUISITOS[tipo]}",
        "escenario": cambio[0] or escenario,
        "esperado": cambio[1] or esperado,
        "riesgo": "alto" if caso in ALTO else "medio" if caso in MEDIO else "bajo",
        "historico": not (area == "Datos y resultados" and caso in {f"4.{n}" for n in range(19, 27)}),
    }
    if caso in LOCAL:
        metodo, argumentos = LOCAL[caso]
        nombres = argumentos if isinstance(argumentos, str) else " ".join(
            a.replace(str(SOPORTE), "pruebas/soporte").replace("\\", "/") for a in argumentos or []
        ) if metodo in ("pytest", "vitest") else ""
        ficha |= {
            "entorno": "local/CI",
            "modo": metodo,
            "procedimiento": METODOS[metodo].format(f"`{nombres}`" if nombres else "completa"),
            "precondiciones": "Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.",
            "limpieza": "Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.",
        }
    else:
        modo, pasos = DESPLIEGUE[caso]
        if tipo == "e2e":
            autoriza = caso in {"2.19", "2.20", "4.2", "4.13", "4.22"}
            return ficha | {
                "entorno": "despliegue", "modo": "navegador", "selenium": True,
                "autorizacion_openai": autoriza,
                "escenario": ficha["escenario"].replace("navegador integrado", "navegador Selenium"),
                "procedimiento": "Selenium contra https://app.statia.me. " + PASOS_E2E[caso]
                    + " Esperas explícitas, aserciones y video CDP por caso.",
                "precondiciones": "Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py."
                    + (" Permiso explícito y --autorizo-openai." if autoriza else "")
                    + (" Docker en ejecución para el notebook." if caso == "4.22" else "")
                    + (" Alta/confirmación/acceso realizados por la propietaria, sin grabación de credenciales."
                       if caso == "1.4" else " Reingreso manual sin grabación." if caso == "1.18" else ""),
                "limpieza": "Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas."
                    if caso != "1.4" else "Cuenta nueva autorizada sin proyectos. Se restaura la sesión principal.",
            }
        previas = {
            "api": "Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio "
                   "cuando el caso la requiere.",
            "navegador": "Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.",
            "manual": "La propietaria realiza el paso a mano.",
            "agente": "Despliegue verificado y permiso previo para gastar turnos o correcciones.",
            "carga": "Despliegue verificado y permiso previo para cada escalón.",
            "compartido": "La evidencia del caso productor de la misma campaña.",
        }[modo]
        ficha |= {
            "entorno": "despliegue",
            "modo": modo,
            "procedimiento": pasos,
            "precondiciones": previas,
            "limpieza": "Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.",
        }
    return ficha


CASOS = {caso: _ficha(caso) for caso in MATRIZ}
