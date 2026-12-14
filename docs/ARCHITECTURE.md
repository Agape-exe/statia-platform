# Arquitectura

Vigente: las secciones del chat, Resultados, Notebooks, la capa columnar y «Corregir dataset», y la lectura tolerante
de Excel. Todo pasa por un solo worker de FastAPI con el JWT del usuario; los datos se envían a OpenAI al
calcular en el chat y al corregir un dataset. Configuración, migraciones en orden, límites y costos en
[SETUP](SETUP.md). **Desde «Excel multihoja inteligente», el texto describe sobre todo el motor anterior y
se conserva como registro histórico.**

## Chat con Terra y Code Interpreter (vigente)

Sustituye al flujo de planes, preparación, ejecución y narración. Ese motor y Gemini quedan como
registro histórico: sus mensajes y resultados se consultan, sus rutas de escritura responden 410 y su
código solo se activa con `LEGACY_CHAT=true`, que usan sus pruebas. Las secciones siguientes que
describen planes o proveedores se refieren a ese registro.

**Turno.** `POST …/turns` guarda el mensaje, responde 202 y lanza una tarea (`services/chat.py`). El
navegador consulta `GET …/turns/{id}`, que además renueva el JWT de la tarea. La tarea late cada 20 s
en `conversations.active_since`; sin latido durante 90 s (reinicio de la API) la consulta libera el
turno y ofrece reintentarlo. Máximo 15 minutos por turno. Los pasos iniciales (instrumento, archivos,
reutilización) no usan el modelo. Requiere un solo worker.

**Contenedor.** Uno de 1 GB por conversación y solo si hace falta: la primera solicitud va sin
contenedor, con la función `usar_python`; si Terra la llama, se crea. Si caducó (404), se crea otro, se
suben los datos, se avisa al modelo y se repite una vez. El historial viaja como texto junto con los
resultados guardados (`store: false`); nunca con referencias a contenedores. Cuatro solicitudes como
máximo por turno: decidir, ejecutar, repetir por contenedor y corregir cifras.
Ante una comparación sin variable, grupo ni referencia en la conversación, las instrucciones de Terra
piden aclarar primero con opciones de las columnas y esperar antes de abrir Python o guardar resultados.

**Datos.** `chat_export_worker.py` exporta en un proceso hijo cada hoja a CSV comprimido desde el mismo
Parquet que la vista Datos: mismos encabezados, nombres y ausencias. Es la copia preparada y el camino
principal: `statia.cargar` aplica siempre los filtros sobre la tabla completa. Junto a ella se sube una
vez cada original (datasets e instrumentos, con los límites de subida); `indice.json` lista
sus rutas en `originales` y, por tabla, `original`, `formato`, `fila_encabezado`, `separador` y
`codificacion`. `statia.cargar_original` lo lee tal cual para verificar dudas; si no coincide con la
copia, manda el original. Una llamada real al contenedor (8-12-2026) confirmó pandas 2.2, openpyxl,
python-docx, pypdf, pdfplumber, PyMuPDF y Tesseract, sin xlrd, pyreadstat ni internet. Otra (13-12-2026) comprobó que
así lee la última fila de XLSX, XLS, CSV, TSV, JSON, SAV y DTA, y enteros un DOCX largo y un PDF escaneado. Por eso:

- **XLS**: con el original se sube `xlrd.zip`, hecho con los `.py` del xlrd instalado en el servidor (Python puro);
  `iniciar()` lo añade a `sys.path` (`lector_xls` en el índice) y abre el original intacto.
- **SAV**: se sube una copia XLSX completa, con las hojas «Datos» y «Etiquetas», hecha por `correction_convert.py` en un
  proceso hijo (`correction_worker.py`, acción `convertir`, 120 s). Si no cabe en los límites, se usa la copia
  preparada y no se vuelve a intentar hasta reiniciar la API. El archivo guardado del usuario nunca cambia.

**Originales que fallan.** Cada descarga y cada subida se intenta tres veces (`attempted`). Si no se logra, el análisis
sigue con la copia preparada y el servidor añade un aviso (`lost_notices`): una vez por conversación si la copia tiene
todos los datos, y siempre que falte algo (un dataset sin copia o parte de un instrumento).

**Ajustes declarados.** `chat_context.adjustments` describe lo que la copia interpreta respecto del
original: notas de lectura (`layout`), marcadores convertidos en vacíos con su recuento, columnas vacías
sin nombre omitidas e identificadores leídos como texto. Terra los recibe en la descripción de cada tabla y
el servidor añade una nota fija «Cómo preparé…» a la primera descripción, una vez por archivo.

**Sin vista previa.** Si un CSV, TSV o JSON no se puede interpretar como tabla por un motivo de formato
(`text_tables.Unreadable`: separación imposible, celda de más de 2000 caracteres, estructura desconocida),
la ingesta lo deja `listo` con `metadata.original_only.reason` y sin derivado. Datos lo muestra como «No
hay vista previa; Statia lo analiza desde el original» (las rutas de registros y exploración responden
422) y el chat lo lista como tabla `solo_original`, que se abre con `statia.cargar_original`. Los límites,
los riesgos (ZIP, macros, contraseñas, expansión) y los archivos dañados o binarios se siguen rechazando.
Para CSV y TSV de al menos 1000 columnas con 5000 filas bajo el encabezado, se validan las filas sin
escribir el derivado. Datos muestra el motivo de ancho y ofrece la descarga original. Si un fallo inesperado
de derivación o perfilado impide la vista previa, el proceso de la API registra el paso y el tipo de excepción.
No hay migración: `metadata` es JSONB.

**Resultados.** `chat_functions.py` (solo corre en el contenedor; pandas no es dependencia de
producción) trae descriptivos, Welch, t pareada y alfa; lo demás lo programa Terra. Cada análisis se
registra en un manifiesto `/mnt/data/analisis-<intento>-NN.json` que el servidor valida
(`models/chat_analysis.py`) y guarda en `chat_analyses` dentro de `finish_chat_turn`, con
`analysis_type`, código y tablas; los PNG van a `analysis-results/{usuario}/{proyecto}/{conversación}/`.
En un descriptivo de una variable y una fuente, si la tabla declara observaciones válidas y ausentes,
el servidor contrasta su suma con las filas de la fuente y fija los casos usados y excluidos antes de guardar.
Los casos fuera del filtro también se incluyen en el total excluido.

**Semilla.** `statia.iniciar()` fija `SEMILLA` en `random` y `numpy.random` (que usan scipy y scikit-learn por defecto) y
hace que cada `default_rng()` sin semilla reciba una propia y repetible. Como todo el código guardado empieza con
`iniciar()`, repetirlo con las mismas versiones da las mismas cifras. Una semilla explícita se respeta.

**Presentación.** Al adjuntar archivos, Terra solo los describe a partir del perfil, sin análisis guardado. Solo se le
ofrece Python si hay un instrumento y su texto, o la lista de columnas, no le llega entero. Cada respuesta es un único
mensaje: el modelo coloca marcadores `{{tabla:n.m}}` y `{{grafico:n.m}}`, el servidor los traduce a la posición de los análisis del mensaje (`placed`) y
`ChatAnswer.tsx` pinta ahí la tabla o el PNG guardados. `metadata.inline_results` distingue estas respuestas
de las anteriores, que muestran sus resultados tras el texto. El código se guarda, pero solo lo devuelve Notebooks.

**Qué se mostró.** El historial viaja sin marcadores, así que `chat_context.displayed` reconstruye con los mensajes y
`chat_analyses` qué tablas y gráficos vio la persona en cada respuesta, y `shown_context` lo añade tras los resultados.
Ahí el servidor resuelve «la tabla» y «el gráfico»: son los de la última respuesta que mostró ese tipo, y solo si
mostró varios se pregunta cuál. `results_context` incluye los títulos de los gráficos y marca lo guardado sin mostrar.

**Modo e instrumento.** `chat_context.instructions` cambia las reglas según `project_type`. En tesis, el modelo
usa el contexto (opcional y releído en cada turno de todas las conversaciones), puede hacer hasta tres preguntas
breves, señala contradicciones con los datos y sugiere una vez guardar en Contexto lo que falte; nunca lo escribe.
En ambos modos relaciona el instrumento con las columnas y avisa si no corresponde o corresponde en parte, sin
bloquear el chat.

- **XLSForm adjunto como dataset**: `Chat.with_form` lee sus preguntas del original con el mismo extractor que un
  instrumento (una vez por proceso) y llegan enteras desde el primer mensaje. Se reconoce por sus hojas `survey` y
  `choices` y su encabezado real, aunque la ingesta tomara otra fila. Solo se oculta el detalle de las hojas propias del
  formulario (`xlsform.SHEETS`); las demás hojas del libro se describen como datos y el aviso lo dice.
- **Texto incompleto** (no cabe, páginas sin texto o documento escaneado): la descripción lo marca y el modelo debe leer
  el archivo con `statia.leer_instrumento` (PDF, DOCX y Excel; OCR con Tesseract) antes de decir que algo falta. La
  función deja `lectura-<intento>-*.json`, cuyo texto admite el servidor como fuente de cifras. Ya no se avisa a la
  persona de que un instrumento es largo, porque no falta nada.

**Cifras.** `chat_figures.py` comprueba que cada cifra del texto conste en los manifiestos, los
archivos, el contexto o los mensajes. `chat_measures.py` comprueba además que media, mediana, mínimo, máximo,
desviación, error estándar, varianza, moda, cuartiles y rango intercuartílico nombren la cifra que acompañan: rechaza solo
si en los resultados consta únicamente como otra medida. Si algo falla, pide una corrección; si vuelve a fallar, se
muestran las tablas con una explicación fija.

No se detecta: la variable o el grupo equivocados; la cifra de otro grupo sin repetir la medida («la media de mujeres es
62 y la de hombres 72»); «un promedio menor: 61»; sinónimos como «valor típico» o «la mitad gana menos de»; un
«máximo» que coincide con el mayor valor de una columna que compara grupos; tablas con rótulos que no nombran la medida;
cifras que por redondeo valen para ambas; y lo que cita la persona.

## Resultados

`GET /projects/{id}/chat-analyses` (`api/chat_results.py`) lista `chat_analyses` del más reciente al más
antiguo, de 50 en 50, con filtros por tipo y conversación y sin las tablas, que se piden al abrir cada
resultado. `…/{id}/download` arma el ZIP en memoria (`services/chat_exports.py`): CSV con todos los
decimales, PNG guardados y `resumen.md`, sin el código. `ChatResults.tsx` agrupa por
`analysis_type` y reutiliza la tabla y el gráfico de `ChatAnswer.tsx`; el enlace
`asistente?conversacion={id}` abre la conversación de origen. `AnalysisResults.tsx` conserva los del motor
anterior como «Análisis anteriores» y no aparece si no hay ninguno.

## Notebooks

Permite volver a ejecutar lo que hizo el chat: cada conversación tiene un `.ipynb` para Google Colab con el mismo código
Python. El servidor nunca lo ejecuta.

`GET /projects/{id}/notebooks` (`api/notebooks.py`) lista las conversaciones con análisis; `…/{conversación}` devuelve
el código, los resultados guardados y el estado de cada análisis, y `…/{conversación}/download`, el `.ipynb`.
`Notebooks.tsx` muestra la vista de solo lectura. No hay migración.

**Qué se guarda.** Desde este módulo, cada manifiesto lleva dos datos más dentro de su JSON. `entorno` lo escribe
`statia.registrar` en el contenedor: versiones de Python y de las librerías, huella del módulo y semilla. `copias` lo
escribe el servidor: por cada tabla que el código usa o cita (`tables_in`), el archivo, su SHA-256, la hoja, la fila de
encabezado y la huella de la copia preparada (`copy_digest`). El chat y Resultados no los devuelven (`visible`).
`statia.iniciar()` borra lo que quedó de ejecuciones anteriores y `registrar()` exige que se haya llamado en la misma
ejecución, así que el código guardado ya no depende de mensajes anteriores.

**Qué se puede repetir** (`notebooks.review`):

| Estado | Cuándo |
| --- | --- |
| Se puede ejecutar | El código está completo y empieza con su bloque inicial. Si es anterior a este módulo, se usan las versiones medidas el 7-12-2026. |
| Puede salir distinto | Usa el azar sin semilla guardada, falta la huella de un archivo, tiene un gráfico sin versión conocida, el módulo `statia` cambió después, empieza a mitad de una ejecución o lee un PDF que puede necesitar OCR. |
| No se puede repetir | No hay código (motor anterior), está cortado a 60 000 caracteres, le falta el bloque inicial, o usa un archivo borrado cuya huella no consta. |

Un archivo borrado cuya huella sí consta se puede usar con la copia de la persona. Si `code` reúne varias ejecuciones
seguidas, se repiten en orden, incluidas las que fallaron. Si una ejecución registró varios análisis, se ejecuta una vez
y cada uno muestra lo suyo.

**El notebook** (`services/notebooks.py`) tiene solo estas partes, en este orden:

1. Título, con los análisis de la conversación, y una descripción corta con el método de cada uno.
2. Carga de datos. Nombra los archivos que usó el chat y los reconoce por su SHA-256, no por su nombre. Rechaza
   cualquier otro, lo vuelve a pedir y, mientras falte uno, ninguna celda continúa.
3. Los análisis, uno por uno, con el código íntegro del chat y sus tablas y gráficos debajo. Solo se le añade encima
   `%%analisis n`. Si puede salir distinto o no se puede repetir, lo dice junto a ese análisis.
4. La interpretación que guardó el chat, sin los marcadores ni los avisos que añadió el servidor (`interpretation`). Si
   una respuesta explica varios análisis, va una vez e indica cuáles.
5. La descarga de `resultados.zip`: una carpeta por análisis, con la estructura de la descarga de Resultados y solo con
   lo calculado en el notebook.

No compara nada ni lleva los resultados guardados en tablas; la interpretación sí cita las cifras que escribió el chat.
Tampoco lleva los datos, claves, enlaces ni identificadores de la cuenta. Sí lleva el nombre de los archivos: conviene
saberlo al compartirlo.

**La celda de preparación** va plegada y se puede leer. Copia en archivos, literalmente, los módulos del servidor que leen
los originales y preparan las copias (`support`), el módulo `statia` y `notebook_runtime.py`, que es lo único propio del
notebook; `config.py` se sustituye por uno que solo tiene límites de lectura. Hace falta para que el código reciba lo
mismo que en el chat: crea con `uv` un entorno aparte con las versiones del contenedor (no usa ni cambia las de Colab),
reconstruye las copias y ejecuta cada código en un proceso nuevo con las mismas rutas `/mnt/data`. Si una copia no sale
igual que la que leyó el chat, lo dice junto al análisis.

**Límites.** Según el procesador puede variar el último dígito de una cifra. Las versiones medidas no prueban las de un
análisis antiguo. El notebook usa el módulo `statia` actual: si cambió después del análisis, lo avisa. Lee cuestionarios
DOCX, Excel y PDF con texto; el OCR de un PDF escaneado necesita Tesseract y no va incluido. Colab necesita internet para
instalar las librerías.

**Ejecutar en el navegador** queda fuera. Haría falta Pyodide (Python en WebAssembly), con decenas de megabytes de
descarga y las versiones que publique, no las del contenedor, por lo que las cifras y los gráficos podrían variar. Habría
que comprobar si DuckDB y pyreadstat, que leen los archivos, funcionan ahí o sustituirlos, y ejecutar el código en un
*worker* aislado de la sesión de la persona, con los límites de memoria de una pestaña.

## Capa columnar para datasets grandes (Parquet + DuckDB)

Cada tabla (CSV, TSV, JSON, SAV o DTA) y cada hoja de Excel se deriva a un **Parquet privado** que se guarda en el
bucket `project-files` junto al original (`…/{file}/statia-derivado-{n}.parquet`),
bajo las mismas políticas RLS por propietario. El original no se modifica ni se reescribe;
el derivado es reproducible desde él. Las nuevas subidas declaran `private, no-store, max-age=0`
en Storage. La API pide revalidar las descargas y, al vaciar un proyecto, retira sus registros
de archivos tras confirmar que los objetos se borraron. La web elimina luego el proyecto.
CSV, TSV y JSON pasan por la lectura tolerante
(`services/text_tables.py` + `sheet_layout.read_table`, la misma de Excel): codificación (BOM, UTF-16,
UTF-8, Windows-1252/Latin-1), separador por el ancho más frecuente (`,;\t|`), fila de encabezado, filas
cortas o largas, filas y columnas vacías, coma decimal (Literal numérico con el texto original como
overlay) y JSON anidado o con la tabla dentro de una clave. Un CSV limpio en UTF-8 se lee exactamente
como antes y no guarda `layout`. Esquema v2 (`services/columnar.py`): `c{i}` conserva el
texto crudo de la celda, `t{i}` la etiqueta de tipo (JSON/XLSX), `o{i}` las fórmulas XLSX y
literales JSON; el metadato `statia` guarda encabezados, hoja y origen. Así el perfil y la
ejecución reproducen exactamente las lecturas anteriores (`str.strip()`, «007», `NA`).

- **Subida** (`api/chat.py` → `services/ingestion.py`): el archivo se transmite a disco
  temporal calculando SHA-256 (deduplicación por `content_sha256`). Los CSV/TSV con contenido
  binario o sin registros se rechazan con 422 antes de subir a Storage o crear una asociación,
  incluso con `INGEST_WAIT_SECONDS=0`. Los originales admitidos se suben en streaming a
  Storage con el JWT del usuario. Después una tarea en segundo plano lanza
  `services/ingestion_worker.py` en un subproceso con barrera RSS (como el motor) que deriva
  cada tabla y perfila columna a columna con DuckDB (`memory_limit` 96 MB, un hilo, derrame a
  disco). Estados en `metadata.ingestion`: `pendiente`, `procesando` (con progreso y etapa),
  `listo` y `fallido` (`retryable`). Un estado activo sin tarea viva durante más de 90 s se
  muestra como fallido reintentable (`POST /files/{id}/ingestion`). Si el proceso termina
  antes de `INGEST_WAIT_SECONDS`, la subida (201) devuelve ya `listo`; si no, devuelve el
  estado `procesando` y el frontend lo consulta cada 2 s. Un archivo inválido detectado en
  esa espera se rechaza como antes, sin dejar registro. Mientras un dataset se procesa, comprensión, planes, hojas, perfil y «Ver
  datos» responden 409 con un mensaje en español. Un worker Uvicorn, sin colas externas.
- **Perfil** (`services/profiling.py`): mismo contrato `profile_version: 2` y
  `sheet_profiles`, calculado por columna sobre el derivado (lotes `UNPIVOT` en tablas
  anchas y huella SHA-256 encadenada por lotes de 96 columnas para las filas duplicadas). Las
  pruebas doradas lo comparan con el commit de Excel integrado (`5be71fe`).
- **DuckDB solo en procesos hijos**: en Linux (Render) DuckDB retiene ~30-60 MiB por proceso
  que lo usa, y la barrera conjunta (API + hijo, 450 MiB) suma el proceso de la API. Por eso
  `columnar.py` importa DuckDB de forma diferida y la API no lo carga nunca
  (`test_api_process_never_loads_duckdb`): ingesta, «Ver datos», ejecución y la reinspección
  de libros antiguos corren en subprocesos acotados por `run_calculation`, de uno en uno
  bajo el cerrojo del motor. Tampoco el proceso de cálculo carga DuckDB: un proceso lector
  breve (`statistics/reader.py`) lee las columnas y termina antes de que el worker importe el
  motor, de modo que su memoria no coincide con el pico de scipy/matplotlib.
- **Ver datos** (`services/table_worker.py` → `services/data_preview.py`): `LIMIT/OFFSET`
  sobre el derivado en un proceso hijo, mismo contrato `FileRows`; lecturas por lotes de
  columnas. Tras cada comprobación de acceso con RLS, una página del derivado vigente se
  puede reutilizar sin arrancar el proceso hijo ni pedir el cerrojo del motor. La caché
  local admite hasta 128 páginas y 4 MiB de respuestas serializadas. Distingue por archivo,
  huella del derivado, hoja, rango y columnas omitidas.
- **Exploración de Datos** (`GET /files/{id}/exploration` → `services/exploration_worker.py` →
  `services/exploration.py`): al abrir un dataset en Datos se muestran sus cifras generales y por
  columna, sobre todos los registros y sin proveedor de IA. Parte del perfil v2 guardado, que no
  cambia, y añade desviación estándar, cuartiles sin redondear e histogramas en un proceso hijo
  acotado. Los históricos se derivan del original; un perfil anterior a v2 se recalcula sin
  guardarlo. El resultado se conserva en disco efímero (`statia-exploraciones`, 200 tablas) y solo
  se lee después de comprobar el acceso al archivo con RLS. Exploración y «Ver datos» omiten las
  columnas de `layout.empty_unnamed_columns` (salvo si contienen fórmulas sin valor guardado); el
  perfil y el original las conservan.
- **Ejecución** (`execution_preparation.originals_for` → `statistics/reader.py` →
  `statistics/preparation.py`): el subproceso recibe la ruta local del derivado (descargado y verificado por SHA-256, con
  caché LRU `DERIVED_CACHE_MB`) y carga solo las columnas del plan, de la especificación,
  las de sujeto/identificador necesarias para la independencia y nada más. El tope pasa a ser
  `MAX_EXECUTION_CELLS` (filas × columnas usadas), calibrado en Linux con Python 3.12: 600 000. La procedencia (`sha256`, `bytes`) sigue
  siendo la del original, por lo que las huellas de preparación no cambian.
- **Históricos** (sin `derived`): la API solo descarga el original; el proceso hijo que lo usa
  lo deriva de forma efímera (`derived.local_table`) con el mismo código, sin migrar ni
  reescribir datos. Si Storage rechaza el Parquet (migración 011 no
  aplicada o límite del bucket), el archivo queda `listo` con `ingestion.warning` y se usa la
  misma derivación efímera.
- **Proveedor** (`gemini.compact_wide_columns`): en tablas anchas el contexto primero reduce
  el detalle por columna (`columns_reduced`) y, si no basta, omite columnas (`columns_omitted`)
  priorizando las citadas en la conversación. Gemini y Terra siguen recibiendo solo agregados.
- **Excel multihoja sobre el derivado** (`services/workbook.py` → `services/sheet_layout.py`): la
  lectura tolerante ocurre una sola vez, al derivar cada hoja, y en streaming (una tabla que no
  empieza en la fila 1 pasa por un temporal en disco para averiguar su ancho). Perfil, «Ver datos»,
  ejecución, relaciones y vistas leen ese Parquet y por tanto la misma región.
  `services/sheet_tables.py` abre varias hojas por columnas: la evidencia de relaciones lee solo
  las columnas candidatas a clave y las vistas, primero las claves y después las columnas usadas.
  Las relaciones corren en su propio proceso, sin motor estadístico; las vistas, en el lector.
- **Corrección de encabezado**: relee el libro en el proceso de ingesta, sube el Parquet nuevo de
  esa hoja y elimina el anterior. Cada derivado guarda su `header_row`: si no coincide con
  `header_overrides` no se usa y la hoja se deriva del original.

Los instrumentos conservan su flujo y sus límites. Detalle, mediciones y límites reales
en [el informe](SESION_DATASETS_GRANDES_REPORT.md).

## Formatos de archivo

`services/formats.py` reúne los formatos admitidos por rol, sus tipos MIME y el mensaje de conversión de los
que no se admiten. La migración 013 aplica lo mismo en `project_files` y en el bucket.

- **XLS** (`xls.py`, xlrd): valores guardados, sin fórmulas ni macros, con la misma interfaz que openpyxl. Sigue
  el recorrido de XLSX (hojas, encabezados, roles y relaciones).
- **SAV y DTA** (`statfiles.py`, pyreadstat): lectura por bloques. El Parquet guarda los códigos; el perfil añade
  `label`, `value_labels` y `declared_missing`. Los perdidos declarados (valores, rangos y `.a`–`.z` de Stata)
  cuentan como ausentes en el perfil, la exploración y los análisis, y siguen visibles en «Ver datos». Una columna
  con todos sus valores etiquetados es categórica. `chat_functions.py` muestra las etiquetas en tablas, filtros y
  gráficos.
- **Excel como instrumento** (`instruments.py`, `xlsform.py`): de un XLSForm salen variable, enunciado en todos sus
  idiomas y códigos; se omiten consentimiento, metadatos, ayudas y validaciones, y cada lista de opciones se escribe
  una vez. De otro Excel, el texto de sus hojas en orden. El rol lo decide dónde se adjunta; un XLSForm adjunto como
  dataset se usa también como instrumento en el chat, que lo avisa una vez.
- **Texto para el modelo** (`chat_context.py`): `INSTRUMENT_CHARS` (80 000) se reparte y lo que no usa un instrumento
  corto pasa a los largos. `COLUMNS_CHARS` (16 000) se reparte igual entre las tablas. Lo que no cabe se lee con Python.

## Corregir dataset (Terra con Code Interpreter)

Sección independiente del proyecto (`/projects/{id}/dataset-correction`): no guarda archivos ni
resultados, no tiene migraciones y no aparece en Datos, Resultados ni chats. El original se envía a
OpenAI, con aviso visible.

- **Cliente** (`services/code_interpreter.py`, reutilizable por el chat): contenedor de 1 GB, subida
  directa al contenedor, turno con streaming y `store: false`, código, salidas y archivos. Comparte
  disponibilidad, presupuesto y diagnósticos con `OpenAIProvider`. Un error genérico tras 20 s de
  ejecución se trata como posible falta de memoria (`openai_memory`); un contenedor perdido, como
  `openai_container`.
- **Módulo verificado** (`services/correction_functions.py`): se sube al contenedor y solo depende de
  pandas, numpy y openpyxl. Diagnostica y corrige en un proceso hijo y siempre deja un JSON, también
  si falla. Lo dudoso (miles o decimal, valores extremos) se señala y no se cambia. Si nada indica qué va
  primero en las fechas de una columna, se ofrece sin marcar leerlas como día/mes/año; con pistas opuestas
  solo se avisa. Al corregir, cuenta sobre la tabla final lo que quedó sin aplicar o por revisar. Terra
  lo ejecuta, explica los problemas y propone unir categorías; solo escribe código (`ajustar`) para
  la indicación libre, y el módulo mide qué cambió.
- **Trabajos** (`services/correction.py`): en memoria, uno por usuario y seis por proceso, ligados a
  usuario y proyecto. A los 20 minutos sin actividad se borran el contenedor y los temporales. Un
  reinicio de la API los pierde. Los textos del modelo con cifras se descartan.
- **Verificación** (`services/correction_worker.py`, proceso hijo sin pandas): compara en streaming el
  original y el corregido, celda a celda, con `cambios.json`. Hojas, filas, columnas y cuentas deben
  coincidir y cada cambio debe corresponder a algo elegido; si no, no se entrega.
- **Formatos** (`services/correction_convert.py`): CSV, TSV y XLSX se corrigen en su formato. XLS, JSON, SAV y DTA se
  convierten antes a un XLSX temporal, y así se entregan. SAV y DTA conservan sus códigos, no se tocan sus perdidos
  declarados y se añade la hoja «Etiquetas».
- **Límites**: el XLSX nuevo guarda solo valores (sin fórmulas, formato, gráficos ni celdas con
  error) y puede pesar más que el original. Se rechazan los libros con fórmulas sin resultado guardado.
  Con una indicación libre se comprueba que la lista de cambios es cierta, no que Terra la entendiera.

## Excel multihoja inteligente: relaciones, apilado y unión declarados

**Lectura tolerante (`services/sheet_layout.py`).** `read_table` detecta la fila de
encabezado en las primeras 30 filas (primera fila con ≥2 celdas, ≥60 % texto y una fila de
datos después; si la fila 1 ya es un encabezado válido —único, no vacío, ≤240 caracteres— la
lectura es idéntica a la anterior y `layout.legacy=true`). Nombra encabezados vacíos
(`columna_N`), repetidos (`nombre (2)`) y largos, señala filas de totales y notas al pie y
celdas combinadas (escaneo del XML de la hoja: `read_only` no las expone) sin eliminarlas ni
rellenarlas, y recorta columnas de borde vacías y filas vacías finales solo fuera del modo
heredado. El `layout` de cada hoja se guarda en `sheet_profiles[]` (JSONB existente,
`workbook_profile_version=2`); al seleccionar hoja se congela en `metadata.layout`. Perfilado,
«Ver datos» (`data_preview`), preparación/ejecución (`statistics/preparation`) y relaciones
leen la misma región con ese `layout`. `PUT /files/{id}/sheets/{hoja}/header`
(`header_row` 1–100 o `null`) re-perfila con `header_overrides`; la hoja seleccionada solo
admite el cambio mientras el proyecto no tenga ejecuciones (409 después). Los libros v1 se
amplían de forma efímera (API y subproceso) sin reescribir su selección ni su perfil.

**Roles (`services/sheet_roles.py`).** Cada hoja es `datos`, `auxiliar` (diccionario,
leyenda, instrucciones, notas, resumen, metadatos) o `ilegible`, con motivo en español. Las
auxiliares no se analizan; el proveedor solo recibe su nombre, papel y motivo, nunca su texto
(decisión: el texto libre de celdas puede contener datos; no cambia el aviso de información
compartida). La selección de hoja sigue siendo del usuario.

**Evidencia (`services/workbook_relations.py`).** Operación `relations` del mismo subproceso
acotado del motor (`statistics/worker.py`). Por par de hojas de datos (máx. 10 hojas, 45 pares,
3 claves por par) compara claves candidatas (mismo nombre único en una hoja o nombres de
identificador coherentes): distintos, contención en ambos sentidos, cardinalidad, cobertura y
filas unidas; clave exacta o normalizada (mayúsculas, espacios, ceros a la izquierda). Grupos
apilables: mismas columnas y tipos compatibles. Patrón del libro: `single`, `independent`,
`stackable`, `related`, `paired` o `mixed`. Umbrales en
[STATISTICAL_ENGINE](STATISTICAL_ENGINE.md#libros-multihoja-evidencia-y-vistas). Solo agregados.

**Conversación (`services/workbook_context.py`).** `ensure_structure` calcula la evidencia que
falte (espera ≤20 s el semáforo del motor; si no, `status=pending` y se reintenta en el
siguiente turno) y la guarda en `stage_data.workbook_structure[file_id]` con huella (original,
`header_overrides`, correcciones, versión). Las correcciones del usuario
(`stage_data.workbook_corrections`) llegan desde el panel (acción `workbook_structure`, sin
proveedor) o desde el chat (`text_correction`, solo si son inequívocas) y prevalecen: una
independencia declarada excluye la vista y bloquea (409) planes aceptados que dependían de
ella. `provider_structure` añade a cada libro `workbook_structure` (roles, notas de lectura,
relaciones, grupos, omisiones, `candidate_views` con columnas, filas estimadas, medidas
repetidas y `default_handling`) en el contexto común de Terra y Gemini (`SYSTEM`).

**Planes con fuente declarada.** `Plan.data_source` (opcional, excluido si es `None`: los
volcados históricos no cambian; `joins` sigue rechazado y se descarta si el plan usa una vista) declara `stacked`, `joined` o
`paired`, hojas, claves, tipo de unión, cardinalidad, `key_match` y evidencia. Las variables
referencian la vista como `(file_id, "[vista] …", columna)`; el servidor fija la fuente desde
`candidate_views` (`bind_data_sources`) y la revalida al generar, aceptar y ejecutar
(`validate_data_source`, `check_corrections`). Para no tocar el motor ni los validadores, cada
hoja distinta de la seleccionada y cada vista se **virtualiza** (`services/table_views.py`)
como un archivo con id UUID5 y esa tabla como `selected_sheet`; las salidas se devuelven con
el id real. Sin hoja principal elegida no hay planes (contrato previo). La vista se
materializa en el proceso lector con índice hash, solo con las columnas usadas (más la clave),
tras validar: hash del original, hojas y columnas presentes, N:M, duplicados incompatibles con
la cardinalidad declarada, representación de clave, cobertura ≥50 %, ≤400 000 celdas y
≤`MAX_ROWS` filas. La traza (hojas, clave, tipo de unión, filas por hoja, emparejadas, fuera
del análisis) se guarda en `result.files[].view` y en la preparación.

**Resultados.** `analysis_context.result_files` añade la traza agregada y una descripción al
contexto de consultas y narración; `assess_narration` exige mencionar la unión en la primera
parte (`narration_source`) y no contradecir sus conteos; si el modelo no la menciona tras la
corrección, se antepone la frase determinista de la traza (`repaired: source_note`). El
informe exportado incluye «Fuente de datos». Frontend: `WorkbookStructurePanel` (roles,
lectura y fila de encabezado, relaciones con confianza, «Estas hojas no se relacionan»,
«Unir por esta columna», estados de carga/fallo), frase de fuente en `ProposalCard` y traza
en `Traceability`. Sin migraciones. Informe: [SESION_EXCEL_MULTIHOJA_REPORT](SESION_EXCEL_MULTIHOJA_REPORT.md).

## Resultados narrados en el chat

`services/result_narration.py` redacta la explicación de una ejecución terminada sin tocar el
motor ni el contrato de `analysis_runs.result`. `marker_catalog` numera de forma global y
determinista las tablas (`tabla:N`) y los gráficos (`grafico:N`) y guarda leyenda y texto
alternativo descriptivo. `plan_parts` agrupa componentes consecutivos en partes de como mucho
8 gráficos, 3 componentes y 14 000 caracteres de contexto. Cada `POST
/projects/{p}/analysis-runs/{run}/narration` genera la siguiente parte pendiente con el
proveedor de la conversación (Terra o Gemini, mismas instrucciones en `SYSTEM`), usando el
contexto agregado de `analysis_context.component_context` (mismos límites y `safe_aggregate`
que las consultas de resultados). `assess_narration` reutiliza `validate_explanation` y los
validadores numéricos y añade las categorías `narration_marker`, `narration_coverage` y
`narration_content` (también prosa insuficiente), `narration_closing`, `narration_duplicate`
y `narration_inline`. El contexto de la
narración redondea las cifras (`tidy_numbers`) sin tocar el resultado. Tras una corrección
fallida solo se reparan de forma determinista los marcadores ausentes o repetidos, las
notas de componentes fallidos y una pregunta de cierre fija; cualquier otro incumplimiento
responde 502 con `X-Statia-Error: narration_validation`. Cada parte se guarda en
`messages.metadata.narration` del evento de la ejecución mediante un PATCH condicional
(`metadata->narration=is.null` o `parts_done=eq.N`) con el JWT del usuario: RLS
`messages_owner`, sin migración ni credenciales administrativas. Una carrera perdida relee y
devuelve lo guardado; `app.state.narrating` evita dos redacciones simultáneas de la misma
ejecución en el proceso. El frontend (`NarratedResult`, `NarrationMarkdown`, `ResultParts`)
pinta la prosa con el Markdown seguro existente y sustituye cada marcador por
`StatisticalTable` o `PrivateChart`; sin `dangerouslySetInnerHTML`. La comprensión de
archivos registra `stage_data.understood_files` (`id:hoja`) para no volver a ofrecerla si los
archivos no cambiaron. Detalle en [el informe](SESION_RESULTADOS_NARRADOS_REPORT.md).

## Descripción inicial del dataset y respuestas conversacionales

En modo `understanding`, `conversation.process_turn` añade a cada dataset del contexto
un `overview` determinista (`services/dataset_overview.py`): tamaño, tipos en lenguaje
llano, rangos, media, mediana, cuartiles, asimetría, posibles atípicos, ausencias,
duplicados, constantes, posibles identificadores y niveles frecuentes. Reorganiza el
perfil ya calculado, pasa por `safe_aggregate`, se acota a 14 000 caracteres y nunca
incluye filas ni valores de identificadores o columnas sensibles.
`analysis_context.validate_overview_claims` exige que las cifras de la descripción
procedan de ese resumen. El esquema de respuesta ya no tiene `warnings`;
`reply_contract.tidy_questions` elimina preguntas repetidas y, fuera de las propuestas,
deja como mucho una pregunta al final de la prosa. Los fallos de evidencia informan su
categoría (`planning_errors.response_failure_detail`) sin incluir datos. Las cifras de
gráficos (`counts`, `edges`, `groups`, `shape`) y los porcentajes que definen cuartiles
se aceptan al explicar varias figuras. El motor estadístico no cambia.

## Interpretación de gráficos, tipificación y Terra predeterminado

`statistics/chart_shape.py` calcula en el proceso Python un descriptor agregado de cada
gráfico, guardado en `chart_details`. `analysis_context.saved_results_context` envía
siempre el inventario de gráficos con ese descriptor. `profiling.py` registra
`type_evidence` y `unit_structure`; `methodology.py` y `statistics/automatic.py`
impiden convertir medidas en grupos sin decisión explícita. `providers.DEFAULT_PROVIDER`
fija Terra para conversaciones nuevas; el esquema SQL no cambia. Detalle en
[el informe de la sesión](SESION_INTERPRETACION_REPORT.md).

## Estabilización documental y presentación — Sesión 09

La extracción privada PDF/DOCX conserva sus límites, fragmentos y metadatos
originales. `instrument_context` construye un índice léxico temporal por consulta:
normaliza Unicode, acentos y separadores de presentación de referencias
alfanuméricas, sin quitar ceros ni aproximar números. Prioriza códigos y documentos,
reserva fragmentos contiguos para alternativas/celdas y comparte como máximo diez
fragmentos y 12 000 caracteres. Las citas conservan el texto; las ubicaciones DOCX
se presentan como cuerpo, encabezados, pies o notas, manteniendo la metadata interna.
No hay embeddings, búsquedas remotas, OCR, nuevas tablas ni modificación de originales.

Se distinguen autorización ausente, extracción sin texto y búsqueda sin coincidencias;
las tres rutas se resuelven localmente sin invocar al proveedor y registran el estado
de recuperación. Las consultas explícitas de códigos pueden realizarse antes de
adjuntar datasets. La consulta documental/metodológica puede titular un chat todavía
sin nombre mediante el mensaje auténtico, sin inventar finalidad estadística ni
sobrescribir títulos manuales o conversaciones históricas en lote.

`InstrumentAccess` presenta la elección contextual y su modificación junto al
compositor. La elección vive en memoria por proyecto/conversación/proveedor; salir
del asistente o recargar exige volver a autorizar. Añadir un instrumento o cambiar
de proveedor exige una nueva elección. Las cargas mixtas esperan esta decisión;
cada turno envía su bandera explícita, validada por el backend. Un reintento conserva
su payload original; primero se descarta ese reintento para cambiar opciones. No se
reenvían mensajes automáticamente al autorizar. Los estados de lectura proceden de
metadata del servidor y no acreditan que un proveedor haya leído el documento completo.

La identidad visual usa tokens CSS índigo/lavanda/perla compartidos por todas las
pantallas. `AnalysisResultCard` conserva tablas y PNG históricos: cambia la contención,
etiquetas de presentación y ampliación del mismo recurso privado, nunca sus cálculos.
La entrada `frontend/visual/index.html` sirve exclusivamente para revisión local con
componentes reales y servicios sintéticos, sin acceso de red y fuera del build público.
Evidencia y límites: [SESSION9_REPORT](SESSION9_REPORT.md).

El [frontend multiproveedor de Sesión 5B](MULTIPROVIDER_FRONTEND.md) obtiene el catálogo
desde `services/chat`, confirma el cambio y envía `expected_provider`. La selección
local solo se confirma mediante respuestas del servidor; 409 recarga el detalle y un
estado incierto bloquea operaciones hasta recuperarlo. La procedencia de cada mensaje
se lee de su propia metadata, sin atribuirla al proveedor actual. Creación rápida y
nuevas finalidades conservan Gemini; muestras/PDF mantienen sus decisiones existentes.

La [integración multiproveedor de Sesión 5A](MULTIPROVIDER_BACKEND.md) añade
`OpenAIProvider` (Responses API, Terra fijo, experimental y deshabilitado por defecto).
`provider_runtime` conserva el protocolo, cuotas locales y métricas por turno;
`providers` selecciona explícitamente el cliente y exige la protección SQL 008 para
Terra. `plan_capabilities` bloquea productos descriptivos sin cobertura o alcance verificable
en generación, aceptación, preparación y ejecución. Gemini conserva su configuración y el valor predeterminado.
La migración aditiva 007 persiste selección por conversación e instantánea por solicitud,
con RPC invoker y eventos bajo RLS. La corrección aditiva 008 separa adquisición legacy
y multiproveedor y protege finalización/procedencia ante rollback; ver [secuencia manual](PR07_SAFE_ROLLOUT.md). Los contratos, validadores compartidos y motor Python
siguen siendo la barrera de planificación/ejecución; ningún fallo cambia de proveedor.

La [ejecución integral por componentes](INTEGRAL_EXECUTION.md) amplía JSONB/contratos existentes y añade la migración 005 para asociar propuestas nuevas a mensajes de la misma conversación. Las ejecuciones parciales y sus continuaciones conservan runs y artefactos inmutables.

La corrección de UX de Sesión 03 incorpora preparación determinista y aclaraciones en el mismo chat. `execution_preparation.py` orquesta la relectura privada compartida con ejecución; `statistics/automatic.py` comprueba originales y catálogo en el proceso acotado existente. `methods.py` reconoce conservadoramente nombres/códigos de planes v1 y preserva alternativas ambiguas. No hay otro motor ni ejecución de código generado.

Las acciones aditivas `prepare_execution`, `clarify_execution` y `cancel_execution` pasan por `begin_chat_turn`/`finish_chat_turn`. `stage_data.execution_preparation` conserva propuesta, respuestas por pregunta con hash y evaluación; cada respuesta del asistente conserva la evaluación en metadata. No se cambia la finalidad, la etapa ni el plan aceptado. El UUID/payload del turno protege mensajes y concurrencia con ejecuciones. No se requiere una migración adicional.

`ExecutionPreparation` v1 diferencia READY, NEEDS_CLARIFICATION, BLOCKED_UNCERTAINTY y UNSUPPORTED. Las aclaraciones tienen estados pending/answered/unknown; una respuesta desconocida se conserva fuera de preguntas activas. `review_execution` reabre explícitamente una respuesta, y `cancel_execution` deja la preparación pausada sin borrar decisiones. La lectura adapta estados anteriores sin cambiar ids/huellas. `request_descriptive` genera y valida otra propuesta en el mismo chat: mantiene el alcance mediante `Plan.filters` opcional, requiere aceptación y conserva el original; si falla Gemini, informa el fallo sin propuesta simulada. No hay migración nueva.

La especificación conserva `decisions_confirmed=false`; la acción final del usuario lo confirma. El request de ejecución añade opcionalmente `preparation_fingerprint`; el servidor contrasta UUID, propuesta, estado, huella y especificación, y el hijo revalida los originales antes de calcular. El UUID automático es estable para propuesta/huella y evita duplicados tras reabrir/repreparar. Los clientes avanzados anteriores siguen usando ExecutionSpec v1 y se someten a las comprobaciones comunes. Detalles en [EXECUTION_UX](EXECUTION_UX.md).

El navegador conserva Supabase JS para Auth y CRUD de proyectos. `AuthProvider` recupera y renueva la sesión; guards esperan la inicialización y las rutas privadas se remontan al cambiar de usuario. El chat se carga bajo demanda dentro del workspace existente. Presentación en `components`/`pages`, consultas en `services`, clientes en `lib`, contratos en `types`.

`lib/api.ts` adjunta el JWT a FastAPI, renueva una vez ante 401 y permite recuperar acceso si vence la sesión. `core/auth.py` consulta `/auth/v1/user`, sin confiar en una identidad proporcionada por el cliente. REST/Storage usan ese mismo JWT y la clave publicable. No hay `service_role` ni CRUD duplicado de proyectos.

## Persistencia y seguridad

La migración `202611150002_chat.sql` añade `conversations`, `messages`, `project_files`, `conversation_files`, `analysis_proposals` y `chat_requests`. RLS protege las cuatro operaciones por propietario del proyecto; claves compuestas impiden asociar archivos entre proyectos, incluso del mismo usuario. Triggers impiden mover registros entre padres. Los mensajes tienen posición monotónica e historial paginado de 100 en 100.

El bucket privado `project-files` usa `usuario/proyecto/uuid/nombre_seguro`, sin sobrescribir originales. Subir/registrar tienen compensación ante fallos; reutilizar solo crea relaciones. Eliminar chats conserva los datasets e instrumentos, pero antes vacía en `analysis-results` la carpeta de la conversación y la de cada `analysis_runs` que la cascada eliminará; si queda algún objeto, la conversación se conserva. Eliminar un proyecto vacía antes su carpeta `usuario/proyecto` en `project-files` y `analysis-results` mediante `DELETE /projects/{project_id}/files`, con el JWT del usuario; después el navegador borra la fila y la cascada elimina los metadatos. El orden es obligatorio porque las políticas de lectura de Storage exigen que el proyecto exista. La API vuelve a listar para confirmar el borrado: si queda algún objeto, o hay un turno o una ingesta en curso, la fila se conserva y la acción puede repetirse.

Los RPC son `security invoker` y respetan RLS. `create_conversation` guarda bienvenida/etapa inicial. `begin_chat_turn` guarda el mensaje y adquiere una concesión de 180 s: UUID y payload deben coincidir al reintentar. `finish_chat_turn` guarda respuesta, propuestas, asociaciones y etapa atómicamente; `fail_chat_turn` conserva el mensaje y libera el turno. Una caída permite recuperar la concesión vencida. `decide_proposal` registra decisión y evento en una transacción.

## Conversación, perfilado y proveedor

Etapas: `reuse → instrument → upload_instrument → upload_dataset → understanding → clarification → goal → proposal → ready`. Sin instrumento se pasa a datasets; reutilización con datasets pasa a comprensión. Rechazo vuelve a finalidad, o conserva `ready` si hay otro plan aceptado. Bienvenida e incorporación son lógica explícita. Gemini solo sugiere etapas; el servidor controla transiciones y nunca acepta planes por decisión del modelo.

Tesis requiere aclaraciones metodológicas; general permite explorar sin conocimientos previos. Finalidad y resumen de entendimiento persisten además del historial. `current_context` relee el documento confirmado de tesis antes de contextualizar Gemini y `build_context` añade su revisión y fecha; general recibe null. La migración aditiva 006 protege `research_contexts` con RLS y un RPC invoker con revisión esperada. Editar/importar requiere revisar y confirmar; el chat no tiene una operación de escritura de Contexto. Los mensajes nuevos registran la revisión usada sin modificar snapshots históricos. Ver [THESIS_CONTEXT](THESIS_CONTEXT.md). Un cambio de finalidad queda pendiente en `stage_data.goal_change`; solo la acción del usuario crea otro chat, conservando el anterior y ofreciendo reutilización. Renombrar manualmente desactiva títulos automáticos.

`profiling.py` lee CSV/JSON/XLSX/PDF sin modificar ni combinar originales. Limita bytes, filas, columnas, celdas, hojas, páginas y expansión; un perfilado por proceso. XLSX comprueba ZIP y usa lectura incremental. pypdf limita streams y decodificación; sin texto conserva el PDF y comunica que no hay OCR. El libro se comprende globalmente antes de elegir una hoja para planes; esa elección queda congelada para no alterar referencias históricas.

El perfil calcula tipos físicos, tipos estadísticos tentativos, faltantes, duplicados, cardinalidades, distribuciones, min/max/media y pequeñas muestras. El significado es una hipótesis: un número puede ser identificador o escala.

El perfil v2 distingue `source_representation`, `inferred_type` y `statistical_type`. Vacíos/nulos reales se cuentan en `missing_confirmed`; marcadores con evidencia numérica en `missing_inferred`; en texto se conservan como `ambiguous_missing` salvo decisión explícita por columna. `missing` suma las dos primeras categorías, no las ambiguas. Se documentan marcadores y advertencias; los años son temporales, los IDs no son medidas y las mezclas inválidas no se convierten ni descartan. Los originales y perfiles anteriores no se reescriben retroactivamente.

`GeminiProvider` implementa `Provider` con `google-genai`, modelo configurable, timeout por intento, un reintento transitorio con jitter de 1–2 s y máximo una corrección semántica. Cada generación completa tiene un presupuesto de 65 s, incluyendo cliente, espera y reintento; ambas generaciones consumen como máximo 130 s dentro del turno de 150 s. El SDK mantiene `attempts=1` para evitar multiplicar llamadas. No se repiten timeouts ni errores de red con resultado remoto incierto. `gemini_schema.reply_schema()` define un contrato de transporte con objetos, listas, tipos básicos y enums; no exporta `AssistantReply.model_json_schema()`. Excluye `additionalProperties`, defaults, referencias y límites internos para evitar incompatibilidades del subconjunto Schema del proveedor. `AssistantReply` y `Plan` siguen validando íntegramente el JSON recibido antes de la validación semántica y persistencia. No hay ramas específicas por modelo. La [auditoría HTTP 503](GEMINI_503_AUDIT.md) documenta las pruebas reales, sus límites y el diagnóstico sintético A–F.

Contexto limitado por caracteres, sin archivos completos. Muestras/extractos PDF se habilitan en el compositor; se omiten valores de identificadores detectados y redactan patrones sensibles. La detección es parcial: el usuario debe revisar qué comparte. PDF y mensajes son datos no confiables, sin herramientas de ejecución. Los errores incluyen `X-Statia-Error` (`gemini_schema`, `gemini_model`, `gemini_quota`, `gemini_permissions`, `gemini_credentials`, `gemini_timeout`, `gemini_connectivity`, etc.) y, si hubo respuesta HTTP, `X-Gemini-Status`. Se clasifica el detalle del proveedor sin devolverlo ni registrarlo: logs solo con categoría interna y código HTTP. Un 400 no se reintenta ni se atribuye automáticamente a complejidad.

`AssistantReply` representa texto, preguntas, finalidad/título, variables, advertencias, cambio de finalidad y propuestas. `Plan` versión 1 contiene variables `{file_id,sheet,column,role}`, procedimiento, método, justificación, requisitos, limitaciones, productos esperados y relaciones declaradas. Se validan archivos asociados, hojas y columnas exactas; se rechazan identificadores como resultados, comparaciones incompletas, correlaciones inviables y relaciones incompatibles/no confirmadas. Se revalida al aceptar. La Sesión 03 revalida el contrato almacenado y relee originales en un proceso acotado antes de calcular; la aceptación sigue sin ejecutar. El motor nunca confía únicamente en estos perfiles: el propietario puede modificar sus filas directamente bajo RLS.

## API

Los campos opcionales aditivos `Plan.components` y `Plan.comparison` permiten reconstruir decisiones en Sesión 03 sin otra tabla ni migración. El integral declara procedimientos y variables; Welch registra grupos, filtros/estratos, diseño, observaciones válidas/ausentes, independencia, atípicos, normalidad, varianzas, efecto/estandarizador e intervalos previstos, propósito y multiplicidad justificada. Se validan antes de proponer y aceptar. Los planes antiguos siguen legibles y una aceptación repetida no los reinterpreta. `clarification_required` distingue impedimentos reales de preguntas opcionales; se conservan las restricciones metodológicas.

La procedencia de mensajes se reconstruye mediante `metadata.request_id` y payloads existentes de `chat_requests`: acciones como `files_ready` se envían con `kind=action`, sin convertirse en finalidad. `goal_evidence` contiene solicitudes estadísticas reales. `stage_data` guarda la pregunta de actualización tras reutilización y la decisión de alcance por especie; respuestas inequívocas se resuelven sin Gemini. Se usan nombres legibles en prosa y IDs solo en referencias estructuradas. La corrección semántica acotada devuelve al modelo la respuesta anterior, dentro del límite de contexto, para que pueda corregirla en vez de regenerar a ciegas.

OpenAPI en `/docs`. Rutas privadas bajo `/projects/{project_id}` con Bearer:

| Método y ruta | Función |
| --- | --- |
| DELETE `files` | Vaciar los archivos privados antes de eliminar el proyecto |
| GET / POST `conversations` | Listar / crear; `source_conversation_id` opcional para nueva finalidad confirmada |
| GET / PATCH / DELETE `conversations/{id}` | Detalle / renombrar / eliminar |
| GET `conversations/{id}/messages?before={position}` | Historial anterior |
| POST `conversations/{id}/turns` | Texto/acción con `request_id` UUID idempotente |
| POST `conversations/{id}/files` | Multipart `file` y `file_role` |
| GET `files` | Catálogo ligero para reutilización |
| PUT `files/{id}/sheet` | Elegir hoja mediante `{title: nombre_hoja}` |
| GET `files/{id}/profile` / `download` | Perfil / descarga privada |
| PATCH `conversations/{id}/proposals/{proposal_id}` | Aceptar/rechazar sin ejecutar |
| GET `notebooks`, `notebooks/{conversación}` y `…/download` | Código ejecutado por el chat y su notebook `.ipynb` |

Acciones: `message`, `reuse` (`file_ids` opcionales), `new_files`, `instrument_yes`, `instrument_no`, `instruments_done`, `files_ready`, `keep_goal`. Una carga múltiple solicita una comprensión al terminar; se espera si faltan elegir hojas. HTTP: 401 sesión, 403 permisos del usuario, 404 recurso ajeno/inexistente, 409 conflicto/ocupado, 413 límites, 422 formato/acción, 429 cuota, 502 proveedor/persistencia, 503 configuración o servicio Gemini no disponible, 504 timeout local o del proveedor. Credenciales/permisos del proveedor usan 502 con diagnóstico propio para no confundirlos con la sesión Supabase.

La API redirige HTTP a HTTPS y envía HSTS cuando `X-Forwarded-Proto` lo indica (middleware `HttpsOnly`, el más externo, también sobre CORS). Sin Redis, colas ni arquitectura multiagente. Sesión 04 prepara Render con Python 3.12/un worker, Vercel con fallback SPA y validación de configuración pública, y CORS exacto. Los despliegues y redirects Auth los configura manualmente el usuario: [DEPLOYMENT](DEPLOYMENT.md). No se modificaron cuentas remotas.

## Ajustes finales del asistente

El workspace del asistente ocupa `100dvh` con columnas flexibles, historial plegable y transcripción con scroll propio; el compositor permanece dentro del panel. `ConversationHistory`, `ChatComposer` y `useChatScroll` concentran presentación, teclado/IME y seguimiento/paginación. Conservan servicios, UUID de reintento y bloqueo de mutaciones existentes.

`titles.py` deriva títulos breves de la finalidad auténtica cuando falta la sugerencia; el fallback permanece provisional hasta elegir un plan. `202611150003_chat_titles.sql` actualiza ese título dentro de `decide_proposal`, respetando el bloqueo, la idempotencia y `title_manual`.

La independencia se conserva como supuesto pendiente salvo evidencia metodológica suficiente informada por el usuario; filas distintas no la garantizan. La detección de evidencia es conservadora, no una verificación empírica del diseño. Los objetivos nuevos incluyen nombres de columnas junto a etiquetas legibles para auditar referencias y componentes al proponer y aceptar. Esa comprobación no interpreta exhaustivamente toda prosa libre. La g de Hedges con SD combinada exige ν_H=n1+n2−2 en su corrección, separado de Welch–Satterthwaite. El contrato de transporte Gemini, el perfilado y los planes ya aceptados se conservan.

## Validación de alternativas heterogéneas

`validate_reply` conserva la validación estricta por defecto y se reutiliza al aceptar. Se separan las referencias/afirmaciones de la respuesta, la viabilidad de cada `Plan` y la cobertura de las recomendaciones. Una descripción sin propuestas no tiene cuota de planes; una aclaración imprescindible puede devolverse sin propuestas. Códigos numéricos ambiguos no se convierten en medidas continuas por su representación física.

`assess_reply` reúne incumplimientos por alternativa y todas las columnas explícitas omitidas de su objetivo/método. Hay una sola corrección semántica. `requested_scope.py` deriva compromisos de productos de los mensajes del usuario y los guarda en `stage_data.requested_scope` JSONB v1; no los deriva del proveedor. Si el alcance es ambiguo, histórico truncado o incompleto tras la corrección, se pide una decisión sin propuestas listas para aceptar. Si la segunda respuesta conserva alternativas independientes válidas y no tiene un impedimento global, `retain_valid_plans` revalida ese subconjunto con aviso de respuesta parcial y conserva preguntas; nunca elimina una aclaración esencial para rescatar planes. Una finalidad con varios productos exige cubrirlos juntos, también en `reply_result()` y aceptación nueva. No mezcla planes de distintos intentos ni inventa alternativas. La cuota de cobertura no se presenta como cumplida. Errores de contrato o proveedor conservan el reintento idempotente. Plan v1 y el transporte de los proveedores no cambian; no hay migración SQL nueva. Ver [informe focalizado P1](PR07_P1_REPORT.md).

`statistics/catalog.py` declara productos estructurados junto a sus métodos reales. `plan_capabilities.py` contrasta descriptivos por columna/agrupación e inferenciales por método, familia, variables y opciones de ejecución. Una salida `Componente N: producto` solo puede cubrirla ese componente. Productos comunes a métodos alternativos no eligen el método; IC y opciones pendientes no se acreditan por esa vía. La preparación verifica cada componente localmente y el conjunto antes de informar todo listo; ejecución conserva la revisión completa. Ninguna de estas validaciones modifica fórmulas ni amplía el catálogo de cálculos.

`PlanningError` aporta categorías internas en el punto de validación. Logs: solo intento, índice y categoría permitida; nunca mensajes de excepción, nombres de archivo/columna, prompts, respuestas, credenciales ni registros. `metadata.planning_validation` guarda el diagnóstico seguro de los intentos completados; un fallo terminal incluye `X-Statia-Error: planning_validation` y categorías en `X-Statia-Validation`. La g combinada se valida conjuntamente en definición/corrección: exige una asignación explícita de los gl de J a n1+n2−2 y rechaza usar los de Welch; encontrar el denominador de la SD combinada no basta.


## Motor y resultados (Sesión 03)

`models/analysis.py` define ExecutionSpec y AnalysisResult v1 separados de Plan v1. `statistics/catalog.py` declara el catálogo y `procedures.py` despacha exclusivamente funciones registradas. `preparation.py` reutiliza el perfilado, respeta hojas y aplica decisiones por archivo/columna, filtros y estratos aceptados; no usa overrides globales para ejecución. Tipos físicos y significado estadístico siguen separados. Los descriptivos de archivos múltiples se ejecutan de forma independiente; no hay joins.

`api/analysis.py` autentica con el mismo JWT; `services/analysis.py` coordina relectura, cálculo y persistencia. `analysis_worker.py` ejecuta un hijo Python por API, con control real de tiempo/RSS y terminación del árbol de procesos (incluido el lanzador de venv en Windows). Perfilado y ejecución comparten semáforo. No hay workers adicionales, colas ni promesas de continuidad tras una caída HTTP; reiniciar un intento fallido vuelve a calcular.

La migración `202611150004_analysis_results.sql` añade `analysis_runs` y `analysis_artifacts`, FK compuestas, índices, RLS, RPC invoker y bucket privado `analysis-results`. `begin_analysis_run` bloquea la conversación, verifica el plan aceptado y su snapshot, compara UUID/payload y concede un token por intento. Conversación y ejecución se bloquean en ese orden también al finalizar. Un índice impide dos ejecuciones activas por conversación. Los turnos de chat respetan la concesión del cálculo. A los 180 s un inicio o consulta recupera la ejecución interrumpida como fallida.

Los recursos se suben a `usuario/proyecto/ejecucion/token_intento/ruta_generada`. `finish_analysis_run` comprueba la existencia de los objetos, inserta metadatos, cambia estado y crea un evento de chat en una transacción. Antes no se presenta como completada. Un fallo conocido compensa objetos; si se pierde la respuesta de commit se consulta el estado antes de borrar. Ante estado remoto incierto se conservan objetos para evitar destruir una finalización válida. El mantenimiento debe eliminar huérfanos de intentos y proyectos borrados; no hay un servicio automático de recolección.

Resultados tienen estados completed/partial/failed por ejecución y componente. Guardan especificación, plan original, hashes de originales, dependencias, exclusiones, medidas, tablas, supuestos y rutas de gráficos. Los JSON no contienen NaN/Infinity; una medida no finita se registra como null con advertencia y estado parcial. REST/Storage siguen con JWT y clave publicable, sin credenciales administrativas. RLS protege aislamiento, no acredita la veracidad de JSON que el propio dueño altere mediante acceso directo; los contratos se revalidan al ejecutar y antes de contextualizar Gemini.

`ExecutionReview` exige selección explícita del método; nunca interpreta palabras del método libre. Tipos, orden ordinal, marcadores, independencia/pareamiento, igualdad para clásicos y multiplicidad se revisan antes del envío. El UUID y decisiones pendientes se conservan en sessionStorage por proyecto/conversación/propuesta, sin archivos ni tokens adicionales; al reabrir se exige confirmar otra vez. Cambiar decisiones genera otra solicitud. `AnalysisResultCard` permite tablas, gráficos privados como blobs revocables y descargas; `AnalysisResults` pagina 50 registros y agrupa por conversación. No se altera el compositor ni el historial.

`analysis_context.py` aporta hasta tres ejecuciones recientes con agregados pertinentes, conteos de omisiones y límites de contexto. No envía originales ni tablas de frecuencias completas. Gemini puede explicar resultados guardados y proponer otras ejecuciones, pero nunca calcular ni sobrescribir medidas. Las afirmaciones inferenciales explícitas con símbolos se contrastan con cifras guardadas y redondeo; este control no es un verificador semántico exhaustivo de toda prosa. El texto se mantiene separado de las tablas canónicas. Sin Gemini, la interpretación determinista, persistencia y descargas siguen funcionando. Las preguntas sobre resultados conservan la finalidad y la etapa cuando no proponen otra investigación.

Fórmulas, contratos de API, métodos y límites: [motor estadístico](STATISTICAL_ENGINE.md).


## Correcciones locales de Sesión 6

`requested_scope` reconoce solicitudes habituales y separa exclusiones; las
restricciones comprobables se revalidan al proponer, aceptar, preparar y ejecutar.
Una exclusión de post hoc se conserva como producto restrictivo del plan. ANOVA
Welch global conserva `comparison=null` y todas las categorías observadas; el
contrato `comparison` sigue describiendo comparaciones de dos grupos.

`variable_types.py` reconoce una confirmación explícita por columna inequívoca en
el chat y añade `Plan.type_confirmations` (opcional, backend). La validación aplica
una vista temporal del perfil, sin reescribirlo; la preparación relee el original,
conserva el tipo confirmado y la ejecución rechaza decisiones incompatibles. No
se permite convertir identificadores o fechas en medidas por esta vía. Los planes
anteriores conservan su contrato y decisiones predeterminadas.

Datos consulta el catálogo privado, carga perfiles bajo demanda y descarga por los
servicios de chat existentes. Las nuevas subidas guardan `metadata.content_sha256`;
una carga idéntica del mismo proyecto, rol y formato reutiliza su ID y vínculo. Un
lock serializa cargas en un proceso. No hay unicidad atómica entre procesos ni
compactación de históricos. XLSX con perfil congelado puede crear otra referencia
para seleccionar una hoja diferente. No se incorporan migraciones.

Chat usa react-markdown y remark-gfm sin HTML, con enlaces permitidos y tablas con
scroll propio. Los resultados nuevos pueden añadir `Assumption.origin`; distingue
la declaración del investigador de una comprobación automática. La lectura de
resultados previos no cambia sus cifras ni su procedencia almacenada.

La cuota conserva el código público de error; solo el límite por minuto expone un
Retry-After calculado. Cada proveedor tiene su presupuesto por proceso. No hay
reintentos pagados adicionales ni cambios de cuotas. Ver [informe local](SESSION6_REPORT.md).


## Corrección final de Sesión 6B

La cobertura de resúmenes agrupados reconoce los productos que las comparaciones
registradas ya calculan, para su resultado y agrupador exactos. No acredita globales,
frecuencias ni variables de otros componentes. El alcance diferencia «p global» del
alcance descriptivo; conserva Welch cuando se pide inequívocamente y reconoce sus gl.
Una corrección fallida del proveedor conserva alcance/exclusiones sin pedir redefinir
una solicitud clara. Solo se reconstruyen cachés antiguas si toda su evidencia de
usuario está en el historial completo disponible; no se recortan historiales truncados.

`GET /projects/{project_id}/files/{file_id}/rows?offset=0&limit=50` autentica, comprueba
propiedad/proyecto y usa REST/Storage con JWT y clave publicable. Contrato `FileRows`.
`data_preview.py` lee el original acotado y devuelve hasta 100 filas por solicitud;
el navegador pide 50, únicamente al abrir «Ver datos» o cambiar de página. Relee el
objeto original por página; no hay índice persistente, caché nueva ni migración.
CSV conserva texto, espacios, ceros y marcadores; JSON conserva números sin pérdida
de precisión; XLSX utiliza la hoja seleccionada, el valor guardado de las
fórmulas (sin calcularlas; `unsaved_formulas` señala las que no lo tienen) y fechas ISO.
No modifica archivos ni perfiles y no envía registros a IA. PDF sigue en metadatos.

`interpretation_guards.py` cubre patrones observados de asimetría no acreditada,
procedencia inventada y guardado ambiguo en Contexto. Usa la misma corrección
semántica acotada existente, no nuevos reintentos. No es un verificador científico
exhaustivo de prosa. Los UUID de ejecución validados se distinguen de IDs de archivo;
la presentación de un marcador legado no reescribe su mensaje histórico.

El hotfix final muestra la selección pendiente de Excel directamente en el chat;
conserva el único disparo existente de comprensión tras carga/selección.
`descriptive_feasibility.py` anticipa en `validate_plan` los bloqueos descriptivos
conocidos del perfil, tanto al generar como al aceptar. La cardinalidad de subconjuntos
filtrados sigue validándose con datos reales durante preparación. No cambia el motor
ni los planes históricos. Ver [validación y límites](HOTFIX_FINAL_REPORT.md).

## Excel multihoja (Sesión 07)

`workbook.py` abre cada subida una vez con `read_only=True`, procesa hojas
secuencialmente y conserva `workbook_profile_version=1` / `sheet_profiles` en
JSONB existente. Cada entrada registra hoja, estado, advertencias y un perfil
v2 independiente si es examinable. No exige esquemas comunes. Una hoja vacía,
sin encabezados tabulares o fuera de límites no inventa conteos ni impide
examinar otras dentro del presupuesto. Conserva 30 hojas, límites configurados
de bytes/expansión/filas/columnas/celdas y añade un máximo agregado de
`min(400000, MAX_ROWS * MAX_COLUMNS)` celdas de registros por inspección global.
La revalidación de una hoja explícita solo perfila esa hoja.

La comprensión envía `workbook_sheets` al proveedor compartido por Gemini y
Terra: estructura, tipos tentativos, ausencias y avisos, sin muestras ni valores
de otras hojas. Si el contexto no alcanza, conserva todas las hojas y conteos,
reduce detalles de columnas y declara `columns_omitted`; la hoja ejecutable no
se recorta. Si aún no cabe, responde 413. No presupone relaciones ni combina
hojas. Generar/aceptar/ejecutar mantiene la validación de `selected_sheet`.

`GET files/{id}/rows?sheet=...` y `GET files/{id}/profile?sheet=...` son consultas
privadas sin mutaciones. Sin parámetro mantienen la hoja histórica. Datos
conserva una selección local por archivo, reutiliza perfiles disponibles y
remonta la tabla al cambiar de hoja para reiniciar paginación y descartar
respuestas tardías. El original sigue descargándose íntegro. `PUT .../sheet`
conserva el rechazo 409 una vez fijado el perfil y revalida ese estado dentro
del semáforo antes de escribir (un worker por proceso, como en SETUP).

Los libros antiguos se amplían de forma efímera al consultar perfiles o
comprender archivos, en el mismo proceso hijo de la ingesta; no se persisten ni reemplazan su perfil, selección, hashes
u otros metadatos históricos. El navegador reutiliza esa respuesta durante la
vista; una nueva consulta de un libro antiguo puede requerir otra lectura. La
interpretación de resultados históricos no exige volver a descargar el libro.
No hay nueva tabla, migración, caché global de originales ni credenciales nuevas.

El catálogo de productos reconoce N válido, media, mediana, DE muestral, mínimo
y máximo y comprueba que exista cobertura cuantitativa descriptiva global. No
convierte N/media/DE por grupo en una solicitud global adicional. La caché de
alcance usa recognizer_version=3 y solo se reconstruye con evidencia completa
del usuario. Se conserva el límite de solicitudes y la única corrección existente;
no se cambian fórmulas ni el motor. Ver [informe de validación](SESSION7_REPORT.md).


## Instrumentos y estabilidad de tesis (Sesión 08)

`instruments.py` unifica PDF/pypdf y Word DOCX/ZIP+defusedxml. Valida bytes,
contenedor OPC, partes principales, namespaces, CRC, entradas, expansión y
compresión. Rechaza DTD/entidades incluso en XML UTF-16, macros, objetos activos,
cifrado y formatos incompatibles. No extrae a disco, no ejecuta documentos ni
resuelve relaciones externas. `instrument_worker.py` procesa originales por
stdio en un hijo cancelable con timeout/RSS observada; reutiliza únicamente
la terminación de procesos existente, sin cambiar el motor estadístico.

Metadatos aditivos JSONB: `instrument_extraction_version`, `extraction_status`,
`extracted_chars`, `fragments` (texto, ubicación y desplazamiento), advertencias
y páginas/partes. `text_excerpt` conserva una vista previa compatible de 16 000
caracteres. El límite total recuperado es 240 000 caracteres con solapamientos
y 4000 fragmentos; nunca acredita que imágenes, orden visual o etiquetas de
numeración estén íntegros. PDF conserva ubicación por página; DOCX por parte
y párrafo. El archivo original sigue en el mismo bucket privado y con JWT/RLS.
La migración 009 es necesaria por los CHECK/MIME que antes solo admitían PDF;
no modifica políticas, tablas ni registros históricos. No se ejecutó en remoto.

`instrument_context.py` busca términos/códigos sin embeddings, red ni significado
inferido. Comparte solo fragmentos autorizados por `share_instrument_text`, hasta
diez/12 000 caracteres por turno, con ubicaciones y omisiones. Las coincidencias
de distintos códigos/documentos preceden a vecinos con posibles opciones. El
proveedor recibe texto como dato no confiable y debe distinguir literal/paráfrasis/
inferencia. Se rechazan códigos sin evidencia y citas literales entre «» no
recuperadas; estos controles finitos no acreditan toda la semántica de una respuesta.
Sin consentimiento o coincidencias documentales, responde el servidor sin llamada
al proveedor. Con autorización, los originales históricos pueden reextraerse
efémeramente; no se sobrescriben sus metadatos. Mensajes ya enviados siguen
formando parte del historial; revocar el envío nuevo no borra ese historial.

Los modos `understanding`, `document`, `methodology` y `planning` distinguen
consultas de propuestas. Los primeros no aplican alcance pendiente de planes ni
cuotas de recomendaciones y descartan planes no solicitados antes del contrato
interno, tanto en Gemini como Terra. `reply_contract.py` normaliza un único paso
redundante solo si coinciden procedimiento (o envoltura integral), método exacto,
referencias/roles/orden y ausencia de dependencias; luego se ejecutan todos los
validadores existentes. Un método distinto no se convierte. Los alias descriptivos
por defecto acreditan productos explícitos solo tras comprobar cobertura real.
Comprensión no define finalidad ni guarda planes. Resultados existentes tampoco
suprimen la recuperación de una consulta documental.

Se reserva hasta 4000 caracteres del presupuesto total del proveedor para la
corrección semántica ya existente; el resto del contexto indispensable debe caber
o se devuelve 413. Las categorías distinguen validación de respuesta/documento y
de planificación; los errores de transporte/formato/cuota conservan sus códigos.
No cambian cuotas, reintentos, idempotencia, catálogos ni fórmulas.

`current_context` sigue leyendo la revisión vigente confirmada en cada turno de
tesis. La UI compara el borrador normalizado, no el orden de claves adicionales,
y muestra revisión y cambios pendientes. La API devuelve la revisión existente
si recibe el mismo documento y la revisión esperada; las escrituras nuevas siguen
el RPC con control de conflictos. No hay guardado desde chat ni dependencia de
Contexto para General.

La presentación oculta trazas técnicas por defecto sin modificar IDs persistidos.
Una solicitud expresa puede mostrar IDs de ejecuciones verificados. La vista
`ResponseMeaning` requiere selección local del investigador sobre categorías de
no información, comprueba que la tabla de frecuencias esté completa y distingue
valores presentes/respuestas sustantivas/ausencias registradas. No reescribe
resultados, porcentajes, gráficos ni exportaciones y no transmite esa selección al
proveedor. Detalles y pendientes: [Sesión 08](SESSION8_REPORT.md).
