# Sesión: coherencia del asistente con gráficos, tipificación y Terra predeterminado

Rama `fix/asistente-resultados-tipos-proveedor`, creada desde `origin/develop` en
`3f39ee8`. Sin migraciones SQL, variables nuevas ni dependencias. Gemini y Terra solo
planifican y explican; los cálculos y descriptores pertenecen al motor Python.

## Diagnóstico de causa raíz

### P1. El asistente negaba gráficos existentes

- `analysis_context.saved_results_context` solo incluía `charts` cuando
  `visual_question()` encontraba palabras como «gráfico», «tabla» o «eje». Ante
  «Puedes explicarme los resultados», el contexto llegaba con `charts: []` aunque el
  resultado tenía la dispersión; el proveedor concluía que no existía.
- Con «Explícame el gráfico» sí llegaba la entrada, pero la dispersión solo guardaba
  `kind`, `x`, `y` y `displayed` (`statistics/charts.py`): no había forma que describir.
- Ambos proveedores comparten `SYSTEM` (`gemini.py`; `openai_provider.py` lo importa).
  No prohibía negar un gráfico inventariado ni explicaba cómo usar un descriptor.
- La respuesta estática de `conversation.py` («No hay gráficos disponibles…») solo se
  dispara en preguntas visuales sin ningún gráfico en el contexto; era correcta, pero
  nunca se alcanzaba para las preguntas generales, que iban al proveedor sin inventario.
- El supuesto «Forma de asociación» quedaba siempre `pending`, sin evidencia.

### P2. Columnas numéricas mal tipificadas y preguntas evitables

Reproducción con fixture sintético: `age` con enteros 18-80 y más de 20 valores ya
salía cuantitativa. Las causas reales del caso reportado fueron otras:

- Umbral fijo `unique ≤ 12 → categorical_or_ordinal` en `profiling.py`: edades de rango
  estrecho (por ejemplo 18-25 en una muestra pequeña) o medidas con decimales y pocos
  valores quedaban como códigos.
- `statistics/automatic.py` convertía en `nominal`, sin avisar, toda columna con rol de
  agrupación aunque el perfil la midiera como cuantitativa; `methodology.py` no lo
  impedía en la propuesta. Así una edad se analizaba como categoría.
- El reconocimiento de identificadores exigía `^id$|_id$|^id_`: «Person ID» o un índice
  1..N no eran identificadores, de modo que nunca se aportaba evidencia de unidades
  únicas y la independencia aparecía siempre como «no confirmada».
- `GEMINI_PLANNING` (solo Gemini) contiene reglas de planificación que Terra no recibe.
  Se documenta como observación; las nuevas reglas se añadieron a `SYSTEM`, común.

### P3. Gemini como predeterminado

El default estaba en `providers.catalog`, `ConversationCreate.provider`, la creación de
`api/chat.py` y el frontend (`StatisticalChat.tsx`, `services/chat.ts`). La columna SQL
`conversations.assistant_provider` también tiene default `gemini` (migración 007).

## Cambios

### Resultados y gráficos (P1)

- `statistics/chart_shape.py`: descriptor determinista y agregado por gráfico (umbrales
  en [STATISTICAL_ENGINE](STATISTICAL_ENGINE.md)): tendencia, pendiente, Pearson frente a
  Spearman, R² lineal/cuadrático, cuadrícula de densidad 4×4, medias de Y por quintiles
  de X (sin resumen con menos de 3 casos), atípicos RIC y por residuos, superposición y
  discretización; asimetría, picos y atípicos en histogramas; atípicos por grupo en cajas.
  Se calcula con todos los casos válidos y nunca guarda coordenadas.
- «Forma de asociación» pasa a `evaluated`/`verified` con ese resumen.
- El inventario de gráficos acompaña cualquier pregunta sobre resultados. Históricos sin
  descriptor: `shape_missing` explica que el gráfico existe pero se guardó antes de
  registrar su forma. Privados: `omitted`. Con contexto grande se reducen primero la
  cuadrícula y los tramos del descriptor.
- No se regeneran descriptores históricos: los resultados son inmutables, la consulta no
  debe solicitar el motor ni descargar originales, y un original modificado produciría
  una forma que no corresponde al resultado. Se informa con precisión lo que falta.
- `SYSTEM` (ambos proveedores) prohíbe negar un gráfico listado e inventar patrones no
  respaldados por `shape`. `interpretation_guards.validate_chart_inventory` rechaza esas
  negaciones y fuerza la corrección. El validador numérico acepta cifras de `shape`.
- La guarda de asimetría acepta el descriptor del histograma solo si la afirmación
  coincide con la asimetría calculada (|asimetría| ≥ 0.5 y mismo signo); «media mayor que
  mediana, luego asimetría» sobre una distribución simétrica sigue corrigiéndose.

### Tipificación (P2)

- `profiling.py`: `type_evidence` por columna; decimales y enteros consecutivos fuera del
  rango de códigos 0-10 son medidas; enteros cortos y puntajes de instrumento con 12 o
  menos valores (contrato previo `v8-16`) quedan ambiguos. Identificadores
  delimitados, camelCase o índice consecutivo por fila; `unit_structure` con
  identificadores distintos frente a filas. Igual en proyectos de tesis y generales.
- Propuestas: una medida cuantitativa no puede ser agrupación (`methodology.py`).
- Preparación: pregunta explícita antes de usar una medida como grupo; la pregunta de
  escala cita la evidencia (««score»: 5 valores enteros entre 1 y 5. ¿Son códigos…?»);
  la nota de independencia cita «N identificadores distintos en N filas» sin decir
  «no confirmada», y conserva la cautela con repeticiones. El contrato de
  `variable_types.py` no cambia: solo se confirman medidas numéricas.
- El proveedor recibe `type_evidence` (salvo identificadores y columnas sensibles) y
  `unit_structure` redactado; `SYSTEM` indica no preguntar lo que el perfil ya deduce.

### Terra predeterminado (P3)

- Backend: `DEFAULT_PROVIDER = "openai"`; `POST /conversations` sin proveedor usa Terra;
  si no está disponible responde 503 en español proponiendo Gemini; una nueva finalidad
  conserva el proveedor de origen; las conversaciones existentes no cambian.
- Frontend: creación rápida con el predeterminado del catálogo; si Terra no está
  disponible se abre la elección con el motivo y Gemini preseleccionado, sin crear nada.
- SQL: el default de la columna se mantiene `gemini` deliberadamente (ver
  [MULTIPROVIDER_BACKEND](MULTIPROVIDER_BACKEND.md)); no hay migración nueva.
- Privacidad: el aviso «Información compartida» y la confirmación de proveedor
  mencionan descriptores de gráficos y evidencia de tipos, nunca filas ni imágenes.

## Pruebas

Nuevas: `backend/tests/test_chart_shape.py` (descriptor: tendencia, curvatura, brecha
Pearson/Spearman, atípicos, discretización, ausencia de coordenadas; motor; pregunta
general por HTTP con inventario y corrección de una negación; históricos/privados;
validadores) y `backend/tests/test_variable_typing.py` (edades, decimales, códigos,
identificadores, estructura de unidades, propuesta y preparación con medida como grupo).
Actualizadas: `test_provider_selection.py`, `test_chat_api.py` (el helper crea Gemini de
forma explícita), `test_terra_diagnostic.py` (la reconstrucción del contexto histórico
de la llamada en vivo retira `type_evidence` y `unit_structure`, igual que ya retiraba
otros campos posteriores; los hashes observados no cambian) y
`frontend/src/test/providers.test.tsx`.

Resultados reales en Windows (ver la sección de verificación del PR para el detalle):

| Comprobación | Resultado |
| --- | --- |
| `scripts/check_analysis_quality.py` (ruff check + format) | Correcto |
| `pytest` por módulo, como en CI | 36 módulos: 807 correctas, 1 omitida, 0 fallos |
| `pip check` | Sin requisitos rotos |
| Frontend `npm test` | 12 archivos, 140 de 140 correctas |
| `npm run test:deployment`, `typecheck`, `lint`, `format:check`, `build` | Correctos |
| `supabase` `npm test` (PGlite) | 6 de 6 correctas |

Validación en vivo (claves locales, solo fixture sintético agregado de Pearson con
N=374): Terra (`gpt-6.1-terra`) y Gemini respondieron a «Puedes explicarme los
resultados» y «Explícame el gráfico» reconociendo el gráfico de dispersión y
describiendo su forma con el descriptor (tendencia creciente, sin curvatura,
superposición por discretización). Las guardas de explicación y cifras no detectaron
incidencias. Se ejercitaron los proveedores con el contexto real de `build_context` y
`saved_results_context`, no el recorrido HTTP completo con Supabase remoto.

## Límites y validaciones externas pendientes

- No validado en vivo: recorrido autenticado completo en navegador con Supabase remoto,
  creación real con Terra predeterminado y guard 008 remoto, y las preguntas de
  tipificación con un proveedor real (la deducción es determinista y está probada).
- Resultados guardados antes de esta sesión no tienen descriptor; solo nuevas
  ejecuciones lo incluyen.
- El índice consecutivo por fila se trata como identificador desde 20 filas; una medida
  que coincida exactamente con 1..N en el orden del archivo se marcaría como identificador.
- Algunas pruebas de integración dependen de tiempos (cálculo de 45 s y 5 s en Vitest):
  en esta máquina cargada fallaron por tiempo y pasaron al repetirlas aisladas.

## Defectos fuera de alcance observados

- `GEMINI_PLANNING` solo se envía a Gemini: Terra no recibe esas reglas de planificación
  (confirmaciones de tipo, puntajes ambiguos, filtros), ahora con Terra predeterminado.
- Terra sigue marcado `experimental` en el catálogo aunque sea el predeterminado.
- `correlate` registra «Independencia» como «Confirmada por el investigador» cuando el
  diseño es independiente; el motor solo la reescribe si la preparación aporta una
  inferencia. Un cálculo sin preparación asociada conserva ese texto aunque nadie lo
  confirmara en el chat; conviene revisarlo.
- El PR #17 (`codex/alternativas-tesis`) sigue abierto y no está en `develop`. Comparte
  archivos con esta rama (`api/chat.py`, `models/chat.py`, `gemini.py`,
  `openai_provider.py`, `plan_capabilities.py`, `statistics/automatic.py`,
  `StatisticalChat.tsx`, `types/chat.ts`, entre otros): quien fusione después deberá
  resolver conflictos.
