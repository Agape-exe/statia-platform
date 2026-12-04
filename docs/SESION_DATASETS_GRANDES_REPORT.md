# Sesión: capa de datos columnar para datasets grandes (Parquet + DuckDB)

Rama `feat/datasets-grandes-capa-columnar`, sobre `develop` (`431dc7c`). Objetivo: cargar,
perfilar, consultar y analizar datasets grandes con memoria acotada, sustituyendo los topes
fijos, con estados de carga claros y **sin cambiar ningún resultado numérico**.

## 1. Diagnóstico (estado anterior)

| Punto | Antes | Problema |
| --- | --- | --- |
| Subida | `await file.read(MAX_FILE_BYTES + 1)` en memoria; 10 MB | Todo el archivo en RAM de la API |
| Perfil | `inspect_file` en un hilo de la API: CSV/JSON/XLSX completos como listas Python | Sin barrera RSS; techo de 20 000 filas y 120 columnas para no agotar 512 MB |
| Ver datos | Descargaba y reinterpretaba el original completo en cada página | Coste lineal por página |
| Ejecución | El subproceso recibía el original completo (base64) y lo reinterpretaba | Tope de 400 000 celdas **por archivo**, aunque el plan usara 2 columnas |
| Proveedor | Contexto con todas las columnas del perfil | Una tabla ancha superaba `GEMINI_CONTEXT_CHARS` y respondía 413 |
| Estados | Subida síncrona: perfilado dentro de la petición | Sin progreso; un fallo de red perdía todo |

Los topes protegían la memoria porque cada paso materializaba la tabla completa en objetos
Python (≈ 100–200 bytes por celda).

## 2. Diseño elegido y por qué

**Un Parquet derivado por tabla u hoja, consultado con DuckDB embebido**, en el mismo bucket
privado y con la misma RLS que el original. Motivos:

- **Memoria acotada por diseño**: DuckDB lee por columnas y grupos de filas, con
  `memory_limit` (96 MB), un hilo y derrame a disco temporal. El perfil, «Ver datos» y la
  ejecución leen solo las columnas que necesitan.
- **Sin infraestructura nueva**: DuckDB es una biblioteca (`duckdb==2.0.1`, rueda sin
  dependencias). No hay Redis, Celery ni servicios externos; un worker Uvicorn. No se
  añadieron pyarrow ni polars: DuckDB escribe y lee Parquet por sí mismo.
- **Fidelidad**: el Parquet guarda el **texto crudo** de cada celda (`c{i}`), y para JSON/XLSX
  una etiqueta de tipo (`t{i}`) y fórmulas/literales (`o{i}`). El perfil reproduce
  exactamente `str.strip()`, marcadores ausentes, ceros a la izquierda («007»), fechas,
  booleanos y fórmulas. Una conversión de tipos en la ingesta habría cambiado resultados.
- **Original intacto**: el derivado es reproducible desde el original; si falta (archivos
  históricos o bucket sin la migración 011) se deriva de forma efímera con el mismo código.
- **Sesión 4**: `opened_tables` abre varias tablas de un libro en un directorio y una sola
  conexión DuckDB, sin implementar uniones ni apilado.

Alternativas descartadas: pgvector (no aplica, ver §6), cargar en tablas de Postgres
(cuotas de Supabase Free, RLS por fila y escritura masiva con el JWT del usuario), pandas o
polars en memoria (no acota memoria) y servicios de colas (prohibidos por la sesión).

## 3. Cambios por área

- **Subida en streaming** con SHA-256 y deduplicación por `content_sha256`
  (`services/supabase.upload_file`, `download_to`).
- **Ingesta en segundo plano** (`services/ingestion.py`, `ingestion_worker.py`): subproceso con
  barrera RSS de 320 MiB, estados `pendiente/procesando/listo/fallido`, progreso y etapa,
  espera híbrida `INGEST_WAIT_SECONDS`, estado colgado (> 90 s sin tarea) mostrado como
  fallido reintentable y `POST /files/{id}/ingestion` para reintentar.
- **Derivación** (`services/derivation.py`, `columnar.py`, `derived.py`): CSV, JSON y cada hoja
  XLSX (lectura incremental) a Parquet; caché local verificada por SHA-256 con LRU.
- **Perfil por columna** (`services/profiling.py`): mismo `profile_version: 2`,
  `sheet_profiles` y mensajes; lotes `UNPIVOT` y huella encadenada para duplicados en tablas
  anchas (lecturas de 96 columnas como máximo).
- **Ver datos**: `LIMIT/OFFSET` sobre el derivado; contrato `FileRows` sin cambios.
- **Ejecución por columnas usadas** (`statistics/preparation.py`): plan + especificación +
  identificadores/sujeto necesarios para la independencia; `MAX_EXECUTION_CELLS` = filas ×
  columnas usadas. Procedencia (`sha256`, `bytes`) del original: huellas sin cambios.
- **Contexto del proveedor**: `compact_wide_columns` reduce el detalle (`columns_reduced`) y
  luego omite columnas (`columns_omitted`) priorizando las citadas; el proveedor lo declara.
- **Frontend**: subida con progreso (XHR, renovación de sesión ante 401), tarjeta de
  procesamiento con sondeo cada 2 s, reintento solo si `retryable`, «Ver datos» y
  comprensión bloqueados mientras se procesa, aviso de derivado no guardado y textos de
  límites actualizados.
- **Supabase**: migración aditiva `202612040011_derived_tables.sql` con guarda (exige 002 y
  009), MIME Parquet y `file_size_limit` a 50 MB solo si era menor.

## 4. Verificaciones (resultado real)

### Mediciones (Windows 11, Python 3.12.10, 4 núcleos)

`backend/scripts/measure_large_datasets.py` genera los CSV sintéticos en el momento, ejecuta la
ingesta en el proceso hijo real (derivar + perfil v2), pide la última página de «Ver datos» y
una ejecución del motor (Welch con gráficos; en la tabla ancha, descriptivo de 5 ítems) que
carga solo las columnas usadas. RSS muestreado cada 20 ms; «total» = proceso que mide + hijo
(la API real parte de ~90 MiB). La ejecución de la medición eleva `MAX_EXECUTION_CELLS` para
observar el pico real; con el valor predeterminado se rechazaría antes de cargar.

| Escenario | CSV / Parquet | Ingesta | Pico hijo ingesta | Ver datos (última página) | Ejecución | Pico hijo ejecución |
| --- | --- | --- | --- | --- | --- | --- |
| 100 000 × 7 | 3,1 / 0,6 MiB | 4,1 s | 118,6 MiB | 0,071 s | completed, 7,0 s (400 000 celdas) | 227,3 MiB |
| 200 000 × 7 | — | — | 124,0 MiB | — | completed, 9,9 s (800 000 celdas) | 285,6 MiB |
| 300 000 × 7 | — | — | 136,0 MiB | — | completed, 13,0 s (1 200 000 celdas) | 347,0 MiB ⚠ |
| 1 000 000 × 7 | 31,5 / 6,2 MiB | 40,1 s | 224,1 MiB | 0,050 s | completed, 31,0 s (4 000 000 celdas) | 774,1 MiB ⚠ |
| 5 000 × 602 | 5,8 / 1,2 MiB | 19,4 s | 204,5 MiB | 0,188 s | completed, 9,7 s | 180,7 MiB |

⚠ supera la barrera de 320 MiB del hijo: en la aplicación se detendría con el mensaje de
memoria. Por eso `MAX_EXECUTION_CELLS` queda en **800 000** (≈ 155 bytes por celda sobre una
base de ~168 MiB; 286 MiB medidos). El Welch cargó 4 columnas (`medida`, `grupo` y los
identificadores `participante` y `codigo`). Antes el tope era 400 000 celdas **del archivo
completo**; ahora son filas totales × columnas cargadas. Consecuencia real con el valor
predeterminado: una tabla de 1 M de filas se carga, perfila y pagina, pero solo se analiza
hasta ~200 000 filas con 4 columnas (o ~800 000 con una). Analizar 1 M de filas exigiría
≈ 800 MiB en el hijo, es decir, un plan con más memoria (p. ej. 2 GB) y subir las barreras y
`MAX_EXECUTION_CELLS` tras medir de nuevo: **decisión del usuario**.

Durante la sesión el perfil de 1 M de filas superaba la barrera (367 MiB por la columna
`participante` con 1 M de valores distintos); se eliminó la copia redundante de índices y
recuentos en CSV (mismo resultado, pruebas doradas) y bajó a 224 MiB. Los tiempos se tomaron
con otras pruebas ejecutándose en paralelo: son orientativos; la memoria no depende de ello.
En Render Free (0,1 CPU) los tiempos serán mayores; no se midió en Render.

Linux/WSL: no medido. La distribución WSL disponible no tiene un entorno con las
dependencias y crearlo exige descargar paquetes; queda para el usuario
(`python -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python
scripts/measure_large_datasets.py`).

### Validación en vivo (proveedores reales; Auth/REST/Storage en memoria)

Script local no versionado con la API real (`create_app`), Terra (`gpt-6.1-terra`) y Gemini
(`gemini-3.5-flash-lite`) reales; Supabase sustituido por el almacén en memoria de las pruebas.
Los proveedores solo recibieron agregados del perfil.

| Proveedor | Dataset | Subida | Comprensión → plan | Preparación | Ejecución | Narración |
| --- | --- | --- | --- | --- | --- | --- |
| Terra | 100 000 × 7 | listo, 4,2–4,6 s | Welch `medida` ~ `grupo` | READY, 7,2–7,6 s | completed 7,6 s: n = 99 900, t = −5,5684, gl = 99 897,96, p = 2,58·10⁻⁸ | 200 |
| Gemini | 100 000 × 7 | listo | Welch `medida` ~ `grupo` | READY, 6,2 s | completed 6,5 s, mismas cifras | 200 |
| Terra | 5 000 × 602 | listo, 12,4–13,9 s | frecuencias `item_000`, `item_001`, `item_599` | READY, 3,6 s | completed 3,8 s | 200 |
| Gemini | 5 000 × 602 | listo, 13,8 s | mismas frecuencias | READY, 4,0 s | completed 3,8 s | 200 |

En la tabla ancha el contexto envió 108 columnas con detalle mínimo y declaró 494 omitidas;
en planificación incluyó `item_599` porque el usuario la citó. La comprensión lo explicó al
usuario («hay otras 494 columnas cuyo detalle no se incluyó»). Un primer intento con
«estadísticos descriptivos» terminó en 502 por una aclaración metodológica imprescindible
(escala de los ítems), comportamiento previo del asistente y no de la capa de datos.
La primera ejecución ancha falló (422) por memoria de DuckDB en el recuento de filas
duplicadas sobre 600 columnas: se corrigió con lecturas por lotes de 96 columnas y una
huella SHA-256 encadenada (igual al `DISTINCT` exacto, comprobado con duplicados y nulos).

No validado: subida desde el navegador (la herramienta del navegador no adjunta archivos),
Supabase real (migración 011 no aplicada en remoto) y Render.

### Pruebas locales (Windows, resultados reales)

| Comprobación | Resultado |
| --- | --- |
| Backend, módulo por módulo como CI (40 módulos) | 884 passed, 1 skipped (E2E-05 requiere `STATIA_WELCH_CSV`, previo) |
| `tests/test_large_datasets.py` (nuevo) | 11 passed: perfiles/errores y preparación/resultados idénticos a `431dc7c` (CSV, XLSX con hoja, JSON, 9 trabajos), 60 000 filas por API, tope de celdas usadas, tabla ancha, estados, reintento, históricos, 413, original intacto, bucket sin Parquet |
| `scripts/check_analysis_quality.py` (ruff + formato) | All checks passed |
| `pip check` | No broken requirements found |
| Frontend: typecheck, lint, format:check | sin errores |
| Frontend: `npm test` | 13 archivos, 153 passed (5 nuevos en `large-datasets.test.tsx`) |
| Frontend: `test:deployment`, `build` | 2/2 passed; build correcto |
| Supabase: `npm test` | 9/9 passed (incluye guarda, idempotencia, no rebajar límite y RLS de la 011) |

## 5. Límites reales y planes

| Límite | Valor predeterminado | Lo fija |
| --- | --- | --- |
| Tamaño por dataset | 50 MB (`MAX_FILE_BYTES`) | Supabase Storage **Free**: 50 MB por archivo |
| JSON tabular | 10 MB (`MAX_JSON_BYTES`) | Se interpreta completo en memoria |
| Instrumentos PDF/DOCX | 10 MB y 30 MB expandidos | Sin cambios |
| Filas / columnas por tabla | 1 000 000 / 2000 | Techos de cordura; no son topes de memoria |
| Celdas usadas por ejecución | 800 000 (`MAX_EXECUTION_CELLS`) | Barrera de 320 MiB del hijo / 450 MiB combinados (Render Free 512 MB) |
| Tiempo de ingesta | 900 s | 0,1 CPU de Render Free (ver mediciones) |

- Con Supabase Free, un CSV de 50 MB ronda 1 M de filas de 7 columnas. Más tamaño exige un
  plan de pago de Supabase (límite global de archivo mayor), ampliar `file_size_limit` del
  bucket y `MAX_FILE_BYTES`. **Decisión del usuario**; no se cambió ningún plan.
- Render Free (512 MB, 0,1 CPU): ingesta y perfil de 1 M de filas caben (224 MiB en el hijo),
  pero la CPU fraccionaria multiplica los tiempos locales (40 s → varios minutos; el tope de
  ingesta es 900 s). La ejecución queda en 800 000 celdas. Analizar 1 M de filas o tener
  tiempos interactivos exige un plan con más memoria y CPU completa (consultar la tabla
  vigente de Render; p. ej. 2 GB y 1 CPU). **Decisión del usuario**; no se cambió nada.
- El disco temporal de Render es efímero: la caché de derivados se reconstruye desde
  Storage tras un reinicio; no hace falta disco persistente.
- Una ingesta en curso se pierde si el proceso se reinicia; se muestra como fallida
  reintentable a los 90 s (no hay cola durable, como exige la sesión).

## 6. Aclaración minivec / pgvector

No se conoce una extensión de PostgreSQL llamada «minivec» (tampoco aparece en el repositorio
ni en las migraciones); probablemente se refiere a pgvector o a procesamiento vectorizado. **pgvector** almacena embeddings y busca vecinos por similitud
(distancias aproximadas); no calcula estadística exacta ni acelera lecturas por columna, y
usarlo exigiría generar embeddings de los datos. La necesidad real —procesamiento columnar
y vectorizado con memoria acotada— la cubre Parquet + DuckDB, que es lo implementado.

## 7. Decisiones pendientes del usuario

1. Aplicar `202612040011_derived_tables.sql` en el Supabase de validación (después de 002 y 009).
2. Actualizar `backend/.env` con los nuevos límites (el `.env` local conserva 10 MB / 20 000
   filas / 120 columnas y por tanto los topes anteriores siguen activos hasta cambiarlo).
3. Plan de Supabase (archivos > 50 MB) y de Render (analizar > 200 000 filas o tiempos
   interactivos con 1 M). Recomendación: mantener los planes Free para la demostración con
   datasets ≤ 200 000 filas y valorar un plan de Render con 2 GB solo si se necesita analizar
   1 M de filas en vivo, midiendo de nuevo antes de subir los límites.

## 8. Defectos fuera de alcance (solo anotados)

- `tests/test_heterogeneous_planning.py` tiene un F811 previo (redefinición) que ruff no
  revisa porque el archivo no está en `check_analysis_quality.py`.
- Excel: una celda con fórmula de matriz (`ArrayFormula`) se representa como texto de la
  fórmula, igual que antes; sigue sin evaluarse.
- Encabezados raros de Excel, uniones, apilado y multihoja: Sesión 4.

## 9. Corrección posterior de CI

- **Síntoma:** el check `Validaciones / backend` del PR #21 (run `47399279221`, commit
  `2d84afd`) falló en `tests/test_analysis_api.py` con 6 errores `TypeError: get_logger() takes
  1 positional argument but 3 positional arguments (and 1 keyword-only argument) were given`,
  originados en `fastapi/telemetry/_asgi.py:332`, no en el código de la sesión.
- **Causa:** `fastapi>=0.115,<1` resolvió `fastapi 0.165.1`, que trae `opentelemetry-api>=1.44`
  como dependencia transitiva. El último CI verde de `develop` (run `47344983595`) instaló
  `opentelemetry-api 1.45.3`; este run instaló la recién publicada `1.46.0`, que cambió la firma
  de `get_logger`. El entorno local tenía `fastapi 0.163.1`, que no usa esa telemetría.
- **Reproducción:** venv limpio temporal (Windows, Python 3.12.10) con `requirements-dev.txt`
  sin cambios: `fastapi 0.165.1`, `starlette 1.10.0`, `opentelemetry-api 1.46.0` →
  `test_analysis_api.py` 6 failed, 2 passed, mismo `TypeError`.
- **Corrección:** `backend/requirements.txt` añade `opentelemetry-api>=1.44,<1.46` con un
  comentario; hay que revisarlo y retirar el tope cuando `fastapi` publique la compatibilidad.
  No hizo falta acotar `fastapi`.
- **Verificación** (venv limpio recreado con el pin: `fastapi 0.165.1`, `starlette 1.10.0`,
  `opentelemetry-api 1.45.3`): batería módulo por módulo como el CI, 40 módulos, **884 passed,
  1 skipped** (E2E-05, previo); `check_analysis_quality.py` (ruff y formato) OK; `pip check` OK;
  `measure_analysis_memory.py` completado (pico del hijo 235,7 MiB).
- **Aviso no bloqueante:** `starlette 1.10.0` emite `StarletteDeprecationWarning` por usar
  `httpx` con su `TestClient`. No falla ninguna prueba; queda anotado para una sesión futura.
- **Riesgo:** sin este pin, cualquier instalación nueva (por ejemplo un despliegue en Render)
  resolvería `opentelemetry-api 1.46.0` y la API fallaría en cada petición al pasar por la
  telemetría de `fastapi`. Las dependencias no fijadas siguen expuestas a este tipo de rotura.
