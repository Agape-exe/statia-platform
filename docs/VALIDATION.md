# Validación — historial de sesiones

## Notebooks (13 de diciembre de 2026)

Los notebooks se ejecutaron de principio a fin, como «Ejecutar todo», en un Ubuntu 24.04 (WSL) con una carpeta vacía,
Jupyter con Python 3.12 y el entorno que crea el propio notebook (Python 3.13.5 y las versiones del contenedor). Solo se
imitó `google.colab.files` (subir y descargar). Después, fuera del notebook, se comparó archivo por archivo su
`resultados.zip` con los que dio el chat en Resultados.

- **Análisis nuevos**, hechos con Terra y Code Interpreter reales sobre datos ficticios: CSV, XLSX de dos hojas, XLS de
  dos hojas, SAV con etiquetas y tres archivos en un mismo chat (CSV, XLSX y SAV). Son 8 análisis con 6 gráficos, un
  intervalo por remuestreo y un agrupamiento k-medias: mismas tablas y gráficos idénticos.
- **Análisis anteriores** a este módulo: 20, con las mismas cifras. Un gráfico cambió de aspecto porque Statia actualizó
  después su estilo; el notebook avisa junto a ese análisis de que puede salir distinto.
- **Cifras:** 7 de todas las tablas cambian solo en los últimos decimales guardados, por el procesador (la mayor
  diferencia relativa es 1e-13). El resto es idéntico. En `resumen.md` solo cambia la fecha.
- **Archivo equivocado** con el mismo nombre: lo rechaza y lo vuelve a pedir. Si se cancela, ninguna celda continúa; si se
  sube el correcto, sigue con normalidad.
- **Sin probar:** Google Colab real, que exige una cuenta de Google; OCR de un PDF escaneado dentro del notebook; y los
  13 análisis anteriores cuyo archivo original no estaba en el equipo.

## Consultas de resultados y revisión de pendientes (16 de noviembre de 2026)

- Backend: **264 pytest aprobadas**, 333,99 s; HTTP y cálculo Python reales con Auth/REST/Storage y proveedor controlados. Se comprueban consultas consecutivas con preparación PARTIALLY_READY y NEEDS_CLARIFICATION, conservación del estado, respuestas explícitas, incertidumbre, acceso por proyecto/conversación, agregados/frecuencias, privacidad y rechazo de cifras/inferencia inventadas. Una comprobación adicional identifica la agrupación realmente calculada.
- Frontend: **64 Vitest aprobadas**. Abrir pendientes no envía turnos ni ejecuta/prepara; cambiar una selección requiere guardar explícitamente, y el encabezado parcial se recupera al remontar. Se mantienen las regresiones de cronología, scroll, compositor y descargas.
- **3 suites SQL/PGlite aprobadas**; no hay SQL nuevo. TypeScript, oxlint, Prettier, build, Ruff (27 archivos), compileall y pip check aprobados. Auditoría npm de dependencias de producción: cero vulnerabilidades informadas. Continúan las advertencias conocidas Starlette/httpx y paquete principal Vite de 500,71 kB.
- Integración HTTP con **Gemini real**: tres preguntas consecutivas sobre medias/frecuencias, desviación estándar y bloqueo de Pearson, usando agregados sintéticos calculados. Se conservaron finalidad/preparación, una ejecución y el contador de descargas de originales. Un primer intento obtuvo 503 del proveedor y conservó el estado. Auth/REST/Storage fueron dobles locales; no acredita Supabase remoto autenticado.
- Navegador: la conexión de la herramienta falló al abrir y reiniciar. No hay evidencia visual nueva de esta corrección. Queda repetir con Supabase y sesión reales la consulta tras recarga, revisión sin mensajes, cambio explícito de respuesta, preparación y ejecución confirmada; comprobar aislamiento entre cuentas y pantallas pequeñas.

No se modifican fórmulas, métodos estadísticos, Auth, RLS, originales ni ZIP. No requiere migración nueva; la migración 005 de la corrección anterior sigue siendo parte del PR. Detalles, límites y archivos en [RESULTS_CONVERSATION](RESULTS_CONVERSATION.md).

## Ejecución integral parcial y UX (16 de noviembre de 2026)

Backend: **260 pytest en la suite completa** (234,73 s), más **1 regresión adicional** de recuperación de un run histórico sin aplicar requisitos de una ejecución nueva. Incluye Titanic original 891×15, nombres sintéticos, múltiples archivos, estados selectivos, dependencias/ciclos, aceptación, todos/ninguno disponible, continuación, hashes, bloqueo de especificaciones alteradas, ausencia de IC descriptivos sin independencia, ZIP e idempotencia. Se mantienen referencias numéricas analíticas/SciPy y los recorridos de Penguins, NA, incertidumbre y alternativa descriptiva. Las rutas/proceso/cálculos son reales; Auth/REST/Storage en esas pruebas son dobles.

Frontend: **62 Vitest**, TypeScript, oxlint sin advertencias nuevas, Prettier y build aprobados. SQL: **3 suites PostgreSQL/PGlite** con la migración 005, asociación propuesta/mensaje, títulos, textos nuevos, transacciones, RLS y aislamiento. Ruff/formato del alcance, compileall y pip check aprobados. Advertencias conocidas: deprecación Starlette/httpx y paquete Vite principal de 500,71 kB.

Navegador local: Workspace y componentes reales → rutas FastAPI reales → originales públicos de Titanic → proceso Python y exportaciones reales, con Auth/REST/Storage en memoria y Gemini deshabilitado en esa sesión. Se confirmó survived categórica, independencia desconocida, selección descriptiva explícita, resultado parcial, revisión posterior declarada de independencia, ejecución exclusiva de los dos procedimientos pendientes y dos runs preservados al recargar. El run parcial contiene solo el descriptivo; la continuación conserva su referencia y declara tres componentes completados. Se observaron seis tablas, ambos PNG cargados y descarga ZIP; el ZIP recibido pasó CRC y todos los SHA-256 del manifiesto. No acredita independencia real de Titanic ni Supabase remoto.

Se verificó desplazamiento manual durante cálculo: conservó la lectura y mostró «Ver resultado disponible». La acción enfocó el run correcto; tras recarga, la tarjeta se situó aproximadamente a 12 px del inicio del transcript (207,15 frente a 194,90 px en escritorio; 254,55 frente a 242,70 px en móvil). El historial móvil abre/cierra como diálogo. Los servidores y archivos temporales QA se retiraron; el servidor Vite del usuario se conserva.

| Viewport | Ancho de página | Alto del transcript | Borde inferior del compositor | Desbordamiento horizontal |
| --- | --- | --- | --- | --- |
| 1440×900 | 1440 | 596,5 | 881,2 | No |
| 1366×768 | 1366 | 464,5 | 749,2 | No |
| 1024×768 | 1024 | 472,5 | 755,2 | No |
| 390×844 | 390 | 489,7 | 835,2 | No |

Gemini real: una petición con el perfil público de Titanic, sin muestras ni datos privados, devolvió **una propuesta integral**, cero preguntas y contrato estructurado válido; superó `AssistantReply` y `validate_reply`. Configuración Supabase/Gemini presente, sin exponer valores. No se efectuaron nuevas escrituras ni una integración autenticada con Supabase remoto.

Pendiente manual: aplicar **005** después de 001–004 en el proyecto remoto correcto, reiniciar API/Vite y repetir A–E autenticados con dos cuentas, recarga y descargas privadas. No repetir migraciones ya aplicadas. No se desplegó ni fusionó el PR. El informe de arquitectura, contratos, continuidad, limitaciones e inventario está en [INTEGRAL_EXECUTION](INTEGRAL_EXECUTION.md).


## Corrección del bucle de aclaraciones desconocidas (16 de noviembre de 2026)

Regresión completa: **251 pytest** (180,49 s), **57 Vitest**, **3 suites PostgreSQL/PGlite**, TypeScript, oxlint, Prettier, build Vite, Ruff/formato del alcance de análisis y pip check aprobados. Se conservan las advertencias conocidas de Starlette/httpx y del paquete principal Vite de 500,71 kB. No se cambiaron fórmulas ni procedimientos estadísticos.

Se actualizaron las pruebas que antes esperaban NEEDS_CLARIFICATION después de `unknown`: ahora esperan BLOCKED_UNCERTAINTY y la retirada de esa pregunta activa. Las doce regresiones backend adicionales cubren botón/texto, tres respuestas desconocidas sucesivas sin repetir la pregunta, recarga, decisión NA de sexo conservada, revisión explícita, avance a READY y ejecución Python de Penguins con 146 casos, UUID/reintentos, alternativa descriptiva generada/validada/aceptada por separado, filtro Adelie conservado, Gemini no disponible, propuesta incompatible, estados antiguos e invalidación limitada al archivo afectado. Se comprueba también una sola aclaración de diseño para componentes que comparten tabla y alcance.

Las nuevas pruebas HTTP usan rutas y proceso Python reales, archivos públicos originales y repositorio/Auth/Storage en memoria; Gemini es un proveedor controlado en estas pruebas. No son una integración remota de Supabase o Gemini. Dos regresiones UI adicionales verifican que la pregunta y «No lo sé» desaparecen al reconocer incertidumbre, que el estado se conserva al remontar, y que las acciones de revisión, propuesta alternativa y dejar pendiente no ejecutan cálculos. SQL/PGlite verifica persistencia de unknown, preguntas vacías, ids y huellas, revisión explícita con respuestas anteriores intactas, idempotencia y RLS, mediante migraciones/RPC existentes.

El problema con Supabase real fue **informado por el usuario**. En esta corrección no se realizaron nuevas escrituras remotas, llamadas reales a Gemini ni pruebas en navegador; la evidencia anterior se conserva en su sección histórica. Pendiente manual: reiniciar API/Vite, abrir el mismo chat real con la respuesta desconocida ya guardada y comprobar que no se repite la pregunta al recargar o escribir «No lo sé». Probar revisión → respuesta suficiente → confirmación explícita de ejecución, y alternativa descriptiva → aceptación separada → preparación con Adelie. Probar proveedor deshabilitado y reintento sin duplicar mensajes/propuestas. No se requiere migración nueva. Ver [EXECUTION_UX](EXECUTION_UX.md) y [SETUP](SETUP.md).

## Corrección UX/IA de ejecución (16 de noviembre de 2026)

Validación de esta corrección: **239 pytest** (442,42 s en esta laptop), **55 Vitest**, **3 suites PostgreSQL/PGlite**, TypeScript estricto, oxlint, Prettier, build Vite, Ruff/formato del alcance de análisis, compileall y pip check. Las cifras anteriores de 202/48 se mantienen como antecedentes. Hay una deprecación conocida de Starlette/httpx y la advertencia previa del paquete principal Vite de 500,71 kB; no fallan los checks.

Las 37 regresiones backend adicionales comprueban preparación sin contrastes ni confirmación artificial, todos los métodos del catálogo, planes antiguos/integrales, Welch según grupos reales, escala categórica de códigos de grupo, filtros, marcadores ambiguos/retención, ausencia numérica inferida auditable, independencia desconocida/documentada, muestras pareadas/variación, chi-cuadrado/Fisher, efectos y UUID estable. Penguins original conserva 344×8 y el alcance Adelie: 152 filas filtradas, 146 completas y diferencia female−male ≈ −674,657534 g; Titanic original conserva 891×15 y Welch ANOVA usa 216/184/491 casos. No hay nombres de esos datasets en reglas productivas. Las pruebas HTTP usan Auth/REST/Storage controlados, con cálculo Python y proceso reales; no acreditan Supabase remoto.

Las siete regresiones UI nuevas cubren preparación en el mismo chat sin abrir formulario, confirmación final, preguntas comprensibles/«No lo sé», modo avanzado precargado sin confirmar, estados pendientes/no soportados, carga/error y UUID conservado al reabrir tras fallo. Las suites SQL existentes se ampliaron para comprobar `stage_data` y metadata de preparación, respuestas tipadas, plan intacto, no duplicación por `begin_chat_turn`, bloqueo concurrente y aislamiento RLS. No se modificaron migraciones. PostgreSQL/PGlite usa Auth y catálogo Storage emulados.

Navegador local con **Workspace/StatisticalChat/componentes y rutas FastAPI reales**, dataset sintético de 42 filas, 18 conversaciones, repositorio/Auth en memoria y Gemini deshabilitado. Se comprobó preparación → «No lo sé» sin inventar significado → ausencia confirmada → diseño confirmado → resumen → ejecución explícita sin abrir avanzado → resultado con 11 recursos → Resultados con tablas/gráfico; después opciones avanzadas e historial móvil. Viewports 1440×900, 1366×768 y 390×844 sin desbordamiento horizontal; compositor dentro, con bordes inferiores 881,2 / 749,2 / 835,2 px. El resumen/las preguntas tienen scroll dentro del chat. No es prueba con teléfono físico ni teclado virtual. El harness y servidores QA se retiraron del repositorio al terminar.

Servicios reales: configuración local de Supabase y Gemini disponible, sin imprimir ni modificar credenciales. Un sondeo **anónimo y de solo lectura**, con clave publicable y `limit=0`, devolvió **HTTP 401 / 42501** para analysis_runs: no acredita instalación o persistencia autenticada. No se crearon cuentas, conversaciones ni resultados remotos. Una consulta **real** a Gemini, solo texto sintético sobre desconocimiento del diseño, produjo contrato estructurado válido, respuesta de 660 caracteres y cero propuestas; pasó `validate_reply` y no se persistió. No se enviaron archivos ni datos personales. La preparación y ejecución nuevas no consumen Gemini.

Pendiente externo: verificar migraciones 001–004 en el proyecto correcto y repetir el recorrido autenticado con dos cuentas, Storage privado, recarga y ZIP según [SETUP](SETUP.md). Esta corrección no requiere migración nueva. No se desplegó a Render/Vercel ni se midió nuevamente RSS en producción. [EXECUTION_UX](EXECUTION_UX.md) documenta decisiones, archivos, limitaciones y pasos manuales. El PR #3 conserva destino develop y no se fusiona automáticamente.

La validación de Sesión 03 está al final. Las secciones de Sesión 02 se conservan como antecedentes, sin atribuirles cobertura de funcionalidades posteriores.

Base: `develop` actualizado en `f7d4ea7`, con Sesión 01 fusionada por PR #1. El encargo informa que Auth y proyectos ya fueron comprobados manualmente con Supabase real; esta sesión conserva ese código y no atribuye esas comprobaciones al agente.

## Pruebas locales de la implementación inicial

- Backend: `python -m pytest -q`, 49 pruebas. Perfilado real de CSV UTF-8/BOM y delimitadores, XLSX/hojas, JSON tabular, PDF sin texto, tipos, faltantes, duplicados, formatos y límites. HTTP de conversaciones, archivos, descarga, paginación, propuesta/aceptación/rechazo, idempotencia, compensación y estados. Auth, repositorio Supabase y Gemini usan dobles controlados en estas pruebas de orquestación.
- SDK Gemini: una prueba usa el SDK oficial con transporte HTTP interceptado para verificar serialización del contrato completo y lectura de la respuesta. Otras usan dobles controlados: Pydantic, modelo configurable, selección de columnas, corrección limitada, rechazo de variables/resultados inferenciales inválidos, contexto reducido, redacción, credenciales ausentes, 429/500/503, timeout y red. No se consumió Gemini real.
- Frontend: Vitest, 27 pruebas en 4 archivos. Incluye las 15 de Sesión 01, chat, archivos múltiples, comprensión automática, perfiles/hoja, decisiones, reutilización, finalidad nueva confirmada, reintento con el mismo UUID y recuperación de sesión. Servicios y Auth controlados mediante mocks.
- TypeScript estricto, oxlint, Prettier y compilación Vite aprobados. `pip check` sin dependencias rotas.
- PostgreSQL local PGlite: 2 suites aprobadas. Ejecutan ambas migraciones SQL, RLS SELECT/INSERT/UPDATE/DELETE entre dos identidades y anon, integridad entre proyectos, bucket privado/políticas, historial, título manual, transacciones, idempotencia, aceptación y reutilización sin otro objeto. Auth y esquema Storage son emulados; no es Supabase remoto.
- Uvicorn de producción iniciado sin claves: HTTP real `/health` 200 y `/openapi.json` disponible. La advertencia de Starlette/httpx en TestClient es una deprecación de la dependencia, sin fallos.
- Navegador local: workspace y chat reales contra rutas FastAPI, con Auth/repositorio/Gemini controlados y datos sintéticos. Se comprobó aceptación, mensaje, creación y reutilización. Revisión visual de escritorio y móvil, sin desbordamiento horizontal en la vista móvil comprobada y con compositor accesible. Capturas temporales fuera del repositorio; el servidor QA y su entrada están ignorados y no forman parte de producción.

## Validación externa pendiente al cierre inicial

En esta sesión no se dispuso de una sesión autenticada/API administrativa para aplicar la migración remota ni de `GEMINI_API_KEY`. La clave publicable del frontend no autoriza migraciones ni sustituye una sesión de usuario. No se probaron las nuevas tablas/Storage con Supabase real ni una respuesta de Gemini real.

Al cierre inicial quedaban pendientes aplicar `202611150002_chat.sql`, configurar Supabase y Gemini en backend, y ejecutar los recorridos de `SETUP.md` con dos cuentas y datasets sintéticos. No se desplegó en Render ni Vercel.

## Corrección de compatibilidad de respuestas estructuradas

Con la clave local autorizada y el modelo configurado `gemini-3.5-flash-lite`, se ejecutaron llamadas reales, en este orden: mínima (200), esquema original `response_schema=AssistantReply` (400), contrato corregido (200), comprensión de un perfil sintético (200) y generación de un plan descriptivo sintético (200). Las dos últimas respuestas pasaron `AssistantReply` y validación semántica de columnas. No se enviaron archivos completos ni datos personales; no se guardaron respuestas de prueba en conversaciones reales.

El detalle real del 400 fue `Unknown name "additional_properties" at 'generation_config.response_schema': Cannot find field`, repetido en objetos anidados. `extra="forbid"` produce `additionalProperties` en el esquema Pydantic y el SDK lo envía en `responseSchema`; la API usada lo rechazó. No se atribuyó el fallo a complejidad. Se separó el esquema enviado del modelo interno, excluyendo también límites/defaults/referencias innecesarios para el transporte; todas las restricciones internas permanecen. Referencia: [salidas estructuradas de Gemini](https://ai.google.dev/gemini-api/docs/structured-output).

Regresión: 75 pruebas pytest, 27 Vitest y 2 suites SQL aprobadas; TypeScript, lint y build aprobados. Las pruebas controladas reproducen el 400 observado mediante el SDK oficial, validan el nuevo transporte, errores 400/429/503/504, discriminación de modelo/permisos/cuota/conectividad, logs sin cuerpos sensibles, JSON/planes inválidos y reintentos idempotentes sin persistencia parcial. La parametrización por 3.5 Flash-Lite y 3.8 Flash es una prueba controlada, no una verificación remota de ambos modelos.

Pendiente en esta corrección: repetir el recorrido completo con el archivo Palmer Penguins original y Supabase real; verificar las respuestas estructuradas en 3.6/3.8 cuando su acceso/disponibilidad y tiempo de espera lo permitan. No se cambiaron `.env`, migraciones, infraestructura ni motor estadístico.

## Corrección integral de perfilado, metodología y continuidad

Regresión final: **121 pytest**, **31 Vitest**, **2 suites SQL/PGlite**, TypeScript, lint, Prettier y build aprobados; `pip check` sin dependencias rotas. pytest usa dobles, no llamadas reales. Se conservan las regresiones anteriores de idempotencia, aislamiento y contrato compatible de `e8334a3`.

El fixture público original de Palmer Penguins quedó congelado por SHA-256 y `.gitattributes`; origen/licencia CC0 en `backend/tests/fixtures/README.md`. Una lectura independiente con `csv.DictReader` confirma 344 filas, 8 columnas y 19 `NA`: 2 en cada medida y 11 en `sex`. Las cuatro medidas ahora son numéricas/cuantitativas. El perfil prudente interpreta las 8 ausencias numéricas y conserva las 11 de texto como ambiguas; con `missing_value_overrides={'sex':['NA']}` coincide exactamente con la referencia (19). El hash no cambia después del perfilado. Regresiones: NA legítimo, otros marcadores, mezclas, vacíos, IDs, años, fechas nativas y calendarios inválidos.

Causas corregidas: inferencia contaminada por marcadores; falta de exigencia de alternativas pertinentes; alcance/efecto de Welch no estructurados; etiquetas funcionales tratadas como objetivos; falta de transición para No después de reutilizar. Se añadieron campos JSONB opcionales de planificación y un indicador de aclaración imprescindible, sin modificar tablas ni planes aceptados. Se rechazan grupos/tipos/métodos inviables y decisiones esenciales incompletas, pero se permiten supuestos evaluables después y preguntas opcionales. Se verifican elección y estados de propuestas, títulos manuales, finalidades separadas, persistencia y nombres legibles.

**Gemini real 3.5 Flash-Lite**, solo con metadatos del CSV público: comprensión con finalidad nula tras el botón funcional; cuatro propuestas válidas (descriptiva, correlación, comparación global entre especies e integral); Welch independiente para Adelie, con filtro exacto, d de Cohen definida con SD combinada y sin multiplicidad arbitraria; y comparación exploratoria por las tres especies con alcance explícito, efecto definido y Holm justificado. Hubo correcciones semánticas acotadas durante los ensayos; estas ayudaron a detectar el bloqueo indebido de preguntas opcionales, también corregido. Reutilización → No y aclaración de especie ambigua avanzaron sin llamadas al proveedor ni finalidad heredada. La orquestación de estos ensayos usó repositorio en memoria: **no es un recorrido de Supabase real** y no modificó conversaciones del usuario. No se enviaron archivos completos ni se calcularon resultados inferenciales.

Pendiente manual: repetir desde UI/Supabase los recorridos de SETUP con conversaciones nuevas y perfil v2, aceptar/recargar y comprobar dos cuentas. No se revalidaron 3.6/3.8 remotamente. La revisión de cada respuesta sigue siendo necesaria; una generación inválida no produce planes parciales ni alternativas ficticias.

Referencias metodológicas: [t de Welch en R](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/t.test.html), [Holm y multiplicidad](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html), [definiciones y estandarizadores de tamaños del efecto](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2013.00863/full).

## Límites vigentes

- Sin OCR ni ejecución inferencial; los planes aceptados quedan preparados para Sesión 03.
- La inferencia de tipos/semántica y la detección de datos sensibles son parciales; requieren revisión del usuario. El regex que rechaza estadísticos en el texto complementa el contrato y las instrucciones, no demuestra la veracidad de cualquier frase generada.
- No se limpian ni unen tablas automáticamente. Los libros con varias hojas exigen selección; otra hoja se adjunta por separado para preservar planes previos.
- Los objetos de un proyecto eliminado requieren limpieza de Storage; la cascada SQL solo elimina metadatos. La compensación de subidas es de mejor esfuerzo ante interrupciones de red.
- Listados sujetos al límite de filas de PostgREST; historial de mensajes con paginación explícita. Contexto Gemini acotado y archivos de conversación limitados por configuración.
- El propietario puede modificar sus propias filas vía REST. El motor futuro debe volver a validar planes y originales antes de ejecutar; no confiar en flags metodológicos ni texto de un modelo como autorización para código arbitrario.

## UX/UI y comportamiento final de Sesión 02

Validación local: **140 pytest**, **41 Vitest** y **2 suites SQL/PGlite**; TypeScript, oxlint sin advertencias, Prettier, build y `pip check` aprobados. Permanece una advertencia de deprecación de Starlette/httpx. Cobertura añadida: Enter/Shift + Enter/IME nativo y keyCode 229, blancos/doble envío, borrador y reintento al plegar, selección móvil, títulos largos y renombrado; scroll reciente tras montar, seguimiento condicional y compensación de paginación. Backend: fallback/aceptación/título manual, independencia pendiente y evidencia del usuario, g combinada con gl propios, contradicciones de variables y rechazo al aceptar. SQL verifica título/estado juntos, títulos manuales, eventos idempotentes y plan JSON intacto.

Navegador ejecutado con los componentes reales y servicios sustituidos solo en un harness temporal ignorado, sin Supabase/Gemini remotos: 18 conversaciones, títulos largos, 30 mensajes iniciales, dataset y plan sintéticos. Se verificaron 1440×900, 1366×768, 1024×768 y 390×844. En todos, ancho/alto de documento coinciden con el viewport y el compositor queda dentro (bordes inferiores 881, 749, 755 y 835 px respectivamente). Historial lateral en escritorio y diálogo temporal desde 1100 px; selección y Escape cierran y devuelven foco al control. Enter produjo un único mensaje multilínea después de Shift + Enter; plegar conservó el borrador. La llegada de respuesta mientras se leía arriba conservó scroll y mostró «Ver mensajes nuevos»; paginar conservó el ancla con diferencia menor a 1 px. En móvil, tabla de 595 px dentro de un contenedor de 304 px, sin ampliar la página de 390 px. No equivale a una prueba con teclado virtual de un teléfono físico.

Pendiente externo de este cambio: aplicar `202611150003_chat_titles.sql` y comprobar título/aceptación/recarga en Supabase; repetir con Gemini real los nuevos controles de independencia, referencias explícitas de variables y gl de Hedges. No se hicieron nuevas llamadas reales al proveedor en esta corrección. Las validaciones reales anteriores y las informadas por la usuaria se mantienen como antecedentes, no como evidencia de estas modificaciones.

## Validación generalista con datos heterogéneos

Regresión: **160 pytest, 41 Vitest y 2 suites SQL/PGlite**; TypeScript, lint, formato, build y pip check aprobados. Permanece una advertencia Starlette/httpx. Se conserva el CSV público original Titanic (891×15), hash/origen en fixtures/README.md; no se versionan archivos de la usuaria. Perfil confirmado independientemente: dos medidas cuantitativas, códigos numéricos categóricos/ordinales, categorías, equivalencias y 869 vacíos. No fue necesario cambiar el perfilado ni añadir reglas por nombres de columnas.

Reproducción **real** con Gemini 3.5 Flash-Lite configurado localmente: descripción válida sin propuestas. Una primera solicitud múltiple omitió `pclass` en variables del descriptivo y corrigió correctamente. En otra ejecución, la primera respuesta prometió `survived` y otras columnas sin declararlas; la corrección añadió esa primera columna, pero siguió prometiendo `sibsp` y otras no seleccionadas: ambos intentos rechazados por coherencia objetivo/método/variables. Es la reproducción del 502; no se dispone del par de respuestas de la sesión histórica de la usuaria. El fallo se amplificaba porque solo se comunicaba el primer incumplimiento y se descartaba el lote completo. También se encontró un falso rechazo de Hedges cuando los gl estaban correctamente definidos en `definition`, pero se buscaban solo en `correction`; ahora se comprueba el efecto completo sin confundir esos gl con los del denominador de la SD ni con Welch.

Con el flujo corregido se ejecutaron ensayos HTTP locales con **Gemini real y repositorio en memoria**, usando solo metadatos públicos: HTTP 200 con subconjuntos explícitos de alternativas válidas; se conservó una integral con componentes y su aceptación devolvió 200. En el último ensayo, descripción/correlación/integral se conservaron y una comparación se descartó por faltar una limitación metodológica; no se fabricó una sustituta. Las respuestas reales no garantizan que todas las alternativas lleguen a ser válidas en un único ciclo. Se realizaron 11 llamadas reales en total (descripción, reproducción y tres ensayos del flujo), con timeout de prueba de 45 s; no se cambió el timeout de producción ni el modelo predeterminado.

Las pruebas automatizadas usan dobles y capturas públicas congeladas, sin red: descripción sin cuota, ambos rechazos, agregación por plan/columnas, recuperación parcial sin prosa inconsistente, rechazo total, contrato acotado con referencias completas por plan, aclaraciones esenciales, códigos binarios/ordinales frente a medidas, invariancia ante renombrado, aceptación/persistencia y replay. Fallos 429/503/504 durante la corrección no se ocultan con planes parciales. Se comprueba que los logs no incluyan datos ni nombres del caso.

Pendiente: repetir desde UI/Supabase reales descripción → recomendaciones → aceptación → recarga/reintento con un usuario autorizado y verificar aislamiento entre cuentas. En esta corrección no se escribieron conversaciones ni planes en Supabase remoto. No se probaron otros modelos reales; GEMINI_MODEL sigue configurable. No hay nuevas migraciones ni cambios de frontend, RLS o Auth.

## Sesión 03 — motor, resultados y exportaciones

Base `origin/develop` d03023f, PR #2 integrado. Rama `feat/motor-estadistico`; no se desarrolló en main/develop ni se modificaron los bytes de fixtures públicos. La ejecución inferencial está autorizada expresamente por esta sesión y su documentación reemplaza la restricción temporal de Sesión 02.

### Evidencia local

- **202 pytest aprobadas**, 37,94 s en la ejecución completa registrada. Incluyen las regresiones anteriores y 42 pruebas nuevas del motor/HTTP: fórmulas analíticas, referencias independientes, constantes/ausencias/ordinales, grupos desbalanceados, pareamiento validado, JSON/XLSX/hoja, varios archivos independientes, estados parciales, descargas, reintentos, pérdida de respuesta de commit y continuidad del chat. NumPy/SciPy/Matplotlib ejecutan cálculos y generan PNG reales; Auth/REST/Storage se sustituyen por un repositorio controlado en los tests HTTP. No son pruebas de Supabase remoto.
- Precisión float64: tolerancias relativas usuales 1e-10 a 1e-12 y absolutas 1e-12; intervalos tomados de referencias impresas tienen tolerancia explícita. Welch ANOVA contrasta F=4736880/795539 y gl2=473344/85523 en caso racional. Hedges J se contrasta con gamma evaluable analíticamente para ν_H=5; no se confunde con gl Welch=216/53. Fisher se verifica por enumeración hipergeométrica con combinatorias enteras.
- Penguins original: Pearson bill_length_mm/flipper_length_mm N=342, r≈0.656181340746427. Welch body_mass_g female−male dentro de Adelie: 344 iniciales, 152 tras filtro, 146 casos completos, 73/73; diferencia≈−674.6575342465753 y ν_H=144. Contraste e IC comparados con lectura CSV independiente y SciPy.
- Titanic original: Pearson age/fare N=714, r≈0.0960666917690389; descriptivo de edad con 177 ausencias. Welch ANOVA fare/pclass usa grupos 216/184/491 y se contrasta con SciPy. Nombres de estos datasets solo aparecen en pruebas/documentación, sin reglas del motor.
- **48 pruebas Vitest aprobadas** en 6 archivos, 9,28 s en la ejecución completa registrada. Servicios controlados: revisión sin ejecución automática, decisiones obligatorias, conservación/restauración de UUID tras fallo y reapertura, catálogo fallido, detalle/tabla/ZIP, agrupación por conversación y errores/estados vacíos. Las cifras de fixtures UI son datos de prueba, no acreditan un cálculo remoto.
- **3 suites PostgreSQL/PGlite aprobadas**: cuatro migraciones reales, RLS entre dos identidades/anon, FK de proyecto/conversación/propuesta, inmutabilidad, Storage privado emulado, doble solicitud, payload diferente, bloqueo de turnos, concesión vencida, tokens antiguos y rollback al faltar artefactos. PGlite es PostgreSQL real en WASM; Auth y catálogo Storage están emulados, no es el servicio Supabase remoto.
- TypeScript, oxlint, Prettier y build Vite aprobados. Ruff 0.17.5 comprueba y formatea los 20 archivos nuevos de análisis/scripts/pruebas mediante check_analysis_quality.py; no aplica la configuración global del equipo al código anterior. compileall y pip check aprobados. npm audit --omit=dev: **0 vulnerabilidades** informadas por el registro en esta ejecución.
- Advertencias conocidas: deprecación Starlette/httpx en TestClient; Vite advierte que el paquete principal minificado es de 500,71 kB (gzip 146,19 kB). No impiden las comprobaciones; resultados/chat están divididos en paquetes de carga bajo demanda.
- ZIP real abierto con zipfile.testzip(): JSON igual al resultado, CSV decodificables, PNG válidos y hashes del manifiesto coincidentes. La descarga HTTP rechaza un recurso manipulado. Se inspeccionó visualmente un PNG sintético de comparación por grupos; no se guardaron imágenes temporales en Git.
- Memoria local con Python 3.12.10/Windows: API base **90,2 MiB**, pico del árbol hijo **214,7 MiB**, pico conjunto **318,1 MiB**, **7,69 s**. Archivo sintético 20 000×20, 400 000 celdas, 2 629 782 bytes. El script incluye descendientes del lanzador venv; omitirlos subestimaría la memoria. No se midió una instancia Render Linux. Límites de producción monitorizados: 320 MiB hijo/450 MiB conjunto y un worker; no sustituyen un límite de cgroup.

### Servicios reales y límites de la evidencia

Se realizó una llamada **real** al SDK oficial de Gemini con `gemini-3.5-flash-lite`, clave local existente y exclusivamente estadísticas sintéticas calculadas por el motor. Respuesta estructurada válida, sin propuestas nuevas, 852 caracteres, 4,25 s; pasó validación de referencias/cifras inferenciales. No se guardó una conversación de prueba en Supabase ni se enviaron originales o información personal. Esto acredita interpretación del proveedor, no persistencia remota ni todo el recorrido autenticado.

El sondeo REST del Supabase configurado devolvió **404 / PGRST205 para analysis_runs**: la migración 004 no está instalada en su esquema expuesto. La ventana de Opera/SQL Editor encontrada estaba minimizada; el control de interfaz no pudo activarla tras el reintento, y no se realizaron escrituras remotas. La clave publicable no autoriza instalar SQL ni reemplaza una sesión autenticada. No se modificó configuración privada ni se creó una cuenta de prueba.

Pendiente externo: aplicar `202611150004_analysis_results.sql`, reiniciar API, ejecutar el recorrido completo con dos cuentas (aceptar → resolver decisiones → calcular → guardar → recargar → Resultados → ZIP → pregunta posterior), verificar Storage/RLS remotos y medir en Render real. Los pasos concretos están en [SETUP](SETUP.md). La implementación no debe presentarse como validada end-to-end en Supabase hasta completar ese recorrido. No se desplegó a Render/Vercel.

Los métodos, fórmulas, IC disponibles y limitaciones de P1/P2 están en [STATISTICAL_ENGINE](STATISTICAL_ENGINE.md). La explicación numérica determinista, el contrato y las descargas no dependen de Gemini. No hay regresiones P2, joins, limpieza/imputación automática, código generado por el modelo ni interfaces de demostración para métodos no implementados.
