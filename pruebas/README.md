# Matriz de pruebas de Statia Platform

Campaña `C1-2026-12-14` · despliegue `108606e` de `develop` · [plan](PLAN.md) · [estado y continuación](CONTINUAR.md) · [ejecuciones anteriores](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas).

**104 casos** · 52 PASE, 3 FALLA, 0 OBSERVADO, 49 NO EJECUTADO.

| Tipo | PASE | FALLA | OBSERVADO | NO EJECUTADO | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| humo | 6 | 0 | 0 | 3 | 9 |
| caja-negra | 12 | 2 | 0 | 5 | 19 |
| funcional | 1 | 0 | 0 | 16 | 17 |
| e2e | 0 | 0 | 0 | 9 | 9 |
| unitaria | 12 | 0 | 0 | 1 | 13 |
| integracion | 7 | 1 | 0 | 4 | 12 |
| caja-blanca | 11 | 0 | 0 | 0 | 11 |
| carga | 3 | 0 | 0 | 3 | 6 |
| agentes | 0 | 0 | 0 | 8 | 8 |

PASE cumple todos los criterios. FALLA incumple al menos uno. OBSERVADO es evidencia parcial. NO EJECUTADO todavía no tiene ejecución en esta campaña. La severidad va de 1 (crítica) a 2 (acotada).

| Caso | Caso de uso | Área | Tipo | Entorno | Estado | Severidad | Resultado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [1](humo/1/README.md) | Arranque y protección mínima | Acceso | humo | despliegue | PASE | 1 | Salud 200 con status ok, ruta privada anónima 401 y /dashboard redirigido a /login en el navegador integrado. |
| [1.1](caja-negra/1.1/README.md) | Equivalencias de inicio de sesión | Acceso | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [1.2](caja-negra/1.2/README.md) | Límites de contraseña en registro | Acceso | caja-negra | local/CI | PASE | 2 | Vitest: Test Files  1 passed (1) · Tests  3 passed (3) |
| [1.3](funcional/1.3/README.md) | Inicio de sesión confirmado | Acceso | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.4](e2e/1.4/README.md) | Registro, confirmación y primer ingreso | Acceso | e2e | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [1.5](funcional/1.5/README.md) | Cierre de sesión y retorno a ruta privada | Acceso | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.6](humo/1.6/README.md) | Arranque local, salud y CORS | Acceso | humo | despliegue | PASE | 1 | GET /health → 200 {'status': 'ok', 'service': 'statia-platform-api'} · OPTIONS /health desde https://app.statia.me → 200, permiso https://app.statia.me · OPTIONS /health desde https://origen-ajeno.invalid → 400, permiso ausente |
| [1.7](humo/1.7/README.md) | Pantalla de acceso desde Datos sin sesión | Acceso | humo | despliegue | PASE | 1 | La URL profunda de Datos sin sesión terminó en /login con título, dos campos, botón habilitado y enlace a registro. |
| [1.8](humo/1.8/README.md) | Disponibilidad de Supabase Auth | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.9](humo/1.9/README.md) | Lectura mínima de BD y Storage | Acceso | humo | despliegue | PASE | 1 | Listado propio, listado de archivos y descarga del original sintético respondieron 200 con el contenido esperado. |
| [1.10](humo/1.10/README.md) | Primer listado del panel tras autenticarse | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.11](humo/1.11/README.md) | Presencia de la clave de OpenAI | Acceso | humo | local/CI | PASE | 2 | OPENAI_API_KEY configurada: sí. Solicitudes a OpenAI: 0. |
| [1.12](humo/1.12/README.md) | Disponibilidad pública de API y aplicación | Acceso | humo | despliegue | PASE | 1 | GET https://api.statia.me/health → 200 application/json · GET https://app.statia.me → 200 text/html; charset=utf-8 |
| [1.13](caja-negra/1.13/README.md) | Sintaxis de correo y contraseña vacía | Acceso | caja-negra | despliegue | PASE | 2 | Las tres sintaxis inválidas mostraron «Ingresa un correo electrónico válido.», la contraseña vacía «Ingresa tu contraseña.» y no hubo solicitudes a Auth. |
| [1.14](unitaria/1.14/README.md) | API de FastAPI en ASGI | Acceso | unitaria | local/CI | PASE | 1 | pytest: 3 aprobadas, 0 fallidas, 0 errores, 0 omitidas. |
| [1.15](unitaria/1.15/README.md) | Núcleo de configuración y autenticación | Acceso | unitaria | local/CI | PASE | 1 | pytest: 10 aprobadas, 0 fallidas, 0 errores, 0 omitidas. |
| [1.16](caja-blanca/1.16/README.md) | Ramas de validación de sesión | Acceso | caja-blanca | local/CI | PASE | 1 | core/auth.py: líneas 30/33, ramas 4/6 (66.7%); base 17 líneas y 1 ramas. |
| [1.17](caja-blanca/1.17/README.md) | Ramas de configuración | Acceso | caja-blanca | local/CI | PASE | 2 | core/config.py: líneas 50/50, ramas 4/4 (100.0%); base 49 líneas y 3 ramas. |
| [1.18](e2e/1.18/README.md) | Cerrar sesión y retomar una conversación | Acceso | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.19](integracion/1.19/README.md) | Rutas privadas sin credencial | Acceso | integracion | despliegue | PASE | 1 | Las cuatro rutas privadas devolvieron 401 con el mensaje de sesión. |
| [1.20](integracion/1.20/README.md) | Rechazo de un token inválido | Acceso | integracion | despliegue | PASE | 1 | Bearer inválido 401 y sesión propietaria 200 en la misma ruta. |
| [2](unitaria/2/README.md) | Suite de frontend | Proyectos y contexto | unitaria | local/CI | PASE | 2 | Vitest: Test Files  22 passed (22) · Tests  141 passed (141) |
| [2.1](funcional/2.1/README.md) | CRUD general y tesis | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.2](caja-negra/2.2/README.md) | Límites del contrato de contexto | Proyectos y contexto | caja-negra | despliegue | PASE | 2 | El límite válido se guardó y los cinco casos inválidos devolvieron 422 sin cambiar la revisión 1. |
| [2.3](funcional/2.3/README.md) | Importar, guardar y recuperar contexto de tesis | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.4](integracion/2.4/README.md) | Aislamiento RLS entre dos cuentas | Proyectos y contexto | integracion | despliegue | PASE | 1 | La cuenta ajena no vio el proyecto ni sus rutas y la propietaria conservó el acceso. |
| [2.5](integracion/2.5/README.md) | Migraciones y políticas en PostgreSQL local | Proyectos y contexto | integracion | local/CI | PASE | 1 | PGlite: 12 de 12 aprobadas, 0 fallos. |
| [2.6](unitaria/2.6/README.md) | Contratos de modelos del backend | Proyectos y contexto | unitaria | local/CI | PASE | 2 | pytest: 2 aprobadas, 0 fallidas, 0 errores, 0 omitidas. |
| [2.7](unitaria/2.7/README.md) | Componentes React de conversación y resultados | Proyectos y contexto | unitaria | local/CI | PASE | 2 | Vitest: Test Files  2 passed (2) · Tests  5 passed (5) |
| [2.8](caja-negra/2.8/README.md) | Nombre de proyecto vacío o con espacios | Proyectos y contexto | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.9](caja-negra/2.9/README.md) | Límite de 120 caracteres en nombre | Proyectos y contexto | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.10](caja-negra/2.10/README.md) | Límite de 2.000 caracteres en descripción | Proyectos y contexto | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.11](caja-negra/2.11/README.md) | Longitud total exacta del contexto | Proyectos y contexto | caja-negra | despliegue | PASE | 2 | 16000 caracteres → 200, 16001 → 422; queda una sola revisión. |
| [2.12](unitaria/2.12/README.md) | Páginas de acceso, panel y espacio de trabajo | Proyectos y contexto | unitaria | local/CI | PASE | 2 | Vitest: Test Files  1 passed (1) · Tests  9 passed \| 5 skipped (14) |
| [2.13](unitaria/2.13/README.md) | Servicio frontend de cambios a CSV | Proyectos y contexto | unitaria | local/CI | PASE | 2 | Vitest: Test Files  1 passed (1) · Tests  1 passed \| 4 skipped (5) |
| [2.14](unitaria/2.14/README.md) | Biblioteca frontend de transporte y procedencia | Proyectos y contexto | unitaria | local/CI | PASE | 2 | Vitest: Test Files  2 passed (2) · Tests  12 passed (12) |
| [2.15](caja-blanca/2.15/README.md) | Ramas de contexto de investigación | Proyectos y contexto | caja-blanca | local/CI | PASE | 2 | api/research_context.py: líneas 27/28, ramas 5/6 (83.3%); base 27 líneas y 5 ramas. models/research_context.py: líneas 42/42, ramas 6/6 (100.0%); base 42 líneas y 6 ramas. services/research_context.py: líneas 18/18, ramas 6/6 (100.0%); base 17 líneas y 5 ramas. |
| [2.16](funcional/2.16/README.md) | Guardar y cancelar cambios de descripción | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.17](funcional/2.17/README.md) | Confirmación y alcance del borrado | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.18](funcional/2.18/README.md) | Tipo bloqueado al editar | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.19](e2e/2.19/README.md) | Proyecto general con recuento verificable | Proyectos y contexto | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.20](e2e/2.20/README.md) | Proyecto de tesis con contexto y análisis | Proyectos y contexto | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.21](integracion/2.21/README.md) | Acceso a contenido de un archivo ajeno | Proyectos y contexto | integracion | despliegue | PASE | 1 | Registros y descarga: 200 para la propietaria y 404 sin contenido para la cuenta ajena. |
| [2.22](integracion/2.22/README.md) | Reaplicación ordenada de migraciones en base nueva | Proyectos y contexto | integracion | local/CI | PASE | 1 | Reaplicación 013: catálogo y MIME idénticos; bucket privado. |
| [2.23](integracion/2.23/README.md) | Permisos de borrado de objetos en PostgreSQL | Proyectos y contexto | integracion | local/CI | PASE | 1 | Cuenta ajena: 0 filas eliminadas. Propietaria: 1 fila eliminada. Listado posterior: 0. |
| [3](unitaria/3/README.md) | Suite de backend | Ingesta e instrumentos | unitaria | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [3.1](caja-blanca/3.1/README.md) | Cobertura de ramas de lectura y contexto | Ingesta e instrumentos | caja-blanca | local/CI | PASE | 2 | services/profiling.py: líneas 311/362, ramas 106/130 (81.5%). services/text_tables.py: líneas 236/296, ramas 94/132 (71.2%). services/formats.py: líneas 19/19, ramas 2/2 (100.0%). services/instruments.py: líneas 205/217, ramas 93/106 (87.7%). services/research_context.py: líneas 17/18, ramas 5/6 (83.3%). models/research_context.py: líneas 42/42, ramas 6/6 (100.0%). api/research_context.py: líneas 27/28, ramas 5/6 (83.3%). Medición directa del proceso de ingesta: 64%. |
| [3.2](caja-negra/3.2/README.md) | Lectura tolerante de CSV | Ingesta e instrumentos | caja-negra | despliegue | PASE | 2 | Los tres CSV se leyeron con sus codificaciones y separadores, con ajustes declarados y originales intactos. |
| [3.3](caja-negra/3.3/README.md) | Formatos estadísticos y no admitidos | Ingesta e instrumentos | caja-negra | despliegue | PASE | 2 | SAV, DTA, TSV y XLS generaron tablas y ODS se rechazó sin quedar asociado. |
| [3.4](funcional/3.4/README.md) | Adjuntar instrumento y dataset | Ingesta e instrumentos | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [3.5](caja-negra/3.5/README.md) | Límite de tamaño de carga | Ingesta e instrumentos | caja-negra | local/CI | PASE | 2 | pytest: 1 aprobadas, 0 fallidas, 0 errores, 0 omitidas. |
| [3.6](unitaria/3.6/README.md) | Servicios de perfilado y tipos de datos | Ingesta e instrumentos | unitaria | local/CI | PASE | 2 | pytest: 13 aprobadas, 0 fallidas, 0 errores, 0 omitidas. |
| [3.7](unitaria/3.7/README.md) | Servicios de instrumentos | Ingesta e instrumentos | unitaria | local/CI | PASE | 2 | pytest: 10 aprobadas, 0 fallidas, 0 errores, 0 omitidas. |
| [3.8](caja-blanca/3.8/README.md) | Ramas de lectura de CSV | Ingesta e instrumentos | caja-blanca | local/CI | PASE | 2 | services/text_tables.py: líneas 163/296, ramas 54/132 (40.9%); base 145 líneas y 47 ramas. |
| [3.9](caja-blanca/3.9/README.md) | Ramas de formatos estadísticos | Ingesta e instrumentos | caja-blanca | local/CI | PASE | 2 | services/formats.py: líneas 19/19, ramas 2/2 (100.0%); base 18 líneas y 1 ramas. services/statfiles.py: líneas 82/87, ramas 28/36 (77.8%); base 77 líneas y 26 ramas. |
| [3.10](caja-blanca/3.10/README.md) | Ramas de ingesta y seguimiento | Ingesta e instrumentos | caja-blanca | local/CI | PASE | 2 | services/ingestion.py: líneas 51/162, ramas 6/38 (15.8%); base 36 líneas y 0 ramas. services/ingestion_worker.py: líneas 61/73, ramas 7/10 (70.0%); base 53 líneas y 6 ramas. |
| [3.11](caja-blanca/3.11/README.md) | Ramas de perfilado de columnas | Ingesta e instrumentos | caja-blanca | local/CI | PASE | 2 | services/profiling.py: líneas 269/362, ramas 78/130 (60.0%); base 246 líneas y 69 ramas. |
| [3.12](caja-blanca/3.12/README.md) | Ramas de extracción de instrumentos | Ingesta e instrumentos | caja-blanca | local/CI | PASE | 2 | services/instruments.py: líneas 199/217, ramas 88/106 (83.0%); base 162 líneas y 72 ramas. |
| [3.13](caja-negra/3.13/README.md) | CSV de cero bytes | Ingesta e instrumentos | caja-negra | despliegue | PASE | 2 | vacio.csv: HTTP 422 · El archivo está vacío. |
| [3.14](caja-negra/3.14/README.md) | CSV con encabezados y sin registros | Ingesta e instrumentos | caja-negra | despliegue | FALLA | 2 | Incumplido: Informa que no hay registros. Se guardó sin vista previa: Análisis posterior, sin repetir el caso: en el despliegue el procesamiento terminó «fallido» y el archivo quedó registrado; el texto «sin vista previa» de arriba es un error de lectura del arnés y no se capturó el mensaje. La misma entrada en local da «La tabla no contiene registros.». En producción INGEST_WAIT_SECONDS=0: la subida responde 201 sin esperar al procesamiento, y docs/ARCHITECTURE.md solo promete rechazar sin dejar registro lo detectado durante esa espera. |
| [3.15](caja-negra/3.15/README.md) | Contenido binario con nombre CSV | Ingesta e instrumentos | caja-negra | despliegue | FALLA | 2 | Incumplido: Se rechaza con 422 y menciona «binarios»; No queda ningún archivo asociado. parece-tabla.csv: HTTP 201 Análisis posterior, sin repetir el caso: en el despliegue el procesamiento terminó «fallido» y el archivo quedó registrado. La misma entrada en local da «El archivo no parece de texto (contiene datos binarios). Expórtalo de nuevo como CSV o JSON.». En producción INGEST_WAIT_SECONDS=0: la subida responde 201 sin esperar al procesamiento, y docs/ARCHITECTURE.md solo promete rechazar sin dejar registro lo detectado durante esa espera. |
| [3.16](caja-negra/3.16/README.md) | Tres encabezados duplicados en CSV | Ingesta e instrumentos | caja-negra | despliegue | PASE | 2 | Columnas ['puntaje', 'puntaje (2)', 'puntaje (3)'] con dos filas y aviso de encabezado repetido. |
| [3.17](caja-negra/3.17/README.md) | Barras verticales con BOM y UTF-16 sin BOM | Ingesta e instrumentos | caja-negra | despliegue | PASE | 2 | UTF-8 con BOM y UTF-16 BE sin BOM se leyeron con barras verticales y aviso del separador. |
| [3.18](caja-negra/3.18/README.md) | Dataset ARFF no admitido | Ingesta e instrumentos | caja-negra | despliegue | PASE | 2 | tabla.arff: HTTP 422 · Usa CSV, TSV, Excel (XLSX o XLS), JSON, SPSS (SAV) o Stata (DTA) para datasets, y PDF, DOCX o Excel (XLSX o XLS) para instrumentos. |
| [3.19](caja-negra/3.19/README.md) | Máximo de filas en CSV | Ingesta e instrumentos | caja-negra | local/CI | PASE | 2 | pytest: 1 aprobadas, 0 fallidas, 0 errores, 0 omitidas. |
| [3.20](e2e/3.20/README.md) | Dataset sin instrumento hasta Datos | Ingesta e instrumentos | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [3.21](integracion/3.21/README.md) | Objeto privado en Supabase Storage | Ingesta e instrumentos | integracion | despliegue | FALLA | 1 | Incumplido: La API confirma la eliminación y el objeto deja de leerse. Solo la propietaria leyó el original; ajena, anónima y ruta pública se denegaron y la eliminación se confirmó. Análisis posterior con una sonda aparte y datos ficticios: tras el DELETE el listado de Storage quedó en 0 y una URL nueva respondió 400; la URL ya leída devolvió la copia en caché (cf-cache-status HIT) y a los 90 s respondió 400. El objeto se borra, pero quien lo había leído con esa sesión puede recibir la copia durante un tiempo corto. En el estado intermedio la descarga por la API respondió 502. |
| [4](funcional/4/README.md) | Explorar y descargar original | Datos y resultados | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.1](funcional/4.1/README.md) | Corregir dataset y conservar original | Datos y resultados | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.2](e2e/4.2/README.md) | Chat, análisis y descarga de resultados | Datos y resultados | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.3](carga/4.3/README.md) | Ingesta y consulta con datos grandes | Datos y resultados | carga | local/CI | PASE | 2 | tesis-1700: 1.4 s, 129.9 MiB · tesis-6300: 1.6 s, 136.1 MiB · 25m: 9.8 s, 231.7 MiB · 300col: 3.9 s, 182.0 MiB · 500col: 9.9 s, 249.4 MiB · 1000col: 3.3 s, 98.0 MiB. Vitest: Test Files  1 passed (1) · Tests  5 passed (5) |
| [4.4](carga/4.4/README.md) | Concurrencia HTTP sin OpenAI | Datos y resultados | carga | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.5](unitaria/4.5/README.md) | Contrato de exportación de resultados | Datos y resultados | unitaria | local/CI | PASE | 1 | pytest: 1 aprobadas, 0 fallidas, 0 errores, 0 omitidas. |
| [4.6](caja-blanca/4.6/README.md) | Ramas de exportación de resultados | Datos y resultados | caja-blanca | local/CI | PASE | 2 | services/chat_exports.py: líneas 58/58, ramas 20/20 (100.0%); base 56 líneas y 18 ramas. services/analysis_exports.py: líneas 60/66, ramas 19/24 (79.2%); base 13 líneas y 2 ramas. |
| [4.7](funcional/4.7/README.md) | Estados vacíos de Datos y Resultados | Datos y resultados | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.8](funcional/4.8/README.md) | Error de listado y recuperación al reintentar | Datos y resultados | funcional | local/CI | PASE | 2 | Vitest: Test Files  1 passed (1) · Tests  1 passed (1) |
| [4.9](funcional/4.9/README.md) | Descarga original de un instrumento Excel | Datos y resultados | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.10](funcional/4.10/README.md) | Buscar archivos con acentos y recargar listado | Datos y resultados | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.11](funcional/4.11/README.md) | Corregir dataset con formatos no admitidos | Datos y resultados | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.12](funcional/4.12/README.md) | Filtrar y recuperar un análisis tras recargar | Datos y resultados | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.13](e2e/4.13/README.md) | Corrección de un formato convertible y descarga XLSX | Datos y resultados | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.14](e2e/4.14/README.md) | Volver a un libro multihoja después de recargar | Datos y resultados | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.15](carga/4.15/README.md) | Derivación en tres tamaños de archivo de prueba | Datos y resultados | carga | local/CI | PASE | 2 | pequeno.csv: 1709 bytes, 1.405 s, RSS hijo 80.7 MiB, combinado 135.4 MiB. mediano.tsv: 208911 bytes, 1.640 s, RSS hijo 89.5 MiB, combinado 144.2 MiB. sintetico.xls: 380928 bytes, 1.447 s, RSS hijo 89.1 MiB, combinado 143.8 MiB. |
| [4.16](carga/4.16/README.md) | Registros concurrentes con sesión y sin IA | Datos y resultados | carga | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.17](carga/4.17/README.md) | Exploración inicial y repetida | Datos y resultados | carga | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.18](carga/4.18/README.md) | Memoria al recorrer todas las hojas | Datos y resultados | carga | local/CI | PASE | 2 | sintetico.xls: 380928 bytes, ingesta en 1.53 s. Tres rondas sobre dos hojas de 3 columnas y 3000 filas, conteos estables y RSS combinado máximo 123.9 MiB. |
| [4.19](funcional/4.19/README.md) | Consultar y descargar un notebook | Datos y resultados | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.20](caja-negra/4.20/README.md) | Archivo original exigido por el notebook | Datos y resultados | caja-negra | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.21](integracion/4.21/README.md) | Coherencia entre chat, Resultados y Notebooks | Datos y resultados | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.22](e2e/4.22/README.md) | Del CSV al notebook ejecutado fuera de Statia | Datos y resultados | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.23](humo/4.23/README.md) | Notebooks vacío y protegido | Datos y resultados | humo | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.24](integracion/4.24/README.md) | Aislamiento de Notebooks entre cuentas | Datos y resultados | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.25](unitaria/4.25/README.md) | Selecciones de Notebooks | Datos y resultados | unitaria | local/CI | PASE | 2 | pytest: 26 aprobadas, 0 fallidas, 0 errores, 0 omitidas. Vitest: Test Files  1 passed (1) · Tests  3 passed (3) |
| [4.26](caja-blanca/4.26/README.md) | Ramas de generación de notebooks | Datos y resultados | caja-blanca | local/CI | PASE | 2 | services/notebooks.py: líneas 256/269, ramas 82/98 (83.7%). api/notebooks.py: líneas 65/67, ramas 9/12 (75.0%). services/notebook_runtime.py: líneas 48/312, ramas 1/96 (1.0%). Ramas pendientes declaradas: la página llena con consulta de la siguiente y la huella original ausente, entre otras; notebook_runtime.py corre en otro proceso y no queda medido aquí (su ejecución la comprueban las pruebas de 4.25). |
| [5](integracion/5/README.md) | Integración de FastAPI con OpenAI | Terra | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.1](agentes/5.1/README.md) | Espera inicial y descripción sin análisis | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.2](agentes/5.2/README.md) | Resultado verificado y código oculto | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.3](agentes/5.3/README.md) | Correspondencia y discrepancia de instrumento | Terra | agentes | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [5.4](agentes/5.4/README.md) | Columna inexistente | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.5](agentes/5.5/README.md) | Ajustes de lectura declarados | Terra | agentes | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [5.6](integracion/5.6/README.md) | Trazabilidad cruzada de la salida histórica de OpenAI | Terra | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.7](agentes/5.7/README.md) | Aclaración ante una petición ambigua | Terra | agentes | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [5.8](agentes/5.8/README.md) | Análisis de tesis sin instrumento | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.9](agentes/5.9/README.md) | Gráfico verificado y recuperable | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
