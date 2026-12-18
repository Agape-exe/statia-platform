"""Redacción de los informes. Las cifras y los estados salen siempre de resultado.json y consola.txt."""

OBJETIVOS = {
    "1": "Confirmar que el despliegue responde y protege el acceso antes de probar el resto.",
    "1.1": "Comprobar las validaciones del inicio de sesión y el rechazo de una credencial incorrecta.",
    "1.2": "Verificar los límites de contraseña y la confirmación en el formulario de registro.",
    "1.3": "Comprobar el inicio de sesión de una cuenta confirmada y que la sesión sobreviva a la recarga.",
    "1.4": "Recorrer el alta completa: registro, confirmación por correo y primer ingreso.",
    "1.5": "Comprobar que cerrar sesión impide volver a las rutas privadas.",
    "1.6": "Comprobar la salud de la API publicada y su política de orígenes.",
    "1.7": "Comprobar que una URL privada profunda lleva al acceso cuando no hay sesión.",
    "1.8": "Confirmar que Supabase Auth está disponible y admite el acceso por correo.",
    "1.9": "Comprobar la lectura mínima de base de datos y almacenamiento con sesión.",
    "1.10": "Confirmar que el panel carga sus proyectos justo después del inicio de sesión.",
    "1.11": "Confirmar que la clave de OpenAI está configurada sin exponer su valor.",
    "1.12": "Comprobar la disponibilidad pública de la API y de la aplicación web.",
    "1.13": "Verificar las validaciones de sintaxis del correo y de contraseña vacía.",
    "1.14": "Probar las rutas de salud y las respuestas de despliegue de FastAPI de forma aislada.",
    "1.15": "Probar las unidades de configuración y el ciclo de la dependencia de autenticación.",
    "1.16": "Medir las ramas de la validación de sesión.",
    "1.17": "Medir las ramas de la configuración del backend.",
    "1.18": "Comprobar que una conversación se protege al cerrar sesión y se recupera al volver.",
    "1.19": "Verificar que las rutas privadas rechazan las peticiones sin credencial.",
    "1.20": "Verificar que un token inválido se rechaza y la sesión válida se acepta.",
    "2": "Ejecutar la suite completa de pruebas del frontend.",
    "2.1": "Comprobar el alta, la edición, la apertura y el borrado de proyectos de ambos tipos.",
    "2.2": "Verificar los límites del contrato de contexto de investigación.",
    "2.3": "Comprobar la importación, confirmación y recuperación del contexto de tesis.",
    "2.4": "Verificar que una cuenta no accede a los proyectos ni archivos de otra.",
    "2.5": "Validar las migraciones y políticas de la base de datos en PostgreSQL local.",
    "2.6": "Probar los contratos de los modelos del backend.",
    "2.7": "Probar los componentes de conversación y resultados.",
    "2.8": "Comprobar que no se crea un proyecto sin nombre.",
    "2.9": "Verificar el límite de 120 caracteres del nombre de proyecto.",
    "2.10": "Verificar el límite de 2.000 caracteres de la descripción.",
    "2.11": "Verificar el límite de 16.000 caracteres del documento de contexto.",
    "2.12": "Probar las páginas de acceso, panel y espacio de trabajo.",
    "2.13": "Probar la generación segura del CSV de cambios.",
    "2.14": "Probar el cliente autenticado de la API y la utilidad de procedencia.",
    "2.15": "Medir las ramas del contexto de investigación.",
    "2.16": "Comprobar que la descripción se guarda y que cancelar no la modifica.",
    "2.17": "Comprobar que el borrado pide confirmación y afecta solo al proyecto elegido.",
    "2.18": "Comprobar que el tipo de proyecto no puede cambiarse al editar.",
    "2.19": "Recorrer un proyecto general hasta un análisis de frecuencias recuperable.",
    "2.20": "Recorrer un proyecto de tesis con contexto hasta un análisis descriptivo guardado.",
    "2.21": "Verificar que una cuenta ajena no obtiene registros ni descargas de un archivo.",
    "2.22": "Comprobar que las migraciones se aplican en orden y la última puede reaplicarse.",
    "2.23": "Verificar la política de borrado de objetos de Storage entre cuentas.",
    "3": "Ejecutar la suite completa de pruebas del backend.",
    "3.1": "Medir la cobertura de ramas de los lectores de archivos y del contexto.",
    "3.2": "Verificar la lectura tolerante de CSV con distintas codificaciones y separadores.",
    "3.3": "Verificar los formatos estadísticos admitidos y el rechazo de ODS.",
    "3.4": "Comprobar la asociación de un instrumento y un dataset a una conversación de tesis.",
    "3.5": "Verificar el límite de tamaño de carga.",
    "3.6": "Probar el perfilado de columnas y la detección de tipos.",
    "3.7": "Probar la extracción y consulta de instrumentos.",
    "3.8": "Medir las ramas del lector de CSV.",
    "3.9": "Medir las ramas de los formatos estadísticos.",
    "3.10": "Medir las ramas de la ingesta y su seguimiento.",
    "3.11": "Medir las ramas del perfilado de columnas.",
    "3.12": "Medir las ramas de la extracción de instrumentos.",
    "3.13": "Comprobar el rechazo de un CSV de cero bytes.",
    "3.14": "Comprobar la respuesta ante un CSV con encabezados y sin registros.",
    "3.15": "Comprobar la respuesta ante contenido binario con extensión CSV.",
    "3.16": "Verificar el tratamiento de encabezados duplicados.",
    "3.17": "Verificar separador de barras verticales y codificaciones con y sin BOM.",
    "3.18": "Comprobar el rechazo de un formato no admitido.",
    "3.19": "Verificar el máximo de filas por tabla.",
    "3.20": "Recorrer la carga de un dataset sin instrumento hasta consultarlo en Datos.",
    "3.21": "Verificar la privacidad y la eliminación de un objeto de Storage.",
    "4": "Comprobar la exploración de un archivo y la descarga del original.",
    "4.1": "Comprobar que la corrección es explícita y conserva el archivo original.",
    "4.2": "Recorrer el chat hasta un análisis guardado y su descarga.",
    "4.3": "Medir la ingesta y la consulta de datos grandes.",
    "4.4": "Sondear la concurrencia HTTP sin usar OpenAI.",
    "4.5": "Probar el contrato de exportación de resultados.",
    "4.6": "Medir las ramas de la exportación de resultados.",
    "4.7": "Comprobar los estados vacíos de Datos y Resultados.",
    "4.8": "Comprobar el mensaje de error del listado y su recuperación.",
    "4.9": "Comprobar que un instrumento Excel se descarga sin cambios.",
    "4.10": "Verificar la búsqueda de archivos y la recarga del listado.",
    "4.11": "Comprobar el rechazo de formatos no admitidos en Corregir dataset.",
    "4.12": "Comprobar que un análisis filtrado se recupera tras recargar.",
    "4.13": "Recorrer la corrección de un SAV hasta la copia XLSX.",
    "4.14": "Comprobar que un libro multihoja se recupera tras recargar.",
    "4.15": "Medir la derivación de archivos de tres tamaños.",
    "4.16": "Determinar cuántos usuarios virtuales simultáneos soporta el despliegue dentro de los umbrales.",
    "4.17": "Comparar la exploración inicial de un derivado con las repetidas.",
    "4.18": "Comprobar la estabilidad al recorrer las hojas de un libro.",
    "4.19": "Comprobar la consulta y la descarga de un notebook.",
    "4.20": "Verificar que el notebook solo se ejecuta con el archivo original exacto.",
    "4.21": "Verificar la coherencia entre chat, Resultados y Notebooks.",
    "4.22": "Recorrer el camino completo de un CSV hasta el notebook ejecutado fuera de Statia.",
    "4.23": "Comprobar el estado vacío y la protección de Notebooks.",
    "4.24": "Verificar que los notebooks de una cuenta no son accesibles desde otra.",
    "4.25": "Probar las unidades de generación y presentación de notebooks.",
    "4.26": "Medir las ramas de la generación de notebooks.",
    "5": "Verificar que un cálculo de Terra llega a la API como resultado persistido.",
    "5.1": "Comprobar que Terra describe los datos sin analizar hasta que se le pide.",
    "5.2": "Comprobar que las cifras salen de un resultado guardado y el código no se expone.",
    "5.3": "Comprobar la correspondencia entre instrumento y columnas.",
    "5.4": "Comprobar la respuesta ante una columna que no existe.",
    "5.5": "Comprobar que se declaran los ajustes de lectura.",
    "5.6": "Conciliar la salida de OpenAI con lo guardado y descargado, con y sin gráfico.",
    "5.7": "Comprobar que Terra pide aclarar una petición ambigua antes de calcular.",
    "5.8": "Comprobar un análisis de tesis sin instrumento.",
    "5.9": "Comprobar que un gráfico queda guardado y puede recuperarse.",
}

# Casos que fallaron o quedaron observados antes de la corrección. Las cifras proceden de resultado.json en la
# revisión que cita cada uno: C1 en 1a6fb50 y el primer intento de 5.6 en C2 en dd7c448.
CORREGIDOS = {
    "2.20": {
        "titulo": "Recuento de casos usados",
        "antes": ("En C1 (108606e), la tabla declaraba 58 válidos y 2 perdidos, pero Resultados mostraba «60 usados y 0 "
                  "excluidos». El servidor guardaba el recuento que entregaba el código del análisis sin contrastarlo "
                  "con la tabla."),
        "correccion": "PR #48: el servidor ajusta los casos usados y excluidos a los conteos de la tabla descriptiva.",
        "repeticion": ("C2 (58a294f), con un turno real y una encuesta SAV sintética regenerada: la tabla y Resultados "
                       "coinciden en 58 usados y 2 excluidos."),
    },
    "3.14": {
        "titulo": "CSV sin registros",
        "antes": ("En C1 (108606e), la subida respondía 201 antes de procesar y el archivo quedaba en el proyecto como "
                  "«fallido»."),
        "correccion": "PR #48: los CSV y TSV sin registros se rechazan antes de guardarlos o asociarlos al proyecto.",
        "repeticion": ("C2 (58a294f), con la misma entrada: 422 «La tabla no contiene registros.» y ningún archivo "
                       "asociado."),
    },
    "3.15": {
        "titulo": "Contenido binario con extensión CSV",
        "antes": "En C1 (108606e), el binario se aceptaba con 201 y quedaba registrado como «fallido».",
        "correccion": "PR #48: la validación del contenido se hace antes de responder a la subida.",
        "repeticion": ("C2 (58a294f), con la misma entrada: 422, con un mensaje que indica que el archivo contiene datos "
                       "binarios, y ningún archivo asociado."),
    },
    "4.16": {
        "titulo": "Páginas de registros con 50 usuarios virtuales",
        "antes": ("En C1 (108606e), los escalones de 10, 25 y 30 cumplían; con 50, el p95 de las páginas de registros fue "
                  "de 2656 ms frente a un máximo de 2500 ms, sin errores."),
        "correccion": ("PR #48: una página de registros ya calculada se reutiliza, después de comprobar los permisos, en "
                       "lugar de volver a leer el archivo. Los umbrales no cambiaron."),
        "repeticion": ("C2 (58a294f), con los mismos escalones: los cuatro cumplen. Con 50, el p95 de las páginas de "
                       "registros fue de 437 ms y el máximo por tipo de lectura, de 547 ms, sin errores."),
    },
    "5.6": {
        "titulo": "Respuesta de solo tabla",
        "antes": ("En el primer intento de C2 (58a294f), al pedir un análisis de solo tabla, el resultado quedó guardado "
                  "pero la tabla no apareció en la respuesta del chat."),
        "correccion": "PR #50: si la respuesta no coloca ninguna tabla, el servidor añade la principal de cada análisis.",
        "repeticion": ("C2 sobre el despliegue de esa corrección (48eb4d0), con un turno nuevo: la respuesta, el resultado "
                       "guardado y el ZIP coinciden."),
    },
    "4.4": {
        "titulo": "Memoria bajo concurrencia",
        "antes": "En C1 (108606e) quedó OBSERVADO: la memoria del servidor no podía medirse en el despliegue.",
        "correccion": "PR #48: registro opcional de la memoria RSS de Uvicorn, activado solo durante la medición.",
        "repeticion": ("C2 (58a294f): RSS máximo muestreado de Uvicorn de 93,6 MiB, con muestra en las 30 solicitudes."),
    },
    "4.17": {
        "titulo": "Memoria durante la exploración",
        "antes": "En C1 (108606e) quedó OBSERVADO: la memoria del servidor no podía medirse en el despliegue.",
        "correccion": "PR #48: el mismo registro incluye los procesos de lectura que arranca Uvicorn.",
        "repeticion": ("C2 (58a294f): RSS máximo muestreado de Uvicorn y sus descendientes de 198,0 MiB, con muestra en las "
                       "4 consultas."),
    },
}

# Límites de lo que demuestra un PASE.
SALVEDADES = {
    "3.21": ("La eliminación se verifica con una petición nueva, sin caché: Storage respondió 400 y la API, 404. La misma URL "
             "consultada antes del borrado siguió respondiendo 200 desde la caché del CDN, así que quien ya la había "
             "leído puede recibir esa copia durante un tiempo. En C1 este comportamiento se registró como falla. La "
             "PR #48 añadió la indicación de no guardar en caché, que no evitó la copia del CDN."),
    "4.21": ("La celda del notebook se compara con el código guardado ignorando el salto de línea final, que el notebook "
             "quita a propósito. Cualquier otra diferencia incumpliría el criterio."),
}

# Redacción final del resultado cuando resultado.json lo anotó como registro de trabajo. Mismas cifras y estado.
REDACCION = {
    "1": ("GET /health respondió 200 y la ruta privada sin sesión, 401. Al abrir /dashboard sin sesión, el navegador "
          "redirigió a /login."),
    "1.4": ("Prueba manual. El registro mostró el aviso de confirmación, el enlace recibido por correo confirmó la cuenta "
            "y el inicio de sesión abrió «Mis proyectos» sin proyectos. En el primer intento la dirección se escribió mal "
            "y hubo que introducirla de nuevo."),
    "1.8": ("Los ajustes públicos de Auth respondieron 200, con el acceso por correo habilitado. El listado propio, con la "
            "sesión iniciada a mano, respondió 200."),
    "1.11": "La variable OPENAI_API_KEY está configurada. No se envió ninguna solicitud a OpenAI.",
    "2.20": ("El título de la tesis se conservó y el chat lo usó. La tabla declaró 58 válidos, 2 perdidos y media 44,47, "
             "igual que la lectura independiente del mismo archivo; Resultados guardó 58 usados y 2 excluidos."),
    "3.14": "La subida respondió 422 «La tabla no contiene registros.» y ningún archivo quedó asociado al proyecto.",
    "3.15": ("La subida de parece-tabla.csv respondió 422 «El archivo no parece de texto (contiene datos binarios). "
             "Expórtalo de nuevo como CSV o JSON.» y ningún archivo quedó asociado al proyecto."),
    "3.21": ("Solo la propietaria leyó el original; la cuenta ajena, la petición sin sesión y la ruta pública se "
             "denegaron. Tras eliminarlo, una petición nueva a Storage, sin caché, respondió 400 y la API, 404. La misma "
             "URL ya consultada respondió 200 desde la caché del CDN."),
    "4.2": ("La respuesta incluyó la tabla con media 25 y 4 observaciones, y el histograma de puntajes (10 a 40) se vio en "
            "el chat publicado. Resultados recuperó el análisis y el ZIP contenía los CSV, el PNG y el resumen."),
    "4.4": ("30 solicitudes con concurrencia 10: 15 respuestas 200 de salud y 15 respuestas 401 de la lista sin "
            "credencial; mediana 219 ms y p95 453 ms. RSS máximo muestreado de Uvicorn: 93,6 MiB (30 de 30 solicitudes)."),
    "4.16": ("Los cuatro escalones cumplen los umbrales, sin errores de respuesta. Con 50 usuarios virtuales: 1446 lecturas "
             "estables, p50 296 ms y p95 máximo por tipo de lectura 547 ms. Se enviaron 6 turnos a OpenAI. En este caso no "
             "se midieron la memoria ni los reinicios del servidor."),
    "4.17": ("Cuatro exploraciones del mismo archivo con el mismo perfil: 857 ms la inicial y 311,2 ms la mediana de las "
             "repetidas. RSS máximo muestreado de Uvicorn y sus descendientes: 198,0 MiB (4 de 4 solicitudes)."),
    "4.21": ("El código, las cifras y las cabeceras coinciden entre chat, Resultados, Notebooks y la descarga (media 25, "
             "n=4). El notebook no lleva salidas, datos, claves, correos ni identificadores, y ni el chat ni Resultados "
             "devuelven código."),
    "4.22": ("El notebook se ejecutó fuera de Statia, en un contenedor desechable con Python: media 25, n=4 y un "
             "histograma PNG válido, sin credenciales."),
    "5": ("El turno real de 4.2 se completó y su resultado, con media 25 y n=4, quedó guardado en Supabase y se recuperó "
          "por la API."),
    "5.6": ("El análisis con tabla y gráfico y el contraste de solo tabla coinciden entre la respuesta, el resultado "
            "guardado y el ZIP (media 25, n=4)."),
    "5.7": ("Preguntó qué comparar y ofreció peso, talla e ingreso, sin ejecutar Python. La traza guardada en la "
            "conversación registra una sola solicitud a OpenAI y el proyecto no tiene análisis de esa conversación."),
}

# Hallazgos secundarios de casos que sí cumplen sus criterios.
OBSERVACIONES = {
    "1.7": ("GitHub Pages responde HTTP 404 en la primera navegación a una ruta interna, como documenta "
            "docs/DEPLOYMENT.md; la aplicación carga y redirige."),
    "2.17": ("Con un nombre de 120 caracteres sin espacios, el diálogo de confirmación no parte la línea y aparece "
             "una barra horizontal."),
    "4.2": ("La línea de filtros de Resultados y de resumen.md incluye una tupla en crudo, "
            "('id', 'in', ['1', '2', '3', '4']), junto al texto legible."),
}

# Caja negra: técnica y clases de entrada de cada caso.
NEGRA = {
    "1.1": ("Partición de equivalencia", "Válida: correo bien formado y contraseña. No válidas: correo vacío, correo mal formado, contraseña vacía y contraseña incorrecta."),
    "1.13": ("Partición de equivalencia", "No válidas: arroba doble, dominio sin punto, espacio interno y contraseña vacía con un correo válido con etiqueta."),
    "1.2": ("Valores límite", "Longitud mínima menos uno (no válida), longitud mínima (válida) y confirmación distinta (no válida)."),
    "2.10": ("Valores límite", "1.999 y 2.000 caracteres (válidas) y 2.001 (no válida)."),
    "2.11": ("Valores límite", "Documento canónico de 16.000 caracteres (válida) y de 16.001 (no válida)."),
    "2.2": ("Partición de equivalencia y valores límite", "2.000 caracteres y 20 ítems (válida); 2.001 caracteres, 21 ítems, documento mayor de 16.000 y confirmación omitida o falsa (no válidas)."),
    "2.8": ("Partición de equivalencia", "No válidas: nombre vacío y nombre formado solo por espacios."),
    "2.9": ("Valores límite", "119 y 120 caracteres (válidas) y 121 (no válida)."),
    "3.13": ("Partición de equivalencia", "No válida: archivo CSV vacío."),
    "3.14": ("Partición de equivalencia", "No válida: CSV con encabezados y sin registros."),
    "3.15": ("Partición de equivalencia", "No válida: contenido binario con extensión CSV."),
    "3.16": ("Partición de equivalencia", "Válida con ajuste: tres encabezados con el mismo nombre."),
    "3.17": ("Partición de equivalencia", "Válidas: UTF-8 con BOM y UTF-16 BE sin BOM, separadas por barras verticales."),
    "3.18": ("Partición de equivalencia", "No válida: formato ARFF."),
    "3.19": ("Valores límite", "Dos filas con un máximo de dos (válida) y tres filas (no válida)."),
    "3.2": ("Partición de equivalencia", "Válidas: UTF-8, UTF-16 y Windows-1252 con coma, punto y coma o tabulador, encabezados vacíos e ID 007."),
    "3.3": ("Partición de equivalencia", "Válidas: SAV, DTA, TSV y XLS. No válida: ODS."),
    "3.5": ("Valores límite", "Tamaño igual al máximo (válida) y máximo más un byte (no válida)."),
    "4.20": ("Partición de equivalencia", "Válida: original exacto renombrado. No válidas: copia alterada con el nombre original y conversación sin análisis."),
}

# Turnos con Terra de cada caso de agentes, según su consola.txt.
TRAZAS = {
    "5.1": [("3 (automático, al adjuntar)", "Descripción de puntajes.csv y pregunta por el análisis que se quiere.", "Ninguno"),
            ("4 (mensaje)", "Descripción de las variables, sin estadísticos.", "Ninguno")],
    "5.2": [("2 (mensaje)", "Petición del código de la media de 4.2; la respuesta lo explica en palabras.",
             "El análisis de 4.2, ya guardado")],
    "5.3": [("6 (mensaje)", "Relación del instrumento con codigo, grupo y puntaje: las tres corresponden.", "Ninguno"),
            ("7 (mensaje)", "Pregunta por presion y humedad de clima.csv: no corresponde.", "Ninguno")],
    "5.4": [("5 (mensaje)", "Media de una columna inexistente; la respuesta ofrece puntaje.", "Ninguno nuevo")],
    "5.5": [("8 (mensaje)", "Explicación de los ajustes de lectura, sin calcular ni corregir.", "Ninguno")],
    "5.7": [("9 (mensaje)", "«¿Hay diferencias?»; una solicitud a OpenAI y pregunta por qué comparar.",
             "Ninguno de esa conversación")],
    "5.8": [("11 (mensaje)", "Descriptivos de peso para tres identificadores, sin instrumento.", "1 análisis con tabla (media 61,5; n=3)")],
    "5.9": [("10 (mensaje)", "Descriptivos de peso con tabla e histograma.", "1 análisis con tabla (media 61,5; n=3) y un PNG")],
}

# Alcance, sistema, método y criterio de cada informe.
PERFILES = {
    "HU": {
        "subtitulo": "Arranque y disponibilidad de servicios",
        "alcance": "Comprobar que el despliegue arranca, responde y protege el acceso: salud, CORS, pantalla de acceso, Supabase Auth, lectura mínima de datos y archivos, panel inicial, Notebooks vacío y configuración de la clave de OpenAI.",
        "fuera": "La validación funcional completa, los límites de entrada, la carga y el agente se tratan en los demás informes.",
        "sistema": "La aplicación web publicada en https://app.statia.me, la API FastAPI en https://api.statia.me y los servicios de Supabase para sesión, datos y archivos.",
        "metodo": "Peticiones GET y preflight contra la API publicada, navegación sin sesión y con sesión en el navegador y lectura de la configuración local para la clave.",
        "criterio": "Cada servicio devuelve el código esperado, el acceso anónimo se deniega y la pantalla o el listado cargan.",
    },
    "E2E": {
        "subtitulo": "Recorridos completos de la usuaria",
        "alcance": "Recorrer de principio a fin el alta, la reconexión, los proyectos general y de tesis, la carga de datos, el análisis, la corrección, el libro multihoja y el notebook ejecutado fuera de Statia.",
        "fuera": "Los límites de entrada, la cobertura de código y la carga concurrente.",
        "sistema": "Interfaz React, API FastAPI, Supabase Auth, base de datos y Storage, y Terra con Code Interpreter en los recorridos con análisis.",
        "metodo": "Recorridos en la web publicada con cuentas de pruebas y datos sintéticos. Cada recorrido termina comprobando lo guardado o lo descargado.",
        "criterio": "El recorrido llega a la salida esperada y lo guardado coincide con lo mostrado.",
    },
    "FU": {
        "subtitulo": "Funciones visibles de Statia",
        "alcance": "Verificar acceso, proyectos y contexto, adjuntos, Datos, Resultados, Corregir dataset y Notebooks.",
        "fuera": "Límites de entrada, pruebas de unidad, cobertura y carga.",
        "sistema": "Pantallas de la aplicación web publicada y sus respuestas observables.",
        "metodo": "Operación de la interfaz publicada con la cuenta de pruebas. El error de listado de Datos se provoca con un doble en jsdom.",
        "criterio": "Cada función se comporta como describe su caso, sin modificar los originales.",
    },
    "UN": {
        "subtitulo": "Unidades de frontend y backend",
        "alcance": "Probar de forma aislada componentes, servicios, modelos, configuración, perfilado, instrumentos, exportación y notebooks, además de las dos suites completas.",
        "fuera": "La integración con servicios reales y los recorridos en el despliegue.",
        "sistema": "Componentes y servicios de React y TypeScript y servicios Python del backend.",
        "metodo": "Vitest con jsdom y pytest con dobles de los servicios. La suite completa del backend se lee del flujo de GitHub Actions, con un proceso por módulo.",
        "criterio": "Cada selección cumple sus aserciones sin fallos ni errores.",
    },
    "CB": {
        "subtitulo": "Cobertura de líneas y ramas",
        "alcance": "Medir qué líneas y ramas ejecutan las pruebas en autenticación, configuración, contexto, lectura, ingesta, perfilado, instrumentos, exportación y notebooks.",
        "fuera": "La calidad de las aserciones fuera de los módulos medidos y el código que se ejecuta dentro del notebook descargado.",
        "sistema": "Módulos Python de FastAPI y el proceso de ingesta.",
        "metodo": "Coverage.py con medición de ramas sobre una selección base y otra ampliada con casos dirigidos.",
        "criterio": "Las selecciones terminan sin fallos y cada módulo declara líneas, ramas y pendientes. No se fija un porcentaje mínimo.",
    },
    "CN": {
        "subtitulo": "Clases de equivalencia y valores límite",
        "alcance": "Probar entradas válidas, inválidas y límites de acceso, proyectos, contexto, archivos y notebooks mirando solo entradas y salidas.",
        "fuera": "La estructura interna del código, la carga y los recorridos completos.",
        "sistema": "Formularios de acceso y de proyecto, API de contexto y de archivos, y notebook descargado.",
        "metodo": "Partición de equivalencia y análisis de valores límite. Se observa la pantalla, el código HTTP y el efecto sobre lo guardado.",
        "criterio": "Las entradas válidas producen su salida y las inválidas se rechazan sin dejar datos.",
    },
    "CA": {
        "subtitulo": "Usuarios virtuales simultáneos, ingesta y consulta",
        "alcance": "Determinar cuántos usuarios virtuales simultáneos soporta el despliegue y medir ingesta, consulta, exploración y memoria.",
        "fuera": "La concurrencia de cuentas distintas y el uso de CPU del servidor.",
        "sistema": "API publicada en https://api.statia.me con Supabase y OpenAI. Las mediciones de ingesta y memoria de archivos grandes se hacen en procesos locales.",
        "metodo": "Usuarios virtuales que comparten la sesión de la cuenta principal, con pausas de 8 a 12 s y un tope de 8 solicitudes por segundo. Mezcla de lecturas: 40 % lista de archivos, 35 % página de registros, 15 % perfil y 10 % lista de notebooks. La memoria RSS de Uvicorn se muestreó durante 4.4 y 4.17.",
        "criterio": "Error ≤ 1 %, p50 de lectura ≤ 800 ms, p95 por tipo de lectura ≤ 2500 ms, ingesta ≤ 45 s y turno de IA ≤ 120 s.",
    },
    "IN": {
        "subtitulo": "Contratos entre FastAPI, Supabase y OpenAI",
        "alcance": "Comprobar autenticación, aislamiento entre cuentas, Storage, migraciones, coherencia entre chat, Resultados y Notebooks, y la persistencia de la salida de Terra.",
        "fuera": "La presentación visual y la carga.",
        "sistema": "FastAPI valida la sesión y accede a Supabase con el token de la usuaria. PostgreSQL aplica las políticas de aislamiento y Terra devuelve resultados verificados.",
        "metodo": "Comparar el acceso propio, ajeno y anónimo en el despliegue, ejecutar las migraciones en PGlite y conciliar lo persistido con lo descargado.",
        "criterio": "Cada servicio responde según su contrato, se mantiene el aislamiento y lo guardado coincide en todas las salidas.",
    },
    "AG": {
        "subtitulo": "Comportamiento de Terra",
        "alcance": "Verificar cómo actúa Terra ante adjuntos, peticiones de análisis o de código, instrumentos que no corresponden, columnas inexistentes, ajustes de lectura, ambigüedad y gráficos.",
        "fuera": "La calidad estadística de cualquier petición posible y la repetibilidad entre modelos.",
        "sistema": "Terra (OpenAI) con Code Interpreter. Statia muestra las respuestas y los resultados verificados que recupera la API.",
        "metodo": "Turnos reales en la web publicada con datos sintéticos, contrastando la respuesta con los manifiestos guardados. Cada turno se ejecutó una vez.",
        "criterio": "La respuesta cumple lo que pide el caso y los resultados guardados coinciden con ella.",
    },
}

# Conclusión de cada informe. Las cifras de UN salen de resultado.json.
CIERRES = {
    "HU": ("El despliegue está disponible y protege el acceso: salud, CORS, rutas privadas, Auth, lectura mínima, panel y "
           "Notebooks respondieron como se esperaba. La clave de OpenAI se comprobó solo por su presencia."),
    "E2E": ("Los recorridos llegan a lo guardado o descargado, desde el alta hecha a mano (1.4) hasta el notebook ejecutado "
            "fuera de Statia (4.22). El recuento del proyecto de tesis (2.20), que fallaba, se corrigió y se repitió."),
    "FU": ("Las funciones visibles respondieron según cada caso. Queda anotado un detalle de presentación en el diálogo de "
           "borrado (2.17)."),
    "UN": ("Las suites completas terminaron sin fallos: {backend} pruebas de backend aprobadas, {omitidas} omitidas, y "
           "{frontend} de frontend."),
    "CB": ("Las selecciones terminaron sin fallos y declaran las líneas y ramas pendientes. Los porcentajes describen cada "
           "selección, no el sistema completo."),
    "CN": ("Las entradas válidas producen su salida y las inválidas se rechazan sin dejar datos. El CSV sin registros (3.14) "
           "y el binario con extensión CSV (3.15), que antes se aceptaban, ahora se rechazan al subirlos."),
    "CA": ("El despliegue admite 10, 25, 30 y 50 usuarios virtuales simultáneos dentro de los umbrales. El escalón de 50, que "
           "antes superaba el p95 de las páginas de registros, cumple tras la corrección. La memoria del servidor se midió en "
           "4.4 y 4.17."),
    "IN": ("El aislamiento entre cuentas y la coherencia entre chat, Resultados y Notebooks se verificaron. La respuesta de "
           "solo tabla (5.6) se corrigió y se repitió. Quedan declaradas dos salvedades: la caché del CDN (3.21) y el salto "
           "de línea final de la celda (4.21)."),
    "AG": ("Terra se comportó como pide cada caso en los turnos ejecutados. Cada turno se ejecutó una vez, por lo que no se "
           "afirma repetibilidad."),
}

_WEB = ("Navegador", "Navegador integrado sobre https://app.statia.me", "Pantallas, recorridos y persistencia")
_API = ("API", "https://api.statia.me (FastAPI en Heroku)", "Códigos, contratos y descargas")
_AISLADO = ("Ejecución aislada", "Windows 11, Python 3.12, pytest y Vitest", "Casos sin servicios externos")
# Elemento, configuración utilizada y propósito.
ENTORNOS = {
    "HU": (_WEB, _API, ("Servicios", "Supabase Auth, base de datos y Storage", "Sesión y lectura mínima"),
           ("Configuración local", "Entorno del backend", "Presencia de la clave de OpenAI")),
    "CN": (_WEB, _API, _AISLADO, ("Notebook", "Contenedor desechable con Python", "Admisión y rechazo del archivo original")),
    "UN": (("Backend", "Python 3.12 y pytest; suite completa en GitHub Actions (Linux)", "Unidades y contratos"),
           ("Frontend", "Node.js, Vitest y jsdom", "Componentes y servicios"),
           ("Aislamiento", "Dobles de servicios y entradas sintéticas", "Sin credenciales ni proveedores")),
    "CB": (("Instrumentación", "Windows 11, Python 3.12, pytest y Coverage.py", "Cobertura de líneas y ramas"),
           ("Proceso hijo", "Lector de ingesta", "Medición directa del lector")),
    "E2E": (_WEB, ("Servicios", "Supabase y Terra con Code Interpreter", "Sesión, archivos y análisis"),
            ("Notebook", "Contenedor desechable con Python", "Ejecución fuera de Statia")),
    "FU": (_WEB, ("Servicios", "Supabase y Terra según el caso", "Sesión y persistencia"),
           ("Ejecución aislada", "Vitest y jsdom", "Error de listado provocado en 4.8")),
    "CA": (_API, ("Cliente", "Windows 11, usuarios virtuales en Python", "Lecturas, ingestas y turnos concurrentes"),
           ("Memoria del servidor", "Registro de RSS de Uvicorn", "Casos 4.4 y 4.17"),
           ("Procesos locales", "Windows 11, Python 3.12", "Ingesta y memoria en 4.3, 4.15 y 4.18")),
    "IN": (_API, ("Servicios", "Supabase Auth, REST y Storage, y Terra", "Aislamiento y resultados guardados"),
           ("Base de datos local", "PostgreSQL en PGlite", "Migraciones y políticas")),
    "AG": (_WEB, ("Agente", "Terra (OpenAI) con Code Interpreter", "Respuestas y análisis guardados"),
           ("Datos", "Archivos sintéticos", "Entradas con resultado conocido")),
}
FUENTES_TECNICAS = {
    "HU": ("pruebas/humo/", "pruebas/soporte/despliegue.py", "backend/app/main.py"),
    "E2E": ("pruebas/e2e/", "pruebas/soporte/navegador.py", "pruebas/soporte/recorridos.py",
            "pruebas/soporte/sinteticos.py", "pruebas/requirements-e2e.txt"),
    "FU": ("pruebas/funcional/", "frontend/src/pages/", "frontend/src/test/datos-reintento.test.tsx"),
    "UN": ("pruebas/unitaria/", "backend/tests/", "frontend/src/test/"),
    "CB": ("pruebas/caja-blanca/", "pruebas/soporte/caja_blanca.py", "pruebas/soporte/lectores.py"),
    "CN": ("pruebas/caja-negra/", "pruebas/soporte/caja_negra.py", "frontend/src/pages/AuthPage.tsx"),
    "CA": ("pruebas/carga/", "pruebas/carga/4.16/muestras.csv", "pruebas/soporte/carga.py"),
    "IN": ("pruebas/integracion/", "pruebas/soporte/despliegue.py", "pruebas/soporte/sql.mjs"),
    "AG": ("pruebas/agentes/", "pruebas/soporte/casos.py"),
}
