# Matriz de pruebas de Statia Platform

- **Plan** · Taller integrador, sprint de validación
- **Fecha** · 9 de diciembre de 2026 (Lima)
- **Autoría del repositorio** · Diego Valverde (devdeox)
- **Base** · `55bc612` de `develop`
- **Rama del taller** · `test/taller-integrador`
- **Repetición** · 10 de diciembre de 2026, `fix/observaciones-taller` desde `c7e5a32`
- **Estabilización del caso 3** · 11 de diciembre de 2026, `fix/estabilidad-suite-backend` desde `bb30a87`

**96 casos** · 96 PASE, 0 OBSERVADO, 0 FALLA, 0 NO EJECUTADO.

La entrega incluye un informe en Word y PDF por cada tipo de prueba. Los [nombres de los nueve informes y sus instrucciones de generación](documentos/README.md#informes-con-fichas-ilustradas) están en la documentación de entregables.

| Tipo | PASE | OBSERVADO | FALLA | NO EJECUTADO | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| humo | 8 | 0 | 0 | 0 | 8 |
| caja-negra | 18 | 0 | 0 | 0 | 18 |
| funcional | 16 | 0 | 0 | 0 | 16 |
| e2e | 8 | 0 | 0 | 0 | 8 |
| unitaria | 12 | 0 | 0 | 0 | 12 |
| integracion | 10 | 0 | 0 | 0 | 10 |
| caja-blanca | 10 | 0 | 0 | 0 | 10 |
| carga | 6 | 0 | 0 | 0 | 6 |
| agentes | 8 | 0 | 0 | 0 | 8 |

Los identificadores continúan la numeración de los cinco grupos de la plantilla. PASE indica que se observó lo esperado. OBSERVADO indica un resultado distinto o una ejecución parcial con hallazgos. FALLA indica un criterio incumplido. NO EJECUTADO identifica un prerrequisito faltante. La severidad representa el impacto de un posible fallo: 1 crítica para el flujo o el aislamiento, 2 importante con alcance acotado. La plantilla muestra números del 1 al 4 sin definir el orden.

| Caso | Caso de uso | Área | Tipo | Estado | Severidad | Comentarios |
| --- | --- | --- | --- | --- | --- | --- |
| [1](humo/1/README.md) | Arranque y protección mínima | Acceso | humo | PASE | 1 | Salud HTTP 200, ruta privada HTTP 401 y redirección a /login verificada en Edge. |
| [1.1](caja-negra/1.1/README.md) | Equivalencias de inicio de sesión | Acceso | caja-negra | PASE | 2 | Tres equivalencias se rechazaron localmente y Supabase rechazó una contraseña incorrecta con HTTP 400. |
| [1.2](caja-negra/1.2/README.md) | Límites de contraseña en registro | Acceso | caja-negra | PASE | 2 | Longitudes 7 y 8 y confirmación distinta verificadas. Se interceptó un solo POST. |
| [1.3](funcional/1.3/README.md) | Inicio de sesión confirmado | Acceso | funcional | PASE | 1 | Supabase Auth respondió 200 y el dashboard siguió accesible tras recargar. |
| [1.4](e2e/1.4/README.md) | Registro, confirmación y primer ingreso | Acceso | e2e | PASE | 2 | En la prueba manual en http://localhost:5173 se envió el formulario de registro, se recibió el correo de confirmación de Supabase y, al abrir el enlace, se mostró /dashboard con la sesión iniciada. |
| [1.5](funcional/1.5/README.md) | Cierre de sesión y retorno a ruta privada | Acceso | funcional | PASE | 1 | La interfaz cerró la sesión y bloqueó el acceso posterior al dashboard. |
| [2](unitaria/2/README.md) | Suite de frontend | Proyectos y contexto | unitaria | PASE | 2 | Vitest. Test Files  18 passed (18) · Tests  131 passed (131) |
| [2.1](funcional/2.1/README.md) | CRUD general y tesis | Proyectos y contexto | funcional | PASE | 1 | Creación de proyectos general y de tesis, disponibilidad de Contexto y edición persistente confirmadas. |
| [2.2](caja-negra/2.2/README.md) | Límites del contrato de contexto | Proyectos y contexto | caja-negra | PASE | 2 | Comprobación de bordes local sin red. ================= 1 passed, 9 deselected, 1 warning in 6.43s ================== |
| [2.3](funcional/2.3/README.md) | Importar, guardar y recuperar contexto de tesis | Proyectos y contexto | funcional | PASE | 1 | El navegador rechazó 100.001 bytes y aceptó 100.000. El contexto se guardó al confirmarlo y se recuperó al recargar. |
| [2.4](integracion/2.4/README.md) | Aislamiento RLS entre dos cuentas | Proyectos y contexto | integracion | PASE | 1 | En ambos sentidos, REST mostró una fila a la propietaria y cero a la otra cuenta. Archivos, contexto y resultados: 200/404. |
| [2.5](integracion/2.5/README.md) | Migraciones y políticas en PostgreSQL local | Proyectos y contexto | integracion | PASE | 1 | PostgreSQL local con PGlite. ℹ tests 11 · ℹ pass 11 · ℹ fail 0 |
| [3](unitaria/3/README.md) | Suite de backend | Ingesta e instrumentos | unitaria | PASE | 1 | En Windows, una invocación en 83 min 59 s con 49 módulos en procesos secuenciales. De 1.048 pruebas, 1.047 aprobadas, 0 fallos, 0 errores y una omisión por falta de STATIA_WELCH_CSV. Los tres casos originales pasaron. |
| [3.1](caja-blanca/3.1/README.md) | Cobertura de ramas de lectura y contexto | Ingesta e instrumentos | caja-blanca | PASE | 2 | Cobertura de líneas y ramas 39% con la selección de pytest. Medición directa del proceso de ingesta: 64% en perfilado y lectura. |
| [3.2](caja-negra/3.2/README.md) | Lectura tolerante de CSV | Ingesta e instrumentos | caja-negra | PASE | 2 | Comprobación de bordes local sin red. ================= 3 passed, 7 deselected, 1 warning in 11.20s ================= |
| [3.3](caja-negra/3.3/README.md) | Formatos estadísticos y no admitidos | Ingesta e instrumentos | caja-negra | PASE | 2 | Comprobación de bordes local sin red. ================= 5 passed, 5 deselected, 1 warning in 13.78s ================= |
| [3.4](funcional/3.4/README.md) | Adjuntar instrumento y dataset | Ingesta e instrumentos | funcional | PASE | 1 | DOCX y CSV asociados con roles distintos. El CSV quedó perfilado con cuatro filas y apareció en Datos. |
| [3.5](caja-negra/3.5/README.md) | Límite de tamaño de carga | Ingesta e instrumentos | caja-negra | PASE | 2 | Comprobación de bordes local sin red. ================= 1 passed, 9 deselected, 1 warning in 4.06s ================== |
| [4](funcional/4/README.md) | Explorar y descargar original | Datos y resultados | funcional | PASE | 1 | Datos mostró la columna puntaje y el valor 40. La descarga original coincidió byte a byte. |
| [4.1](funcional/4.1/README.md) | Corregir dataset y conservar original | Datos y resultados | funcional | PASE | 1 | La corrección explícita unificó la categoría en una copia descargable y el original conservó su hash. |
| [4.2](e2e/4.2/README.md) | Chat, análisis y descarga de resultados | Datos y resultados | e2e | PASE | 1 | Media 25 con cuatro observaciones, histograma mostrado en chat y ZIP con CSV, PNG y resumen. |
| [4.3](carga/4.3/README.md) | Ingesta y consulta con datos grandes | Datos y resultados | carga | PASE | 2 | Los cinco CSV de hasta 500 columnas generaron perfil, registros y exploración. Las tablas de 300 y 500 columnas se procesaron en 7,2 y 17,6 s. La tabla de 1000 conservó el original en 7,7 s. Datos mostró el aviso y descargó 10.044.001 bytes idénticos. La limpieza se confirmó con una consulta sin caché. |
| [4.4](carga/4.4/README.md) | Concurrencia HTTP sin OpenAI | Datos y resultados | carga | PASE | 2 | 15 HTTP 200 y 15 HTTP 401; mediana 16.8 ms, p95 395.1 ms, RSS muestreado 89.4 MiB. |
| [4.5](unitaria/4.5/README.md) | Contrato de exportación de resultados | Datos y resultados | unitaria | PASE | 1 | Contrato aislado de resultados. 1 passed, 1 warning in 11.76s |
| [5](integracion/5/README.md) | Integración de FastAPI con OpenAI | Terra | integracion | PASE | 1 | Se reutilizó el turno de 4.2: OpenAI ejecutó el cálculo y FastAPI permitió recuperar el manifiesto persistido. |
| [5.1](agentes/5.1/README.md) | Espera inicial y descripción sin análisis | Terra | agentes | PASE | 1 | Criterio corregido: la descripción al adjuntar es el comportamiento diseñado; no se guarda ningún análisis. |
| [5.2](agentes/5.2/README.md) | Resultado verificado y código oculto | Terra | agentes | PASE | 1 | 4.2 comprobó la cifra del manifiesto. Al pedir el código exacto, la respuesta no incluyó código Python. |
| [5.3](agentes/5.3/README.md) | Correspondencia y discrepancia de instrumento | Terra | agentes | PASE | 2 | Terra identificó grupo y puntaje en el dataset correspondiente y advirtió la falta de correspondencia con clima. |
| [5.4](agentes/5.4/README.md) | Columna inexistente | Terra | agentes | PASE | 1 | Terra indicó la ausencia de estatura_inventada, sin guardar un resultado adicional. |
| [5.5](agentes/5.5/README.md) | Ajustes de lectura declarados | Terra | agentes | PASE | 2 | Terra declaró decimales, NA y columna vacía sin nombre. El original descargado seguía intacto. |
| [1.6](humo/1.6/README.md) | Arranque local, salud y CORS | Acceso | humo | PASE | 1 | Salud HTTP 200 con identidad de Statia. CORS permitió el origen de Vite (200) y rechazó el origen ajeno (400 sin permiso). |
| [1.7](humo/1.7/README.md) | Pantalla de acceso desde Datos sin sesión | Acceso | humo | PASE | 1 | Una URL profunda de Datos redirigió a /login. El formulario, el acceso al registro y los campos requeridos estuvieron visibles. |
| [1.8](humo/1.8/README.md) | Disponibilidad de Supabase Auth | Acceso | humo | PASE | 1 | Supabase Auth respondió HTTP 200 y confirmó que el proveedor de correo está habilitado. |
| [1.9](humo/1.9/README.md) | Lectura mínima de BD y Storage | Acceso | humo | PASE | 1 | La cuenta de pruebas obtuvo HTTP 200 en el listado mínimo de proyectos y en el listado privado de Storage. |
| [1.10](humo/1.10/README.md) | Primer listado del panel tras autenticarse | Acceso | humo | PASE | 1 | El inicio de sesión abrió el panel. La consulta de proyectos del navegador devolvió HTTP 200 y el control de sesión apareció. |
| [1.11](humo/1.11/README.md) | Presencia de la clave de OpenAI | Acceso | humo | PASE | 2 | La clave de OpenAI está configurada. La comprobación leyó su presencia y realizó cero solicitudes. |
| [1.12](humo/1.12/README.md) | Disponibilidad pública de API y aplicación | Acceso | humo | PASE | 1 | GET de salud público devolvió HTTP 200 con status ok. GET de app.statia.me devolvió HTTP 200 con HTML. |
| [1.13](caja-negra/1.13/README.md) | Sintaxis de correo y contraseña vacía | Acceso | caja-negra | PASE | 2 | Tres sintaxis inválidas de correo y una contraseña vacía con correo válido fueron rechazadas localmente en español. |
| [1.14](unitaria/1.14/README.md) | API de FastAPI en ASGI | Acceso | unitaria | PASE | 1 | pytest ejecutó 3 aprobadas, 0 fallidas, 0 errores y 0 omitidas. |
| [1.15](unitaria/1.15/README.md) | Núcleo de configuración y autenticación | Acceso | unitaria | PASE | 1 | pytest ejecutó 10 aprobadas, 0 fallidas, 0 errores y 0 omitidas. |
| [1.16](caja-blanca/1.16/README.md) | Ramas de validación de sesión | Acceso | caja-blanca | PASE | 1 | auth.py: líneas 28/28 (100.0%, base 17), ramas 4/4 (100.0%, base 1). |
| [1.17](caja-blanca/1.17/README.md) | Ramas de configuración | Acceso | caja-blanca | PASE | 2 | config.py: líneas 50/50 (100.0%, base 49), ramas 4/4 (100.0%, base 3). |
| [2.6](unitaria/2.6/README.md) | Contratos de modelos del backend | Proyectos y contexto | unitaria | PASE | 2 | pytest ejecutó 2 aprobadas, 0 fallidas, 0 errores y 0 omitidas. |
| [2.7](unitaria/2.7/README.md) | Componentes React de conversación y resultados | Proyectos y contexto | unitaria | PASE | 2 | Vitest seleccionó 5 pruebas aprobadas. |
| [2.8](caja-negra/2.8/README.md) | Nombre de proyecto vacío o con espacios | Proyectos y contexto | caja-negra | PASE | 2 | El formulario rechazó el nombre vacío y el formado solo por espacios sin enviar un alta. |
| [2.9](caja-negra/2.9/README.md) | Límite de 120 caracteres en nombre | Proyectos y contexto | caja-negra | PASE | 2 | El campo admitió 120 caracteres y bloqueó el siguiente. Se interceptó un alta cuyo campo tenía la longitud límite. |
| [2.10](caja-negra/2.10/README.md) | Límite de 2.000 caracteres en descripción | Proyectos y contexto | caja-negra | PASE | 2 | El campo admitió 2000 caracteres y bloqueó el siguiente. Se interceptó un alta cuyo campo tenía la longitud límite. |
| [2.11](caja-negra/2.11/README.md) | Longitud total exacta del contexto | Proyectos y contexto | caja-negra | PASE | 2 | pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. JSON del contexto de 16000 caracteres → HTTP 200 JSON del contexto de 16001 caracteres → HTTP 422 |
| [2.12](unitaria/2.12/README.md) | Páginas de acceso, panel y espacio de trabajo | Proyectos y contexto | unitaria | PASE | 2 | Vitest seleccionó 9 pruebas aprobadas. |
| [2.13](unitaria/2.13/README.md) | Servicio frontend de cambios a CSV | Proyectos y contexto | unitaria | PASE | 2 | Vitest · aprobadas 1. |
| [2.14](unitaria/2.14/README.md) | Biblioteca frontend de transporte y procedencia | Proyectos y contexto | unitaria | PASE | 2 | Vitest seleccionó 12 pruebas aprobadas. |
| [2.15](caja-blanca/2.15/README.md) | Ramas de contexto de investigación | Proyectos y contexto | caja-blanca | PASE | 2 | api/research_context.py: líneas 27/28 (96.4%, base 27), ramas 5/6 (83.3%, base 5). models/research_context.py: líneas 42/42 (100.0%, base 42), ramas 6/6 (100.0%, base 6). services/research_context.py: líneas 18/18 (100.0%, base 17), ramas 6/6 (100.0%, base 5). |
| [3.6](unitaria/3.6/README.md) | Servicios de perfilado y tipos de datos | Ingesta e instrumentos | unitaria | PASE | 2 | pytest ejecutó 13 aprobadas, 0 fallidas, 0 errores y 0 omitidas. |
| [3.7](unitaria/3.7/README.md) | Servicios de instrumentos | Ingesta e instrumentos | unitaria | PASE | 2 | pytest ejecutó 10 aprobadas, 0 fallidas, 0 errores y 0 omitidas. |
| [3.8](caja-blanca/3.8/README.md) | Ramas de lectura de CSV | Ingesta e instrumentos | caja-blanca | PASE | 2 | text_tables.py: líneas 160/292 (54.8%, base 142), ramas 54/132 (40.9%, base 47). |
| [3.9](caja-blanca/3.9/README.md) | Ramas de formatos estadísticos | Ingesta e instrumentos | caja-blanca | PASE | 2 | formats.py: líneas 19/19 (100.0%, base 18), ramas 2/2 (100.0%, base 1). statfiles.py: líneas 82/87 (94.3%, base 77), ramas 28/36 (77.8%, base 26). |
| [3.10](caja-blanca/3.10/README.md) | Ramas de ingesta y seguimiento | Ingesta e instrumentos | caja-blanca | PASE | 2 | ingestion.py: líneas 49/155 (31.6%, base 34), ramas 6/34 (17.6%, base 0). ingestion_worker.py: líneas 56/65 (86.2%, base 48), ramas 6/6 (100.0%, base 5). |
| [3.11](caja-blanca/3.11/README.md) | Ramas de perfilado de columnas | Ingesta e instrumentos | caja-blanca | PASE | 2 | profiling.py: líneas 265/356 (74.4%, base 242), ramas 78/130 (60.0%, base 69). |
| [3.12](caja-blanca/3.12/README.md) | Ramas de extracción de instrumentos | Ingesta e instrumentos | caja-blanca | PASE | 2 | services/instruments.py: líneas 199/217 (91.7%, base 162), ramas 88/106 (83.0%, base 72). |
| [3.13](caja-negra/3.13/README.md) | CSV de cero bytes | Ingesta e instrumentos | caja-negra | PASE | 2 | pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. Entrada de 0 bytes → 422: El archivo está vacío. |
| [3.14](caja-negra/3.14/README.md) | CSV con encabezados y sin registros | Ingesta e instrumentos | caja-negra | PASE | 2 | pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. CSV con encabezados sin registros → 422: La tabla no contiene registros. |
| [3.15](caja-negra/3.15/README.md) | Contenido binario con nombre CSV | Ingesta e instrumentos | caja-negra | PASE | 2 | pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. Contenido binario con extensión CSV → 422: El archivo no parece de texto (contiene datos binarios). Expórtalo de nuevo como CSV o JSON. |
| [3.16](caja-negra/3.16/README.md) | Tres encabezados duplicados en CSV | Ingesta e instrumentos | caja-negra | PASE | 2 | pytest · aprobadas 1, fallidas 0, errores 0, omitidas 0. Tres nombres distintos y dos filas recuperadas, con aviso de encabezado repetido. |
| [3.17](caja-negra/3.17/README.md) | Barras verticales con BOM y UTF-16 sin BOM | Ingesta e instrumentos | caja-negra | PASE | 2 | pytest · aprobadas 2, fallidas 0, errores 0, omitidas 0. UTF-8 con BOM y UTF-16 BE sin BOM conservaron columnas y tildes. Ambas lecturas declararon las barras verticales. |
| [3.18](caja-negra/3.18/README.md) | Dataset ARFF no admitido | Ingesta e instrumentos | caja-negra | PASE | 2 | pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. ARFF → 422: Usa CSV, TSV, Excel (XLSX o XLS), JSON, SPSS (SAV) o Stata (DTA) para datasets, y PDF, DOCX o Excel (XLSX o XLS) para instrumentos. |
| [3.19](caja-negra/3.19/README.md) | Máximo de filas en CSV | Ingesta e instrumentos | caja-negra | PASE | 2 | pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. Límite de 2 filas → se perfilaron 2 Tercera fila → 422: La tabla tiene demasiadas filas: el máximo es de 2 filas por tabla. Divide el archivo. |
| [4.6](caja-blanca/4.6/README.md) | Ramas de exportación de resultados | Datos y resultados | caja-blanca | PASE | 2 | chat_exports.py: líneas 58/58 (100.0%, base 56), ramas 20/20 (100.0%, base 18). analysis_exports.py: líneas 60/66 (90.9%, base 13), ramas 19/24 (79.2%, base 2). |
| [1.18](e2e/1.18/README.md) | Cerrar sesión y retomar una conversación | Acceso | e2e | PASE | 1 | Sin sesión el enlace redirigió al login. Tras volver a entrar, se recuperó la misma conversación con su título guardado. |
| [1.19](integracion/1.19/README.md) | Rutas privadas sin credencial | Acceso | integracion | PASE | 1 | Conversaciones, resultados, corrección y contexto devolvieron HTTP 401 con la indicación de iniciar sesión. |
| [1.20](integracion/1.20/README.md) | Rechazo de un token inválido | Acceso | integracion | PASE | 1 | En la misma ruta, el token inválido fue rechazado con 401 y el de la propietaria obtuvo 200. |
| [2.16](funcional/2.16/README.md) | Guardar y cancelar cambios de descripción | Proyectos y contexto | funcional | PASE | 2 | La descripción recortada se guardó con HTTP 200. Cancelar no envió PATCH y la edición guardada reapareció tras recargar. |
| [2.17](funcional/2.17/README.md) | Confirmación y alcance del borrado | Proyectos y contexto | funcional | PASE | 1 | Cancelar conservó el proyecto. Confirmar lo eliminó sin afectar al testigo y el enlace antiguo mostró Proyecto no disponible. |
| [2.18](funcional/2.18/README.md) | Tipo bloqueado al editar | Proyectos y contexto | funcional | PASE | 2 | Ambos radios quedaron deshabilitados. El PATCH omitió el tipo y el proyecto siguió en modo general. |
| [2.19](e2e/2.19/README.md) | Proyecto general con recuento verificable | Proyectos y contexto | e2e | PASE | 1 | El proyecto general guardó 6 frecuencias, 60 registros válidos y 0 ausentes, iguales al recuento TSV. |
| [2.20](e2e/2.20/README.md) | Proyecto de tesis con contexto y análisis | Proyectos y contexto | e2e | PASE | 1 | El título guardado se recuperó y se usó en chat. El manifiesto de edad verificó 58 observaciones y 2 perdidos declarados. |
| [2.21](integracion/2.21/README.md) | Acceso a contenido de un archivo ajeno | Proyectos y contexto | integracion | PASE | 1 | La propietaria obtuvo 200 en registros y descarga. La segunda cuenta obtuvo 404 en ambas rutas. |
| [2.22](integracion/2.22/README.md) | Reaplicación ordenada de migraciones en base nueva | Proyectos y contexto | integracion | PASE | 1 | Las 13 migraciones aplicaron en una base nueva. Reaplicar 013 mantuvo las restricciones, MIME y privacidad. |
| [2.23](integracion/2.23/README.md) | Permisos de borrado de objetos en PostgreSQL | Proyectos y contexto | integracion | PASE | 1 | En PostgreSQL local, la cuenta ajena borró cero filas. La propietaria borró una y confirmó su ausencia. |
| [3.20](e2e/3.20/README.md) | Dataset sin instrumento hasta Datos | Ingesta e instrumentos | e2e | PASE | 1 | La opción No tengo instrumento dejó un solo dataset listo y los registros de peso se abrieron en Datos. |
| [3.21](integracion/3.21/README.md) | Objeto privado en Supabase Storage | Ingesta e instrumentos | integracion | PASE | 1 | Storage devolvió los bytes originales a la propietaria con 200 y rechazó la cuenta ajena (400) y la lectura pública (400). |
| [4.7](funcional/4.7/README.md) | Estados vacíos de Datos y Resultados | Datos y resultados | funcional | PASE | 2 | Datos mostró el estado sin archivos y Resultados el estado sin análisis. |
| [4.8](funcional/4.8/README.md) | Error de listado y recuperación al reintentar | Datos y resultados | funcional | PASE | 2 | La respuesta 503 inyectada mostró el error. Reintentar consultó FastAPI, obtuvo 200 y recuperó el estado vacío. |
| [4.9](funcional/4.9/README.md) | Descarga original de un instrumento Excel | Datos y resultados | funcional | PASE | 1 | Datos mostró el rol Instrumento y devolvió un XLS de 9728 bytes idéntico al original. |
| [4.10](funcional/4.10/README.md) | Buscar archivos con acentos y recargar listado | Datos y resultados | funcional | PASE | 2 | La consulta con tildes encontró solo el TSV, la búsqueda ajena mostró cero coincidencias y Actualizar recuperó los dos archivos. |
| [4.11](funcional/4.11/README.md) | Corregir dataset con formatos no admitidos | Datos y resultados | funcional | PASE | 2 | DOC y ODS se rechazaron con HTTP 422 antes del diagnóstico. La API no creó trabajos y los originales conservaron su SHA-256. |
| [4.12](funcional/4.12/README.md) | Filtrar y recuperar un análisis tras recargar | Datos y resultados | funcional | PASE | 1 | Se recuperó el manifiesto real de 5.8 (n=3, media 61,5) cargado como dato de prueba. El filtro excluyó la otra conversación, volvió a mostrar la tabla tras recargar y abrió la conversación de origen del dato de prueba. Cero turnos nuevos. |
| [4.13](e2e/4.13/README.md) | Corrección de un formato convertible y descarga XLSX | Datos y resultados | e2e | PASE | 1 | Se descargó y abrió el XLSX real con Datos y Etiquetas. Conservó 60 filas y los perdidos declarados, cambió solo 23 celdas de distrito y el SAV quedó intacto. |
| [4.14](e2e/4.14/README.md) | Volver a un libro multihoja después de recargar | Datos y resultados | e2e | PASE | 1 | La segunda hoja, Mediciones, tuvo los mismos registros antes y después de recargar. La descarga XLS conservó los bytes. |
| [4.15](carga/4.15/README.md) | Derivación en tres tamaños de archivo de prueba | Datos y resultados | carga | PASE | 2 | Ingesta de tres tamaños, con pico RSS combinado: CSV 213 B, 3.08 s, 143.8 MiB · TSV 1417 B, 2.61 s, 143.7 MiB · XLS 13824 B, 2.08 s, 145.2 MiB. |
| [4.16](carga/4.16/README.md) | Registros concurrentes con sesión y sin IA | Datos y resultados | carga | PASE | 2 | Ocho HTTP 200 con 20 filas idénticas, concurrencia 4, mediana 5456.9 ms, p95 8151.3 ms y pico 174.8 MiB. |
| [4.17](carga/4.17/README.md) | Exploración inicial y repetida | Datos y resultados | carga | PASE | 2 | Cuatro perfiles idénticos con HTTP 200. Primera consulta 2162.8 ms, mediana de repetición 940.1 ms y pico 176.5 MiB. |
| [4.18](carga/4.18/README.md) | Memoria al recorrer todas las hojas | Datos y resultados | carga | PASE | 2 | Tres rondas y 2 hojas. Conteos estables y RSS combinado máximo 132.1 MiB. |
| [5.6](integracion/5.6/README.md) | Trazabilidad cruzada de la salida histórica de OpenAI | Terra | integracion | PASE | 1 | La evidencia real de 4.2 concilió media, n, marcadores y contenido del ZIP en las dos variantes. Cero turnos nuevos. |
| [5.7](agentes/5.7/README.md) | Aclaración ante una petición ambigua | Terra | agentes | PASE | 2 | Terra pidió precisar la comparación. El listado real confirmó cero análisis guardados para la conversación. |
| [5.8](agentes/5.8/README.md) | Análisis de tesis sin instrumento | Terra | agentes | PASE | 1 | La tesis registró un dataset y cero instrumentos. El manifiesto y la tabla recuperados confirmaron n=3 y media 61,5. La relectura consumió cero turnos nuevos. |
| [5.9](agentes/5.9/README.md) | Gráfico verificado y recuperable | Terra | agentes | PASE | 1 | La tabla con n=3 y media 61,5 y el histograma figuran en el manifiesto. El PNG cargó en Chat y Resultados y abrió desde el ZIP. |

## Alcance y repetición

Las pruebas se ejecutan en Windows con Python 3.12, Node 24 y, para el navegador, Playwright con Edge. Los casos aislados usan componentes reales de Statia y dobles cuando corresponde. Los casos de integración remota usan solo las cuentas de pruebas desde la aplicación local. La carga se limita a datos locales y rutas sin IA. Véase [CONTINUAR.md](CONTINUAR.md) para el resultado del entorno, las comprobaciones de entrega, el consumo de Terra y los pendientes.

Desde la raíz, ejecutar el `ejecutar.py` de la ficha con `backend/.venv/Scripts/python.exe`. La ampliación del primer bloque admite `pruebas/taller_ampliacion.py <caso>` y `pruebas/taller_ampliacion.py --actualizar-fichas` para trasladar sus resultados al índice. Para el segundo bloque usar `pruebas/taller_chat2.py <caso>` y `--actualizar-fichas`. El cierre se ejecuta con `pruebas/taller_chat3.py 5.7 5.8 5.9 4.12 4.13 --autorizar-turno`. Para repetir filtro y recarga de 4.12 sin IA, usar `pruebas/taller_chat3.py 4.12 --completar-filtro`. El ejecutor reutiliza el manifiesto verificado de 5.8 como dato de prueba en un proyecto temporal. Los recorridos de IA requieren `--autorizar-turno` y consultan el presupuesto antes de enviar. Si Playwright está en `backend/.venv/taller-deps`, definir `$env:PYTHONPATH = (Resolve-Path backend/.venv/taller-deps).Path` desde PowerShell. Los runners de Node requieren sus dependencias instaladas. Para 3.1 y los casos en navegador, instalar `coverage`, `playwright` y `python-docx` en el entorno de pruebas o en `backend/.venv/taller-deps`. La opción `--vivo` inicia una API y un frontend efímeros y ejecuta los recorridos en navegador como grupo. Usa `STATIA_TEST_EMAIL` en el entorno o en `backend/.env` y `STATIA_TEST_PASSWORD` en ese archivo ignorado. Para 2.4 usa además `STATIA_RLS_EMAIL` y `STATIA_RLS_PASSWORD` en el mismo archivo. El registro acumulado contiene los envíos autorizados. Las consolas de cada ficha registran los intentos interceptados antes de FastAPI.

Repetición de observaciones del taller. Ejecutar los guiones de las fichas 1.20, 3, 4.3 y 5.7. El [caso 3](unitaria/3/README.md) se invoca una vez y ejecuta cada módulo del backend en un proceso de pytest separado y secuencial. El caso 4.3 admite `--repetir-aviso` para comprobar Datos con la medición ya registrada. El caso 5.7 requiere `--autorizar-turno --repetir-5-7` y comprueba el tope acumulado de 29 antes de enviar.
