# Sesión: capa de datos columnar para datasets grandes (Parquet + DuckDB)

Rama `feat/datasets-grandes-capa-columnar`, sobre `develop` (`431dc7c`). Objetivo: cargar,
perfilar, consultar y analizar datasets grandes con memoria acotada, sustituyendo los topes
fijos, con estados de carga claros y **sin cambiar ningún resultado numérico**.

> **Estado vigente: sección 11** (integración con Excel multihoja, memoria y límites de 25 MB y
> 200 000 filas). Las secciones 1–10 conservan las cifras de su momento.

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
memoria. En Windows se calibró `MAX_EXECUTION_CELLS` en 800 000 (286 MiB medidos); la
corrección y medición posteriores en Linux con Python 3.12 (sección 10) lo dejan en
**600 000**. El Welch cargó 4 columnas (`medida`, `grupo` y los
identificadores `participante` y `codigo`). Antes el tope era 400 000 celdas **del archivo
completo**; ahora son filas totales × columnas cargadas. Consecuencia real con el valor
predeterminado: una tabla de 1 M de filas se carga, perfila y pagina, pero solo se analiza
hasta ~150 000 filas con 4 columnas (o ~600 000 con una). Analizar 1 M de filas exigiría
≈ 800 MiB en el hijo, es decir, un plan con más memoria (p. ej. 2 GB) y subir las barreras y
`MAX_EXECUTION_CELLS` tras medir de nuevo: **decisión del usuario**.

Durante la sesión el perfil de 1 M de filas superaba la barrera (367 MiB por la columna
`participante` con 1 M de valores distintos); se eliminó la copia redundante de índices y
recuentos en CSV (mismo resultado, pruebas doradas) y bajó a 224 MiB. Los tiempos se tomaron
con otras pruebas ejecutándose en paralelo: son orientativos; la memoria no depende de ello.
En Render Free (0,1 CPU) los tiempos serán mayores; no se midió en Render.

Linux (WSL Ubuntu 24.04, Python 3.12 como el CI y producción, 8 núcleos, sin carga paralela),
medido tras la corrección de la sección 10 («Ver datos» y la lectura del cálculo en sus
procesos hijos):

| Escenario | Ingesta | Pico hijo ingesta | Ver datos (última página, hijo) | Ejecución Welch | Pico hijo ejecución |
| --- | --- | --- | --- | --- | --- |
| 100 000 × 7 (400 000 celdas) | 5,5 s | 147,8 MiB | 1,59 s · 102,6 MiB | 7,9 s | 213,3 MiB |
| 150 000 × 7 (600 000 celdas, tope) | 4,1 s | 150,0 MiB | 0,89 s · 101,4 MiB | 6,9 s | 239,4 MiB |
| 200 000 × 7 (800 000 celdas) | 6,5 s | 163,2 MiB | 0,95 s · 101,4 MiB | 7,8 s | 282,9 MiB |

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
| Filas / columnas por tabla | 1 000 000 / 2000 (hoy 1000) | Techos de cordura; no son topes de memoria |
| Celdas usadas por ejecución | 600 000 (`MAX_EXECUTION_CELLS`, calibrado en Linux) | Barrera de 320 MiB del hijo / 450 MiB combinados (Render Free 512 MB) |
| Tiempo de ingesta | 900 s | 0,1 CPU de Render Free (ver mediciones) |

- Con Supabase Free, un CSV de 50 MB ronda 1 M de filas de 7 columnas. Más tamaño exige un
  plan de pago de Supabase (límite global de archivo mayor), ampliar `file_size_limit` del
  bucket y `MAX_FILE_BYTES`. **Decisión del usuario**; no se cambió ningún plan.
- Render Free (512 MB, 0,1 CPU): ingesta y perfil de 1 M de filas caben (224 MiB en el hijo),
  pero la CPU fraccionaria multiplica los tiempos locales (40 s → varios minutos; el tope de
  ingesta es 900 s). La ejecución queda en 600 000 celdas. Analizar 1 M de filas o tener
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

## 10. Corrección posterior de CI: memoria en Linux

- **Síntoma:** con el pin de la sección 9, el CI llegó más lejos y falló por memoria: primero
  en `tests/test_analysis_api.py` (run `47431428702`) y, tras una primera corrección, en
  `tests/test_assistant_natural.py` (run `47461186247`): 413 «El análisis supera el límite de
  memoria». No tiene relación con la migración 011 (las pruebas usan Storage en memoria).
- **Causa (reproducida en WSL Ubuntu 24.04 con Python 3.12 y las mismas versiones que el CI):**
  en Linux DuckDB retiene ~30 MiB fijos al abrir la primera conexión y ~50-70 MiB en total por
  proceso que lo usa; no los devuelve al cerrar y ningún ajuste del asignador lo reduce. En
  Windows esa retención es mucho menor, por eso no se vio en local. La rama cargaba DuckDB en
  el proceso de la API (derivación de históricos, «Ver datos», reinspección de libros antiguos)
  y en el proceso de cálculo, justo cuando este ya tenía scipy y matplotlib cargados. Con
  Python 3.12 el script de memoria del CI pasaba de 396,2 MiB en `develop` a 466,1 MiB
  (barrera conjunta 450): análisis que hoy funcionan habrían fallado también en producción.
- **Corrección:**
  - `columnar.py` importa DuckDB de forma diferida; la API no lo carga nunca
    (`test_api_process_never_loads_duckdb`).
  - `opened_tables` ya no deriva: para un histórico solo descarga el original y el proceso hijo
    lo deriva con `derived.local_table`.
  - «Ver datos» corre en `services/table_worker.py` y la reinspección de libros antiguos en el
    hijo de ingesta, ambos con `run_calculation` y el cerrojo del motor. Una prueba verifica
    que «Ver datos» no abre DuckDB en el proceso de la API.
  - El cálculo no carga DuckDB: `statistics/reader.py` es un proceso lector breve que lee las
    columnas (o deriva el original) y entrega perfil, filas y huella con los mismos tipos
    Python (pickle entre procesos propios). El worker lee **antes** de importar el motor, así
    que la memoria del lector no coincide con la de scipy/matplotlib. Si la lectura anticipada
    falla, el flujo normal la repite y devuelve el error en el mismo orden que antes.
  - `MAX_EXECUTION_CELLS` pasa de 800 000 a **600 000**, calibrado en Linux con Python 3.12
    (tabla de la sección 4): 239,4 MiB en el hijo y ~385 MiB sumando la API.
  - La barrera conjunta pasa a la constante `analysis_worker.COMBINED_MEMORY_MB` (450, igual
    en producción y en pruebas). Un margen de 500 solo para pruebas, probado en el camino, se
    retiró al no hacer falta.
- **Memoria resultante (Linux, Python 3.12):** script de memoria del CI, hijo 245,0 MiB y
  suma 407,1 MiB (`develop`: 221,7 y 396,2). En la batería, el peor caso medido con sonda fue
  415,2 MiB sumados (`develop`: ~424).
- **Coste:**
  - «Ver datos» arranca un proceso por página: ~0,9-1,6 s en Linux frente a ~0,05 s antes.
  - Cada lectura para un cálculo arranca un proceso lector (~1 s más por ejecución). La
    batería del backend tarda más, sobre todo en Windows, donde arrancar procesos es caro.
- **Hosting:** el profesor pidió dejar Render porque la red de la universidad bloquea esas
  aplicaciones. Nada de esta corrección depende de Render, pero las barreras y
  `MAX_EXECUTION_CELLS` suponen un servidor Linux de 512 MB con Python 3.12: con el nuevo
  proveedor hay que medir de nuevo con `scripts/measure_large_datasets.py` y
  `scripts/measure_analysis_memory.py`. Elegir proveedor y plan es decisión del usuario.

## 11. Integración con Excel multihoja, memoria y límites prudentes (2026-12-06)

Se fusionó `feat/analisis-excel-todas-las-hojas` (PR #25, commit `5be71fe`) en esta rama. Manda el
comportamiento de Excel: donde chocaba, se adaptó la capa columnar.

### Cómo quedó la integración

- La lectura tolerante (`sheet_layout`) ocurre al derivar cada hoja y en streaming. Perfil, «Ver
  datos», ejecución, relaciones y vistas leen ese Parquet (`SCHEMA_VERSION` 2; los de la versión 1
  se ignoran y se usa el original).
- Relaciones y vistas leen por columnas (`services/sheet_tables.py`) y solo en procesos hijos.
- **Corregir la fila de encabezado** relee el libro en el proceso de ingesta, sube el Parquet nuevo
  de esa hoja y elimina el anterior. Cada derivado guarda su `header_row`: si no coincide con la
  corrección vigente, no se usa.
- Desaparecen la selección de hoja y su aviso en el chat, como en el PR #25.

Diferencias deliberadas frente a `5be71fe`, solo en libros atípicos:

- En una tabla que no empieza en la fila 1, una última fila formada solo por fórmulas sin valor
  guardado se conserva como registro, para que la ejecución la revise.
- Una hoja con las 30 primeras filas vacías, o con filas de ancho irregular, queda no disponible
  con su motivo; ya no impide leer el resto del libro.

### Memoria en Linux (WSL Ubuntu 24.04, Python 3.12, versiones del CI)

Barreras sin cambios: 320 MiB (hijo) y 450 MiB (API + hijo).

| `measure_analysis_memory.py` | API | Hijo | Combinado |
| --- | --- | --- | --- |
| Antes (`78b2b2c`) | 157,5 | 267,1 | 442,0 |
| Con Excel integrado, sin más cambios | 157,9 | 277,6 | 453,0 (supera la barrera) |
| **Ahora** | 68,3 | 237,9 | **323,9** |

Cambios, ninguno en las fórmulas estadísticas:

- `inspect_file` trabaja en el proceso de ingesta: quien lo llama no carga DuckDB.
- La API importaba SciPy (~65 MiB) solo para leer un umbral de asimetría; ya no. NumPy y openpyxl
  (~25 MiB) se importan solo donde se usan. Una prueba exige que la API no cargue DuckDB, NumPy,
  SciPy ni Matplotlib.
- El lector entrega las filas por lotes a un temporal y termina antes de que el cálculo las monte;
  la última preparación transforma las filas leídas sin copiarlas.
- Modas y puntos superpuestos se cuentan con NumPy, e histogramas y cajas reciben arreglos: con
  listas, Matplotlib creaba un objeto por valor.

### Límites vigentes

| Límite | Valor |
| --- | --- |
| Archivo de datos | 25 MB (JSON 10 MB); instrumentos 10 MB |
| Filas por tabla u hoja | 200 000 (1000 columnas) |
| Celdas usadas por ejecución | 600 000 (filas × columnas cargadas) |
| Celdas por vista entre hojas | 400 000, sin cambios: en ese tope la unión llega a 245 MiB en el hijo |

Con 200 000 filas, un análisis admite tres columnas, contando los identificadores que el motor
revisa (dos medidas si la tabla tiene un identificador). Una vista de 200 000 filas admite la clave
y una medida. Por encima, el mensaje indica el máximo.

### De la subida al resultado, cerca del límite

`scripts/measure_upload_to_result.py`: API real por HTTP, archivos sintéticos, proveedor
controlado y almacén de pruebas en disco. La API medida (~102 MiB) incluye los módulos de prueba.

| Paso | Tiempo | Hijo | API + hijo |
| --- | --- | --- | --- |
| CSV 24,2 MiB, 200 000 × 6: subida e ingesta | 16,8 s | 263,4 | 364,5 |
| CSV: descriptivo de una medida | 8,0 s | 263,8 | 365,2 |
| CSV: Pearson, 600 000 celdas (tope) | 12,8 s | 289,7 | 391,9 |
| XLSX 20,8 MiB, hojas de 200 000 × 14 y 40 000 × 3: subida e ingesta | 133,7 s | 280,9 | 384,7 |
| XLSX: relaciones entre hojas y propuesta | 1,7 s | 141,0 | 244,9 |
| XLSX: descriptivo de «Mediciones» | 7,3 s | 250,0 | 354,0 |
| XLSX: descriptivo sobre la unión (200 000 filas) | 12,4 s | 245,0 | 349,3 |

La primera ejecución de esta prueba falló por memoria con una sola variable y 200 000 filas; de ahí
salieron los dos últimos cambios de la lista anterior.

Riesgos: son tiempos de un equipo local de 8 núcleos con otras tareas en marcha; la misma ingesta
de XLSX tardó 75 s sin ellas. Con CPU fraccionaria, un XLSX grande puede
acercarse a los 900 s de ingesta. Sin la migración 011 el Parquet no se guarda y cada análisis
vuelve a leer el libro dentro de los 45 s del cálculo: un XLSX grande los superaría.

### Pruebas de esta integración

| Comprobación | Resultado |
| --- | --- |
| Backend en Linux, módulo por módulo como el CI (42 de 43 módulos) | 943 passed, 4 skipped |
| `test_provider_rollback.py` en Windows (necesita Node, ausente en el WSL usado) | 10 passed; una ejecución anterior, interrumpida, dio 1 fallo `NoSuchProcess` que no se repitió |
| Doradas contra `5be71fe`: perfiles y errores (con encabezados corregidos), preparación, resultados, relaciones, y cálculo por hoja y en vistas apiladas, unidas y pareadas | idénticas |
| `check_analysis_quality.py` | All checks passed |
| Frontend: typecheck, lint, format:check | sin errores |
| Frontend: `chat`, `large-datasets`, `workbook-structure`, `excel-multihoja`, `providers` | 97 passed |

No ejecutado: resto de pruebas y compilación del frontend, pruebas SQL de Supabase (sin cambios en
migraciones), recorrido en el navegador, proveedores reales, Supabase real y hosting.
