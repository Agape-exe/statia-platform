# Sesión: descripción inicial natural, asistente sin fricciones y gráficos explicables

Rama `feat/asistente-descripcion-inicial-natural`, creada desde `develop` actualizado en
`3b83c77` (fusión del PR #18). Gemini y Terra solo describen, planifican y explican; el
cálculo estadístico sigue perteneciendo al motor Python determinista, que **no se
modificó**. Sin variables de entorno ni dependencias nuevas. Una migración aditiva (010).

## Diagnóstico de causa raíz

### A. La respuesta inicial al adjuntar un archivo no describía el dataset

- En modo `understanding` el proveedor solo recibía el perfil por columna (tipo, mínimo,
  máximo, media, niveles). No había mediana, cuartiles, asimetría, atípicos, duplicados
  ni un resumen de calidad: no podía describir como un analista sin inventar cifras.
- Las instrucciones pedían lo contrario a una descripción: `GEMINI_PLANNING` decía
  «explica solamente la estructura del archivo y pregunta por la finalidad»; el modo
  General ordenaba «preguntar si conoce los datos»; el modo tesis pedía aclarar el
  «significado» de las variables; el texto de libros decía «Los tipos son tentativos».
  El resultado era una lista de preguntas en lugar de una descripción.

### B. Bloque naranja de avisos en respuestas conversacionales

- El esquema de transporte (`gemini_schema.reply_schema`) declaraba `warnings`. En
  OpenAI el modo estricto vuelve obligatoria toda propiedad, y Gemini también tendía a
  rellenarla: ambos proveedores generaban descargos genéricos en cada respuesta.
- El contexto reforzaba esos descargos: cada archivo enviaba en `warnings` el aviso fijo
  del perfil («los tipos son una inferencia…») y el de libros de Excel.
- `StatisticalChat` mostraba cualquier `warnings` como bloque naranja (`has-warning`),
  también en orientación, exploración o explicación de resultados.
- Las preguntas llegaban dos veces: en la prosa y en `questions`, que también se
  representaba como lista.

### C. Dependencia de «definiciones, unidades y confirmaciones»

- `SYSTEM` (compartido por Gemini y Terra) prohibía inventar «significados semánticos»,
  ordenaba advertir la estructura de unidades y el diseño de muestreo en cualquier
  respuesta y no pedía inferir el significado probable de las columnas. El modelo pedía
  confirmar definiciones y unidades antes de ofrecer análisis.
- Revisión de `methodology.py`, `plan_capabilities.py`, `alternatives.py`,
  `recommendations.py` y `variable_types.py`: no exigen definiciones ni unidades para
  ofrecer análisis; sus bloqueos corresponden a validaciones reales (columnas inexistentes,
  tipos incompatibles, identificadores o fechas como medida, independencia en tesis).
  `recommendations.candidates_for` ya ofrecía descriptivo, Pearson, Welch t, Welch ANOVA y
  chi cuadrado para el caso reportado (cubierto por prueba). **No se relajó ninguna
  validación del backend**; el cambio está en las instrucciones y el contexto.

### D. Error al explicar los gráficos tras una ejecución con 8 figuras

Reproducido con un resultado descriptivo real del motor Python (4 variables numéricas,
4 histogramas y 4 diagramas de caja) y la pregunta «Respecto a los gráficos, podrías
explicar cada uno de ellos?». Causas, todas deterministas:

- `validate_descriptive_claims` solo aceptaba las cifras de `shape`, no las frecuencias y
  límites de los histogramas (`counts`, `edges`) ni los cuartiles, medias y atípicos de las
  cajas (`groups`). Explicar varias figuras citaba necesariamente esas cifras.
- Los porcentajes que definen un cuartil («el 50 % central», «el 25 % inferior») se
  trataban como afirmaciones numéricas sin respaldo.
- La expresión de números leía mal los separadores de miles: «9.669,2» se convertía en
  dos cifras y «24.2175» se cortaba en «24.217».
- `validate_chart_inventory` interpretaba «no hay gráficos de las variables categóricas»
  como negación de un gráfico existente.
- La corrección enviada al proveedor no indicaba qué cifra fallaba, así que la segunda
  generación repetía el error; el reintento del usuario volvía a fallar igual y el
  mensaje final era genérico.

Dos causas adicionales aparecieron en la validación en vivo y se reprodujeron después con
pruebas sintéticas:

- **Enrutamiento.** «compara los histogramas» y «hay atípicos en CGPA» no contienen las
  pistas de interpretación («explica», «interpreta»). `statistical_request` las tomaba
  como petición de un análisis nuevo; tras varios turnos, `requested_scope` respondía
  con una pregunta determinista de alcance («Indica qué producto adicional o cambio
  deseas…») sin consultar el resultado guardado.
- **Etapa sugerida.** Al responder «hay atípicos en CGPA», Gemini marcó
  `suggested_stage=proposal` sin propuestas. `validate_proposal_text` lo rechazó
  (`proposal_missing`), la corrección pidió una propuesta y la propuesta se rechazó por
  ser una consulta de resultados: 502 determinista.

### E. Terra seguía apareciendo como «Experimental»

- El catálogo `providers.py` devolvía `experimental: true`, que el frontend mostraba en
  el selector, el estado y la confirmación.
- El texto del evento de selección vive en la función SQL `record_provider_selection()`
  de la migración 007 («Terra (OpenAI), experimental, procesará…»). Por eso hace falta una
  migración nueva; las migraciones aplicadas no se editan.

## Cambios por área

### Backend

- `services/dataset_overview.py` (nuevo): resumen determinista del perfil ya calculado
  para la descripción inicial. Tamaño, duplicados, ausencias, constantes, posibles
  identificadores, columnas temporales, tipos en lenguaje llano y, por variable, rango,
  media, mediana, cuartiles, asimetría, posibles atípicos (1,5 RIC) y hasta 6 niveles
  frecuentes con conteo y porcentaje. Pasa por `safe_aggregate`, se acota a 14 000
  caracteres y nunca incluye filas, muestras ni valores de columnas identificadoras o
  sensibles. Si el contexto no cabe, se retira entero (`overview_omitted`), nunca provoca
  un 413.
- `profiling.py`: `numeric_summary` (mediana, cuartiles, atípicos, enteros y asimetría
  ajustada de Fisher-Pearson) para columnas numéricas no identificadoras ni temporales.
  Solo se envía dentro del resumen; `build_context` lo excluye de las columnas.
- `conversation.py`: añade el resumen en modo `understanding`; aplica
  `tidy_questions`; informa la categoría de un fallo de evidencia.
- `analysis_context.py`: `validate_overview_claims` exige que las cifras y porcentajes
  de la descripción procedan del resumen; la validación descriptiva acepta todas las
  cifras de los gráficos y los porcentajes de cuartiles; nueva lectura de números con
  separadores de miles; la corrección cita la cifra señalada («Cifra señalada: «…»»).
- `interpretation_guards.py`: la negación de gráficos se limita a variables graficadas;
  categoría propia `chart_inventory`.
- `analysis_context.saved_result_question` y `conversation.py`: con resultados guardados,
  una pregunta que se refiere a sus gráficos («los histogramas», «el gráfico 3») o a un
  rasgo descriptivo de una variable graficada («atípicos en CGPA») se trata como consulta
  del resultado, salvo que pida algo nuevo (generar, calcular, proponer, preparar un plan,
  contrastar, analizar, otro, nuevo…) o una comparación por grupos («entre», «por»,
  «según») sin referirse a un gráfico. El caso «Prepara un plan para una t de Welch que
  contraste el promedio de…» se detectó revisando los mensajes de las pruebas existentes
  (no llegó a hacer fallar ninguna) y quedó cubierto por una prueba específica.
  En esa consulta, una etapa `proposal` o una confirmación sin propuesta se normalizan;
  las afirmaciones textuales de propuestas listas se siguen rechazando.
- `planning_errors.py`: categorías `numeric_claim` y `chart_inventory` y
  `response_failure_detail`, que nombra la razón sin incluir datos.
- `gemini_schema.py`: `warnings` sale del transporte; `questions` describe que solo
  contiene preguntas bloqueantes. `reply_contract.py` descarta `warnings` del proveedor y
  `tidy_questions` elimina preguntas repetidas y deja como mucho una pregunta final fuera
  de las propuestas. Los avisos del servidor y los de las propuestas se conservan.
- `gemini.py` (`SYSTEM`, común a Gemini y Terra): estilo conversacional sin jerga ni
  listas de avisos; inferir significado, tipo, escala y niveles probables; supuestos de
  trabajo mencionados solo si cambian una conclusión; ofrecer todos los análisis
  razonables; estructura de la descripción inicial en cinco partes con una única pregunta
  final; relación con el contexto de tesis; explicación ordenada de varios gráficos.
  Se filtran del contexto los descargos genéricos de perfil y libro.
- `providers.py`, `openai_provider.py`, `.env.example`: sin «experimental».
  `OPENAI_TERRA_ENABLED`, la disponibilidad y la protección de rollback no cambian.

### Frontend

- `AssistantProviderSelector`, `types/chat.ts`: sin «Experimental» ni campo
  `experimental`.
- `lib/chat-text.ts` y `StatisticalChat`: `warnings` solo se muestran en propuestas de
  plan; una pregunta ya presente en la prosa no se repite (también en mensajes antiguos).
- Aviso «Información compartida» (`ChatComposer` y confirmación de proveedor): indica el
  resumen descriptivo agregado que se envía al adjuntar un dataset.

### Supabase

- `202612040010_terra_provider_message.sql`: reemplaza solo `record_provider_selection()`
  con el texto «Terra (OpenAI) procesará…». Exige 007 y 008 (`to_regprocedure`) y se
  rechaza completa si faltan. `security invoker`, `search_path` vacío, mismos permisos.
  No reescribe los mensajes históricos.

## Privacidad

El tipo de información compartida cambia: al adjuntar un dataset se envía un resumen
agregado (cuartiles, asimetría, posibles atípicos, duplicados y niveles frecuentes con
conteos, además de lo ya compartido). Sigue sin enviarse ninguna fila, muestra, imagen
ni valor de columnas identificadoras o sensibles; los niveles solo aparecen en las
columnas cuyo perfil ya los compartía. Se actualizaron los avisos del frontend y sus
pruebas.

## Comprobaciones ejecutadas

Todas se ejecutaron sobre el código final el 4 de diciembre de 2026.

| Área | Comando | Resultado |
| --- | --- | --- |
| Backend | `pytest` por módulo, un proceso por archivo (como la CI) | 38 módulos, 845 pruebas superadas, 1 omitida (evidencia local ausente), 0 fallos |
| Backend | `python scripts/check_analysis_quality.py` (ruff check y format) | Sin errores; 80 archivos con formato correcto |
| Backend | `pip check` | Sin dependencias rotas |
| Frontend | `npm run typecheck`, `npm run lint`, `npm run format:check` | Sin errores |
| Frontend | `npm test` | 12 archivos, 141 pruebas superadas |
| Frontend | `npm run test:deployment` | 2 superadas |
| Frontend | `npm run build` | Compilación correcta (aviso de fragmento > 500 kB) |
| Supabase | `npm test` (PGlite) | 7 superadas, incluida la migración 010 |

Pruebas sintéticas nuevas (`tests/test_assistant_natural.py`, 33 casos;
`provider-message.test.mjs`; prueba de chat en `chat.test.tsx`):

- (a) descripción inicial con resumen acotado y una sola pregunta final; privacidad del
  resumen; validación de sus cifras; el resumen nunca provoca 413;
- (b) esquema sin `warnings`; avisos del proveedor descartados; preguntas no repetidas en
  backend y frontend;
- (c) recomendaciones sin recortes por definiciones y contexto sin descargos genéricos;
- (d) 8 gráficos reales del motor explicados sin corrección; cuatro preguntas análogas
  aisladas y en secuencia; etapa `proposal` en una consulta de resultados; cifra
  inventada con categoría legible y reintento sin fallo repetido; lectura de números;
  negación de gráficos acotada; reconocedor de consultas frente a peticiones nuevas;
- (e) catálogo y selector sin «Experimental» y migración 010 con su protección.

Las pruebas de regresión de D (enrutamiento y etapa sugerida) se comprobaron fallando sin
la corrección y pasando con ella.

Nota operativa: al ejecutar cuatro módulos en paralelo en esta máquina, tres módulos
lentos fallaron de forma intermitente y pasaron aislados y en la ejecución secuencial. La
cifra anterior corresponde a la ejecución secuencial.

## Validación en vivo

Había claves locales de Gemini y Terra en `backend/.env` (no versionado), así que se
ejecutó una validación real el 4 de diciembre de 2026 con un script local no versionado.
Usó la aplicación FastAPI real con los proveedores configurados, almacenamiento en
memoria (sin Supabase remoto) y un CSV sintético de 400 filas con la estructura del caso
reportado (`Age`, `Current_semester`, `CGPA`, `Cost_without_study`, `Gender`,
`Living_style`, `Depression`). El resultado descriptivo de 8 gráficos lo calculó el motor
Python real.

**Primera pasada (antes de las dos correcciones de enrutamiento):** la descripción
inicial y las preguntas «Respecto a los gráficos, podrías explicar cada uno de ellos?»,
«explica el gráfico 3» y «qué dicen los diagramas de caja» respondieron 200 con ambos
proveedores. «compara los histogramas» recibió con ambos la pregunta determinista de
alcance, y «hay atípicos en CGPA» falló con Gemini (502 `semantic_validation`). Esas dos
causas se describen en D y se corrigieron con pruebas que fallan sin la corrección.

**Segunda pasada (con las correcciones de enrutamiento; la salvaguarda posterior de
peticiones nuevas solo restringe el reconocedor y las cinco preguntas siguen clasificadas
igual, según `test_saved_result_question_never_hides_a_new_request`):**

| Caso | Gemini | Terra |
| --- | --- | --- |
| Descripción inicial | 200 · 2 solicitudes (una corrección `numeric_claim`) | 200 · 1 solicitud |
| Explicar cada uno de los 8 gráficos | 200 · 1 | 200 · 1 |
| «explica el gráfico 3» | 200 · 1 | 200 · 1 |
| «qué dicen los diagramas de caja» | 200 · 1 | 200 · 1 |
| «hay atípicos en CGPA» | 200 · 1 | 200 · 1 |
| «compara los histogramas» | 200 · 2 (una corrección `numeric_claim`) | 200 · 1 |

En los 12 casos `warnings` y `questions` quedaron vacíos y la prosa tuvo como mucho una
pregunta. Las cifras citadas coinciden con el resumen y los gráficos guardados (por
ejemplo, mediana de `CGPA` 3,21; 21 posibles atípicos en `Cost_without_study`; límites
2,194 y 4,204 en `CGPA`). Las correcciones de Gemini son del validador numérico: la
primera generación citó una cifra ausente de la evidencia y la segunda se ajustó.

Observaciones de calidad:

- Terra siguió la estructura completa de la descripción: tabla por variable, calidad,
  direcciones de análisis y una pregunta final.
- Gemini (`gemini-3.5-flash-lite`) describió en un solo párrafo, sin tabla, y en una
  pasada omitió las direcciones de análisis.
- En «hay atípicos en CGPA», Gemini escribió las cifras con palabras («dos noventa y
  cuatro»). Las cifras escritas con palabras no pasan por el validador numérico: es un
  riesgo anterior a esta sesión y no se corrigió aquí.

**No validado en vivo:**

- el recorrido en el navegador;
- Supabase remoto (RLS, Storage) y la migración 010 aplicada en un entorno real;
- el modo tesis con contexto de investigación;
- libros de Excel;
- datasets reales de usuarios;
- la latencia en producción.

## Terra sin etiqueta «Experimental»

Retirar la etiqueta es una **decisión de producto del usuario**. La evidencia documentada
en [el cierre de validación de Terra](TERRA_VALIDATION_CLOSEOUT.md) sigue siendo limitada:
casos aislados de planificación, sin validación en producción. Esta sesión no amplía
esa evidencia más allá de la validación en vivo descrita arriba.

## Decisiones conservadas a propósito

- La revisión metodológica de tesis (`thesis_reviewable`, `methodology_confirmed`) sigue
  exigiendo confirmación antes de ejecutar.
- `recommendations` excluye columnas con marcadores ambiguos de ausencia
  (`ambiguous_missing`) hasta que se decida su tratamiento.
- Las comparaciones de `alternatives` mantienen «Independencia pendiente de verificar»
  en los campos del plan: es contenido del plan validado por el backend, no un aviso
  conversacional.
- Las tablas «Supuestos y advertencias» del motor no cambian (Sesión 2).

## Defectos fuera de alcance (no corregidos)

- `recommendations.candidates_for` no incluye Spearman entre sus candidatos, aunque el
  catálogo del motor y las alternativas automáticas sí lo ofrecen.
- `GEMINI_PLANNING` solo se envía a Gemini; Terra recibe `SYSTEM` sin esas reglas de
  planificación. Observación previa, sin cambio en esta sesión.
- `test_app.py::test_auth_required_and_client_cannot_assign_identity` devuelve 403 en
  lugar de 503 cuando se ejecuta en el mismo proceso que todos los módulos; pasa aislado,
  por módulo (como la CI) y en `develop`. Es un acoplamiento de estado entre pruebas
  anterior a esta sesión.
- Advertencia de dependencias: `fastapi.testclient` avisa de que `httpx` con
  `starlette.testclient` está obsoleto.
- `vite build` avisa de un fragmento mayor de 500 kB; no lo introduce esta sesión, que
  solo añade unas líneas de texto al frontend.

## Despliegue

1. Aplicar `supabase/migrations/202612040010_terra_provider_message.sql` una vez, después
   de 007 y 008. No se aplicó en ningún Supabase remoto durante esta sesión.
2. Publicar backend y frontend juntos: el frontend ya no espera el campo `experimental`
   y el backend ya no lo envía. Los resultados guardados no se regeneran; el resumen
   descriptivo se calcula sobre el perfil guardado (los cuartiles y la asimetría solo
   existen en archivos perfilados tras este cambio; en archivos antiguos el resumen
   incluye rango, media, niveles y calidad).
