# Sesión: Excel multihoja inteligente (relaciones, apilado y unión declarados)

Rama `feat/excel-multihoja-relaciones`, creada desde `develop` actualizado en `2ad8a4d`
(fusión del PR #22). Toda detección de relaciones y toda combinación de hojas pertenecen al
motor Python determinista; Terra y Gemini solo reciben agregados (nombres, tipos, conteos y
porcentajes) y explican. Nada se combina sin un plan aceptado. Sin migraciones, variables de
entorno ni dependencias nuevas. El PR #21 (Parquet/DuckDB) no se usó ni se mezcló y no se
cambiaron los límites vigentes.

## Diagnóstico (comportamiento de `develop`)

- **Encabezados reales.** `workbook.py` tomaba siempre la fila 1 como encabezado. Un libro
  con título, fila vacía o encabezado vacío/repetido quedaba `unavailable` («encabezados
  vacíos o repetidos») y, si era la única hoja, la subida se rechazaba con 422. Las filas de
  totales y notas al pie entraban como registros sin aviso.
- **Hojas auxiliares.** Diccionarios e instrucciones se trataban como hojas de datos: se
  perfilaban y se ofrecían para análisis.
- **Relaciones.** No existía detección; el prompt decía «No hay motor de uniones entre hojas».
  Los planes solo admitían `selected_sheet`; cualquier otra hoja se rechazaba y `joins` se
  rechazaba siempre.
- **Mismas regiones.** Perfil, «Ver datos» y preparación leían cada uno la hoja desde la fila 1
  con código propio.

## Diseño elegido y por qué

1. **Lectura tolerante con compatibilidad exacta** (`sheet_layout.py`). Si la fila 1 ya es un
   encabezado válido la lectura es idéntica a `develop` (`layout.legacy=true`), así los libros
   subidos y sus planes y resultados no cambian. Solo en otro caso se detecta la fila de
   encabezado, se nombran vacíos/duplicados con aviso y se señalan (sin eliminar) totales,
   notas y celdas combinadas. El `layout` se guarda por hoja en el JSONB existente y lo
   reutilizan perfil, «Ver datos», preparación, relaciones y vistas: misma región siempre.
2. **Roles** (`sheet_roles.py`): `datos`, `auxiliar` o `ilegible` con motivo. Las auxiliares no
   se analizan. **Decisión: el texto de las hojas auxiliares no se envía al proveedor** (solo
   nombre, papel y motivo): el texto libre de celdas puede contener datos personales y el
   proveedor no lo necesita para explicar la estructura. Por eso el aviso «Información
   compartida» no menciona diccionarios, pero sí se amplió para declarar los nuevos agregados
   entre hojas (conteos y porcentajes de coincidencia de claves).
3. **Evidencia en el subproceso** (`workbook_relations.py`, operación `relations` del worker):
   mismo aislamiento y barreras RSS que el cálculo. Solo agregados; se guarda en
   `stage_data.workbook_structure` con huella para no recalcular.
4. **Vistas como tablas virtuales** (`table_views.py`). En lugar de reescribir el motor y los
   validadores (todo exige `variable.sheet == selected_sheet`), cada hoja distinta de la
   seleccionada y cada vista se presenta como un archivo virtual (UUID5) con esa tabla como
   `selected_sheet`; las salidas se devuelven con el id real. Así reglas de independencia,
   tipificación, alcance y productos se aplican sin cambios, y una vista cuenta como una tabla.
5. **Contrato retrocompatible.** `Plan.data_source` es opcional y se excluye cuando es `None`:
   `plan_snapshot == analysis_plan` y los volcados históricos no cambian. `joins` sigue
   rechazado (y se descarta si el plan usa una vista); la fuente la fija el servidor desde la evidencia (el proveedor solo nombra una
   vista de `candidate_views`) y se revalida al generar, aceptar y ejecutar.
6. **Correcciones del usuario** en `stage_data.workbook_corrections`, desde el panel (turno
   determinista sin proveedor) o desde el chat cuando son inequívocas; prevalecen y una
   independencia declarada invalida (409) planes aceptados que dependían de la unión.
7. **Hoja principal.** Se conserva el contrato previo: sin hoja seleccionada no hay planes
   (ni sobre otras hojas ni sobre vistas). Tras elegirla, las demás hojas de datos y las vistas
   quedan disponibles. La selección sigue siendo del usuario aunque el libro tenga una sola
   hoja de datos más auxiliares.

## Umbrales

| Umbral | Valor | Significado |
| --- | --- | --- |
| Evidencia fuerte | cobertura ≥ 95 % | Clave única en un lado, tipos compatibles, nombres coherentes, sin normalizar. Modo general: se asume y se explica. |
| Evidencia media | ≥ 70 % (o fuerte que necesitó normalizar) | Se menciona como supuesto; no se une por defecto. |
| Evidencia débil | ≥ 30 % o N:M | Se informa; no se propone unir. Por debajo de 30 % no hay relación. |
| Pareado | contención ≥ 80 % en ambos sentidos | 1:1 con medidas compartidas. |
| Límites de evaluación | 10 hojas, 45 pares, 3 claves por par | Lo omitido se declara en la evidencia y su resumen. |
| Ejecución | cobertura ≥ 50 %, ≤ 400 000 celdas, ≤ 20 000 filas | Validación previa a construir filas. |

Detalle en [STATISTICAL_ENGINE](STATISTICAL_ENGINE.md#libros-multihoja-evidencia-y-vistas).

## Cambios por área

- **Backend lectura y roles:** `sheet_layout.py`, `sheet_roles.py`; `workbook.py`
  (`WORKBOOK_PROFILE_VERSION=2`, `layout`, `header_overrides`, aviso del libro actualizado con
  el texto anterior aún reconocido), `profiling.py` y `data_preview.py` (misma región),
  `PUT /files/{id}/sheets/{hoja}/header`.
- **Evidencia y vistas:** `workbook_relations.py`, `table_views.py`, `workbook_context.py`,
  `statistics/worker.py` (operaciones `relations`, virtualización y traza),
  `statistics/preparation.py` (materialización de la vista).
- **Asistente:** instrucciones comunes en `SYSTEM` (Terra y Gemini), `workbook_structure` en el
  contexto, `bind_data_sources`, correcciones por texto, acción `workbook_structure`.
- **Plan y ejecución:** `models/chat.py` (`DataSource`, `WorkbookCorrection`, `HeaderRow`),
  `validate_plan`/`validate_reply` con vistas, `check_corrections` en preparación y ejecución.
- **Resultados:** `result.files[].view`, `analysis_context.result_files`, validador
  `narration_source` y reparación `source_note`, «Fuente de datos» en `resumen.md`.
- **Frontend:** `WorkbookStructurePanel`, `lib/workbook.ts`, frase de fuente en
  `ProposalCard`, traza en `Traceability`, servicio `headerRow`, tipos, aviso de privacidad y
  escenario `?libro` en la revisión visual sintética.

## Pruebas y verificaciones

Resultados reales en Windows 11 (Python 3.12 del `.venv`, Node del proyecto), diciembre 2026.

### Backend

- **pytest módulo a módulo como en CI:** **40 módulos, 915 aprobadas, 1 omitida, 0 fallos**
  (pasada final con el código entregado).
- `tests/test_excel_relaciones.py` (nuevo, 42 pruebas): lectura heredada idéntica; libro
  desordenado (fila de encabezado 3, encabezados vacío y repetido, total, nota, celda
  combinada) con la misma región en perfil, «Ver datos» y preparación; corrección de fila;
  roles; texto auxiliar que nunca llega al proveedor; patrones; evidencia relacional, N:M y
  claves normalizadas; solo agregados; límites declarados; vistas candidatas; enlace y
  revalidación de la fuente; `joins` del proveedor descartados; hoja principal obligatoria;
  correcciones; fuente manipulada; volcado histórico idéntico; **equivalencia unión y pareado
  frente a un CSV ya unido**; traza del apilado; `hoja_origen` nominal; validación previa (1:1,
  duplicados, N:M, cobertura, hash, columna ausente, límite de celdas); `result_files`;
  validador `narration_source`; exportes; ruta de fila de encabezado (409 tras ejecutar); turno
  de corrección desde el panel; cifras de estructura admitidas en la descripción.
- `scripts/check_analysis_quality.py` (ruff `E4,E7,E9,F,I` + formato 120 con los módulos
  nuevos): **All checks passed**. `pip check`: **No broken requirements found**.
- `test_provider_rollback.py` necesita `npm ci --prefix supabase` (igual que el CI); sin esa
  instalación falla con `ERR_MODULE_NOT_FOUND @electric-sql/pglite`; con ella, 10 passed.

### Frontend

`npm run typecheck`, `npm run lint` y `npm run format:check`: sin errores. `npm test`:
**13 archivos, 156 pruebas aprobadas** (incluye `workbook-structure.test.tsx`, 8 pruebas).
`npm run test:deployment`: 2 aprobadas. `npm run build`: correcto, con el aviso previo de
fragmento mayor de 500 kB. Revisión visual sintética `?screen=chat&libro=1` sin errores de
consola.

### Medición de memoria y tiempo (local, no del hosting)

`scripts/measure_workbook_views.py`, libros sintéticos de 20 000 filas, barreras 320 MiB (hijo)
y 450 MiB (API + hijo):

| Escenario | Plataforma | Hijo MiB | Combinado MiB | Segundos |
| --- | --- | --- | --- | --- |
| Evidencia, libro relacional | Windows | 174,3 | 332,1 | 10,06 |
| Evidencia, libro apilable | Windows | 174,9 | 332,9 | 7,78 |
| Vista unida (20 000 filas, 120 000 celdas), descriptivos | Windows | 187,8 | 345,8 | 16,56 |
| Vista apilada (20 000 filas, 80 000 celdas), descriptivos | Windows | 177,1 | 335,5 | 15,34 |
| Evidencia, libro relacional | Linux (WSL Ubuntu 24.04, Python 3.13) | 173,3 | 361,0 | 10,66 |
| Evidencia, libro apilable | Linux | 168,8 | 356,5 | 12,89 |
| Vista unida (20 000 filas, 120 000 celdas), descriptivos | Linux | 215,5 | 403,3 | 20,81 |
| Vista apilada (20 000 filas, 80 000 celdas), descriptivos | Linux | 193,7 | 381,5 | 13,67 |

Todas dentro de las barreras. El caso más ajustado es la vista unida en Linux (403,3 de 450 MiB
combinados): la base de la API en Linux es mayor (187,4 MiB frente a 156,9 en Windows).

`scripts/measure_analysis_memory.py` (referencia previa, 400 000 celdas): Windows hijo 199,3 /
combinado 351,0 MiB, 11,76 s; Linux hijo 227,2 /
combinado 402,4 MiB, 14,43 s.

### Validación en vivo con proveedores reales

API real en proceso (FastAPI `TestClient`), almacenamiento en memoria y proveedores reales de
`backend/.env`: Terra `gpt-6.1-terra` y Gemini `gemini-3.5-flash-lite`. Libros sintéticos
relacional (Pacientes 1:N Mediciones), apilable (2021/2022/2023) y pareado (Pre/Post). Sin
Supabase ni interfaz.

| Proveedor | Libro | Descripción | Recomendación | Ejecución sobre la vista | Narración |
| --- | --- | --- | --- | --- | --- |
| Terra | relacional | Explica la relación (100 %, 1:N, fuerte) | Descriptivo por sexo sobre la unión, con aviso de medidas repetidas | completada | Menciona la unión: 40 pacientes, 120 mediciones, ninguna fuera |
| Terra | apilable | Patrón apilable | ANOVA de Welch por `hoja_origen` | completada | «se apilaron… 30 por año y 90 en total» |
| Terra | pareado | Patrón pareado | t pareada (`id` como pair_id) | completada (2 de 3 corridas; una 502 por columna no utilizable) | Correcta, 1 intento |
| Gemini | relacional | Explica las dos hojas | 502 en 3 corridas: `joins` propios (ahora se descartan), producto «Resúmenes globales» no cubierto, `file_id` inventado y t de Welch sobre un 1:N | — | — |
| Gemini | apilable | Patrón apilable | ANOVA por `hoja_origen` | completada (2 de 2) | «tabla apilada», 1 intento |
| Gemini | pareado | Patrón pareado | t pareada sobre la vista (1 de 3 corridas) | completada | 502: citó una desviación estándar inventada y el validador la rechazó |

Hallazgos corregidos con esta validación: `hoja_origen` se tipaba como cuantitativa cuando las
hojas se llaman «2021»… (ambos proveedores recibían esa pregunta; ya no ocurre); `joins`
propuestos junto a una vista ahora se descartan; un `file_id` inventado se señala como tal; la
descripción puede citar porcentajes de la estructura calculados por Python (Terra fue rechazado
por «100 % de coincidencia»); `DataSourceEvidence.rows` pasó a lista `sheet_rows` porque el SDK
de Gemini rechaza esquemas con `additionalProperties`.

### No validado

- Interfaz completa con Supabase real (inicio de sesión, RLS y Storage): no se introdujeron
  credenciales. El panel se verificó con pruebas y con la revisión visual sintética; la ruta de
  fila de encabezado y el turno de corrección, con la API real sobre almacenamiento en memoria.
- Hosting: las mediciones son locales.
- Gemini `flash-lite` no completó un plan sobre la unión relacional en las corridas hechas; los
  rechazos fueron de los validadores existentes y son correctos, pero la experiencia con ese
  modelo en libros relacionales queda por mejorar.

## Límites conocidos

- Un plan admite una única vista; uniones de más de dos hojas y uniones entre archivos
  distintos quedan fuera.
- La lectura tolerante detecta una sola tabla por hoja (la primera región con encabezado);
  varias tablas en una misma hoja no se separan.
- Las correcciones de fila de encabezado de la hoja seleccionada solo se admiten antes de la
  primera ejecución del proyecto (después, 409: hay resultados que dependen de esa lectura).
- La evidencia se calcula en el subproceso del motor; si está ocupado más de 20 s queda
  `pending` y se reintenta en el siguiente turno.
- Los libros v1 se re-inspeccionan de forma efímera (API y subproceso) cuando hace falta la
  estructura o una hoja no seleccionada: lectura extra del original, sin reescribir metadatos.

## Defectos fuera de alcance observados

- `npm run build` avisa de un fragmento mayor de 500 kB (ya existía).
- Starlette/httpx emite un aviso de obsolescencia en las pruebas con `TestClient`.
- Una prueba de `chat.test.tsx` falló una vez por tiempo y pasó al repetirla (intermitente).
- Gemini `flash-lite` propone con frecuencia planes que los validadores rechazan (productos no
  cubiertos, cifras inventadas en la narración), también fuera de libros multihoja.
- `scripts/measure_workbook_views.py` no está en el CI: la medición en Linux del CI sigue
  cubriendo solo `measure_analysis_memory.py`.

## Propuesta de texto para AGENTS.md (no editado)

> - Excel multihoja: la detección de relaciones y la combinación de hojas pertenecen al motor
>   Python determinista; los proveedores solo reciben agregados y nunca el texto de hojas
>   auxiliares. Nada se combina sin un plan aceptado; `Plan.data_source` es opcional y lo fija
>   el servidor desde la evidencia vigente.

## Correcciones posteriores

Rama `fix/excel-automatico-y-narracion-de-tablas`, sin migraciones.

- **Hoja principal automática.** Regla determinista (`workbook.principal_sheet`): entre las
  hojas de datos legibles (auxiliares e ilegibles no cuentan) se elige la de más registros; ante
  un empate, la primera del libro. Se aplica al subir el libro y, para libros pendientes de
  versiones anteriores, en su siguiente turno, con la misma escritura que `PUT files/{id}/sheet`
  (JWT del usuario). Las hojas ya congeladas no cambian. «usa la hoja X» la cambia si el
  proyecto no tiene ejecuciones; si las tiene, el asistente lo explica en una frase. Se retiraron
  el aviso azul, el desplegable y la instrucción «elige la hoja» del prompt común de Gemini y Terra.
- **Hojas de texto.** Una hoja sin tabla pero con texto (cita, instrucciones) es `auxiliar` con
  su motivo; `ilegible` queda para fallos de lectura y límites (una hoja vacía sigue siendo
  ilegible). Las auxiliares no muestran avisos de lectura.
- **Chat.** La tarjeta del archivo muestra nombre, tipo, tamaño y «Descargar original»; el
  detalle sigue en Datos. Se retiró el panel «Estructura del libro» (no se reutilizó en Datos).
  «el encabezado de la hoja X está en la fila N» / «la tabla empieza en la fila N» se interpreta
  sin proveedor y reutiliza la corrección de encabezado (bloqueada en la hoja principal si hay
  ejecuciones).
- **Narración de tablas largas.** Las frecuencias con más de 20 categorías se envían como
  `category_summary`: las 10 categorías más frecuentes que se repiten (los valores únicos no se
  envían), el total de categorías y el porcentaje de las no listadas (5 si el contexto se
  compacta). El validador admite esas cifras y rechaza frases de «no tengo acceso». Se actualizó
  el aviso «Información compartida con…».
- **Avisos en la prosa.** «Se presenta una opción…» (`conversation.py`) y el motivo de «menos
  opciones de las pedidas» (`alternatives.py`) pasan a la respuesta. Se conservan como aviso:
  «hasta cuatro propuestas por turno» (límite) y «Respuesta parcial…» de
  `planning_validation.py` (fuera de los archivos revisados). `plan_capabilities.py` no añade
  avisos en la recomendación.

Pruebas ejecutadas (dirigidas, por instrucción): backend `test_excel_automatico`,
`test_excel_multihoja`, `test_excel_relaciones`, `test_chat_api`, `test_profiling`,
`test_result_narration`, `test_result_conversation`, `test_frequency_contract`,
`test_catalog_conversation`, `test_direct_conversation`, `test_planning`,
`test_terra_diagnostic`; `ruff` sobre los archivos tocados. Frontend `typecheck`, `lint` y
`chat`, `excel-multihoja`, `workbook-structure`, `thesis-stability` y `providers`.

No ejecutado: batería completa, `pip check`, mediciones de memoria, `npm run build`,
`test:deployment` (quedan para la CI) y la validación en vivo con Terra de un libro con una hoja
de datos y una de texto (no hay un script reutilizable; pendiente de comprobar en el navegador).
