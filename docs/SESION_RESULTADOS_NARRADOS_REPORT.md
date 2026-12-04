# Sesión: resultados estadísticos narrados en el chat

Rama `feat/resultados-narrados-en-chat`, creada desde `develop` en `2f128d1` (fusión del
PR #19). Terra y Gemini solo redactan la explicación. Las cifras, las tablas y los gráficos
siguen procediendo del motor Python determinista, que **no se modificó**, igual que el
contrato de `analysis_runs.result`. No hay migraciones, variables de entorno ni dependencias
nuevas.

## Diagnóstico

### A. Resultados presentados como formulario

- Al terminar una ejecución, `finish_analysis_run` inserta un evento con el `summary` del
  motor («1 de 1 componentes del plan completados…») y el chat solo pintaba
  `AnalysisResultCard`: encabezados, tablas y gráficos sin explicación. Ningún proveedor
  intervenía hasta que el usuario preguntaba por los resultados.
- Explicar los resultados ya era posible, pero solo como respuesta a una pregunta posterior
  (`saved_result_question`). Esa respuesta no podía mostrar tablas ni figuras en su sitio y
  no quedaba asociada a la ejecución.

### B. Botón «Comprender archivos con {proveedor}» tras la descripción inicial

- Se refutó la hipótesis de `conversation.py:373`: esa rama solo afecta a la evidencia
  documental temática, no a la etapa ni al botón.
- Causa real: el botón se mostraba siempre que hubiera perfiles y la etapa fuera
  `upload_dataset`, `understanding` o `upload_instrument`. Tras describir los archivos la
  etapa sigue en `understanding`. El texto «Volver a comprender» dependía de
  `stage_data.context_summary`, que solo existe si el modelo lo devuelve. Nada registraba
  qué archivos se habían comprendido.

## Diseño elegido y por qué

**Narración guardada en el evento de la ejecución.** La explicación se guarda en
`messages.metadata.narration` del mensaje `event` que ya crea `finish_analysis_run`
(`metadata.analysis_run_id`). Motivos:

- No requiere migración. RLS `messages_owner` y el `grant update` de `authenticated` ya
  permiten actualizar `metadata` con el JWT del usuario. El trigger `protect_chat_parent`
  solo impide cambiar la pertenencia. No se usan credenciales administrativas.
- El resultado (`analysis_runs.result`) permanece inmutable. La narración es una capa de
  presentación que puede faltar o fallar sin afectar a los resultados, las exportaciones ni
  el módulo Resultados.
- Recargar la conversación muestra la misma explicación sin otra llamada al proveedor.

**Marcadores resueltos por Statia.** El proveedor escribe `{{tabla:N}}` y `{{grafico:N}}`
en una línea propia. `marker_catalog` numera de forma global y determinista las tablas y
los gráficos del resultado, y guarda en la narración el mapa con tipo, componente,
índice o nombre, leyenda y texto alternativo descriptivo (por ejemplo «Histograma.
Distribución de X. Eje horizontal: …»). El frontend sustituye cada marcador por la tabla o
la figura real del resultado guardado. El modelo nunca transcribe cifras tabulares ni
imágenes.

**Partes secuenciales.** `plan_parts` agrupa componentes consecutivos en partes de como
mucho 8 gráficos, 3 componentes y 14 000 caracteres de contexto agregado, el mismo
límite práctico que `saved_results_context`. Cada `POST .../narration` genera y guarda
la siguiente parte pendiente. El frontend repite la llamada (máximo 8) y muestra «Redactando
la explicación de los resultados… (parte x de y)». Las cifras medidas que justifican estos
límites están en «Validación en vivo».

**Validación.** `assess_narration` exige lo siguiente:

- marcadores existentes, de esta parte y sin repetir;
- cada gráfico de la parte exactamente una vez, y al menos una tabla por componente
  calculado;
- ninguna tabla en Markdown ni imagen;
- cifras respaldadas: reutiliza `validate_numeric_claims` y los validadores descriptivos;
- ningún gráfico negado ni inventado: reutiliza `validate_explanation` y
  `validate_chart_inventory`;
- honestidad sobre los componentes fallidos o pendientes;
- prosa suficiente (50 palabras por componente calculado y 10 por gráfico) y, en la última
  parte, una pregunta de cierre.

Las nuevas categorías son `narration_marker`, `narration_coverage`, `narration_content`,
`narration_closing`, `narration_duplicate` y `narration_inline` (marcador dentro de una
frase).
Hay una sola corrección con el motivo concreto. Si vuelve a fallar, solo se completan de
forma determinista los marcadores ausentes (antes de la pregunta de cierre) y las notas de
componentes fallidos, más una pregunta de cierre fija si faltaba, y se eliminan los
marcadores repetidos o se colocan tras su párrafo los que siguen dentro de una frase; todo
se registra en `repaired`. Cualquier otro incumplimiento responde
502 con `X-Statia-Error: narration_validation` y no guarda nada.

**Concurrencia.** El PATCH es condicional (`metadata->narration=is.null` o
`metadata->narration->>parts_done=eq.N`). Una carrera perdida relee y devuelve lo guardado.
`app.state.narrating` responde 409 a una segunda redacción simultánea de la misma ejecución
en el mismo proceso. Con varios workers podría haber una llamada duplicada al proveedor,
pero nunca una escritura duplicada.

**Instrucciones equivalentes.** Hay un único párrafo en `SYSTEM`, que comparten Gemini y
Terra (`openai_provider` lo importa). Se activa con `result_narration` en el contexto: prosa
por componente y variable, términos definidos la primera vez (`defined_terms` evita
repetirlos entre partes), advertencias integradas, supuestos verificados en lenguaje llano,
introducción solo en la primera parte y una única pregunta de cierre en la última.

**Privacidad.** Se envía solo `component_context`: el mismo agregado que las consultas de
resultados, con `safe_aggregate`, tablas recortadas y descriptores de gráficos. Nunca se
envían filas, imágenes ni coordenadas individuales. Los avisos «Información compartida con
…» del compositor y del selector de proveedor lo indican.

**Comprensión de archivos.** Al terminar un turno `understanding` con datasets,
`process_turn` guarda `stage_data.understood_files` (firmas `id:hoja`). El chat oculta el
botón si todos los archivos y hojas actuales ya se comprendieron. Lo muestra como secundario
(«Volver a comprender archivos con …») si cambió algún archivo u hoja. Las conversaciones
antiguas sin registro que ya tienen una descripción (`interaction_mode: understanding`)
tampoco lo muestran. No cambian los flujos de reutilización (`adding_reuse_context`,
`awaiting_reuse_update`) ni los de instrumentos.

## Cambios por área

- **Backend**:
  - `services/result_narration.py` (nuevo).
  - Ruta `POST /projects/{p}/analysis-runs/{run}/narration` en `api/analysis.py`.
  - Modelos `NarrationMarker`, `NarrationPart`, `ResultNarration` y `NarrationView`.
  - En `analysis_context.py` se extrajeron `component_context`, `artifact_names`,
    `component_states_context` y `compact_summary` sin cambiar el comportamiento de
    `saved_results_context`.
  - `SupabaseStore.update` admite filtros con operador.
  - Nuevas categorías en `planning_errors`, párrafo de `SYSTEM` y `understood_files` en
    `conversation.py`.
- **Frontend**:
  - `NarratedResult.tsx` (mensaje del asistente con procedencia, prosa, recursos
    intercalados y el bloque plegado «Detalle técnico y descargas»).
  - `ResultParts.tsx`, extraído de `AnalysisResultCard` sin cambiar su salida.
  - `lib/narration.ts` y `NarrationMarkdown` en `ChatMarkdown.tsx` (Markdown seguro, sin
    `dangerouslySetInnerHTML`).
  - En `StatisticalChat.tsx`: narración automática tras ejecutar, botón «Explicar
    resultados» / «Continuar la explicación», aviso de fallo y lógica del botón de
    comprensión.
  - Estilos responsivos: tablas con desplazamiento horizontal y figuras al ancho disponible
    en móvil.
- **Sin cambios**: motor estadístico, persistencia de resultados, módulo Resultados, ZIP,
  Auth, RLS, migraciones y variables de entorno.

## Degradación explícita

- Sin proveedor configurado o con el proveedor caído: 503 en español del propio proveedor.
  El chat conserva la tarjeta estructurada y muestra «No se pudo redactar la explicación…»
  con el botón «Explicar resultados». Nunca se simula una narración.
- La validación falla dos veces y no es reparable: 502 `narration_validation` con la
  categoría y sin datos. Se ve igual: tarjeta, aviso y reintento.
- Tiempo máximo de 150 s por parte: 504 con un mensaje en español.
- Las ejecuciones totalmente fallidas no se narran; muestran la tarjeta actual. Las
  parciales sí se narran, explicando lo que no se calculó, y conservan «Revisar componentes
  pendientes».
- Resultados históricos: no se migran. Muestran la tarjeta y «Explicar resultados», que
  genera y guarda la explicación a petición.

## Pruebas reales

**Backend**: `tests/test_result_narration.py` tiene 28 pruebas. Usan resultados reales del motor
Python sobre HTTP (un descriptivo con 8 gráficos y un t de Welch) y dobles de Auth/REST/Storage y
del proveedor. Cubren:

- el catálogo de marcadores y las partes;
- que Gemini y Terra comparten las instrucciones;
- el guardado y la recarga sin una segunda llamada;
- la corrección numérica;
- los marcadores inexistentes, las tablas Markdown, las imágenes, la negación de gráficos y los
  duplicados;
- la reparación de gráficos ausentes, de marcadores repetidos y del cierre;
- los marcadores dentro de una frase: se pide corrección y, solo si persisten, se colocan
  tras su párrafo;
- los límites del intervalo de la media, que ya no se leen como la media;
- la prosa insuficiente y el redondeo de cifras;
- el 503 sin proveedor configurado y el fallo con reintento;
- que el histórico no se narra sin petición;
- el guardado concurrente y el 409 por solicitud simultánea;
- dos partes, la honestidad en parciales y las cifras de Welch contra el motor;
- la ausencia de resultado;
- `understood_files`.

**Frontend**: en `chat.test.tsx` hay 7 pruebas nuevas. Cubren:

- la vista narrada con prosa, tabla insertada, figura con texto alternativo y leyenda, «Ampliar
  gráfico» y el detalle plegado, sin la línea fija «componentes del plan completados»;
- un resultado histórico con «Explicar resultados»;
- el fallo que conserva la tarjeta y el botón sin simular texto;
- la narración automática en dos partes tras ejecutar;
- el botón de comprensión: visible antes, oculto después, «Volver a comprender» como acción
  secundaria con un archivo nuevo y oculto en conversaciones antiguas ya descritas.

Verificaciones finales sobre el código entregado:

- `python scripts/check_analysis_quality.py` (ruff check y format, incluidos los archivos
  nuevos): sin errores.
- pytest módulo por módulo, como en CI: 39 de 39 módulos en verde, 872 pruebas aprobadas y 1
  omitida que ya existía. Tras las últimas correcciones, que tocan el validador compartido, se
  repitieron con el código final `test_result_narration` (28) y los módulos que lo ejercitan:
  `test_analysis_api`, `test_assistant_natural`, `test_automatic_preparation`,
  `test_chart_shape`, `test_direct_conversation`, `test_planning`, `test_planning_stability`,
  `test_provider_selection` y `test_result_conversation`. Todos pasan.
- `pip check`: «No broken requirements found».
- Frontend: `typecheck`, `lint`, `format:check`, `test:deployment`, `npm test` (12 archivos,
  148 pruebas) y `build`, todos con código 0.
- Supabase: sin migraciones nuevas, así que no se ejecutó `npm test` de `supabase/`.

## Validación en vivo

Script local no versionado. Llama a Terra (`OPENAI_MODEL` configurado) y a Gemini
(`GEMINI_MODEL`) reales sobre resultados reales del motor con los datos sintéticos de las
pruebas. Auth/REST/Storage son dobles en memoria y el contexto es el mismo que en producción.
Los tamaños de contexto son los caracteres JSON del contexto enviado y los tiempos son los de
la llamada al proveedor.

**Primera ronda (código inicial)**: las cuatro explicaciones se guardaron al primer intento,
pero revelaron dos defectos que las pruebas con proveedor controlado no detectaban:

- **Gemini devolvió para el Welch solo los marcadores**, sin explicar cifras ni cerrar (255
  caracteres), y la validación lo aceptó. Ahora se exige un mínimo de prosa (50 palabras por
  componente calculado y 10 por gráfico, categoría `narration_content`, no reparable) y una
  pregunta de cierre en la última parte (`narration_closing`). Si sigue faltando tras la
  corrección, se añade una pregunta fija y se registra en `repaired: ["closing"]`. Las
  instrucciones piden comentar cada marcador en prosa.
- **Cifras sin redondear** («t = −1.5491933384829668», «2.9475000000000002»): el contexto
  pasaba los flotantes del motor tal cual. `tidy_numbers` redondea solo el contexto de la
  narración (al menos 4 cifras significativas y 2 decimales). El resultado guardado, el motor y
  `saved_results_context` no cambian.

**Segunda ronda (código corregido)**:

| Proveedor | Caso | Contexto | Tiempo | Intentos | Resultado |
|---|---|---|---|---|---|
| Terra | Descriptivo, 4 variables, 8 gráficos | 8 196 | 24,1 s | 1 | 589 palabras, 9 marcadores en orden |
| Terra | t de Welch | 5 464 | 18,5 s + 13,4 s | 2 (`numeric_claim` corregido) | 344 palabras |
| Gemini | Descriptivo, 8 gráficos | 8 196 | 16,8 s | 1 | 254 palabras |
| Gemini | t de Welch | 5 464 | 15,4 s | 1 | 291 palabras, t, p, IC y d/g explicados |

En los ocho casos de las dos rondas, volver a pedir la explicación devolvió la misma
narración sin llamar al proveedor. Ninguna explicación de la segunda ronda contiene números de
más de 5 decimales, tablas copiadas ni imágenes.

**Tercer defecto, un falso positivo del validador existente**: en un reintento, Gemini
escribió «intervalo de confianza para la media de 6.32 a 6.98», que es correcto.
`validate_descriptive_claims` lo leía como «la media es 6.32» y lo rechazó dos veces. Ahora,
cuando la medida es el objeto de un intervalo o de un error estándar, la cifra se comprueba
contra las cifras guardadas de la tabla y no contra la media; sigue validándose. En ese caso
Gemini también repetía `{{tabla:2}}` al hablar de cada variable y colocaba marcadores dentro
de las frases. Por eso, tras la corrección, se eliminan las repeticiones (se conserva la
primera). Además, un marcador dentro de una frase («representado en {{grafico:11}} y
{{grafico:12}}») pide una corrección. Moverlo directamente dejaba «representado en y», como se
vio en vivo; solo si persiste tras la corrección se coloca después del párrafo.

**Dos partes (16 gráficos)**: es un resultado artificial que duplica el componente descriptivo
real para superar el límite de 8 gráficos por parte.

- **Terra**: dos solicitudes de 26,3 s y 20,2 s, con contextos de 8 209 y 8 362 caracteres. La
  primera parte (624 palabras) introduce y no cierra. La segunda (396 palabras) continúa sin
  saludar, usa los marcadores 9 a 16 y cierra con una pregunta.
- **Gemini**: la primera parte se guardó tras una corrección de marcadores (8,4 s + 4,2 s). La
  segunda recibió un **HTTP 503 real de Gemini** («El servicio Gemini está temporalmente no
  disponible…»). Así quedó comprobada en vivo la degradación: la parte 1 permanece guardada y
  el chat ofrece «Continuar la explicación».

  Después hubo varios intentos con 503 seguidos y dos con 502 justificados: en uno, el falso
  positivo del validador; en otro, marcadores repetidos y fuera de su parte. En ambos casos se
  conservaron la parte 1 y la tarjeta. Las causas se corrigieron y se describen a
  continuación.

**Ronda final (código entregado, los seis casos con ambos proveedores)**:

| Proveedor | Caso | Contexto por parte | Tiempo por solicitud | Intentos | Palabras |
|---|---|---|---|---|---|
| Terra | Descriptivo, 8 gráficos | 8 196 | 27,1 s | 1 | 563 |
| Terra | t de Welch | 5 464 | 17,0 s | 1 | 333 |
| Terra | Dos partes, 16 gráficos | 8 209 / 8 349 | 25,6 s / 20,1 s | 1 / 1 | 534 / 416 |
| Gemini | Descriptivo, 8 gráficos | 8 196 | 4,5 s | 1 | 463 |
| Gemini | t de Welch | 5 464 | 23,0 s | 2 (`narration_closing`, `narration_inline`) | 241 |
| Gemini | Dos partes, 16 gráficos | 8 209 / 8 323 | 9,4 s / 12,1 s | 2 / 2 (`narration_inline`) | 264 / 244 |

Todas las explicaciones se guardaron sin reparaciones deterministas (`repaired` vacío):
Gemini corrigió por sí mismo los marcadores dentro de frases y el cierre ausente. En todos los
casos la recarga devolvió la misma narración sin otra llamada al proveedor. Ninguna explicación
contiene marcadores dentro de frases, números de más de 5 decimales ni huecos como «en y».
La primera parte de cada caso de dos partes no cierra con pregunta y la última sí.

**Justificación de las partes**: las explicaciones de 8 gráficos usan unos 8 200 caracteres de
contexto. Cada solicitud tarda entre 4 y 27 s, incluida como mucho una corrección. Esto queda muy por debajo del
presupuesto de 65 s por generación de Gemini, de los 150 s por solicitud y de los 14 000
caracteres de `PART_CONTEXT_CHARS`. Con 16 gráficos en una sola llamada el contexto se
duplicaría y la salida superaría con facilidad los 12 000 caracteres de `AssistantReply`
(Terra escribió unas 1 000 palabras en total para las dos partes). Por eso cada parte incluye
como mucho 8 gráficos, y una corrección o un 503 solo repiten esa parte.

## Límites y validaciones pendientes

- **Navegador**: no se validó en el navegador con Supabase autenticado. Los puertos 8001 y
  5174 estaban ocupados por un uvicorn y un Vite que esta sesión no arrancó, y no se
  detuvieron procesos ajenos. Además, el inicio de sesión real requiere credenciales del
  usuario. Queda pendiente ejecutar en la aplicación real un descriptivo con varios
  gráficos y un Welch, y comprobar:
  - la prosa con figuras, «Ampliar gráfico» y el detalle plegado;
  - la recarga;
  - «Explicar resultados» en un resultado histórico;
  - el uso en un móvil de 375 px;
  - la lectura con lector de pantalla del texto alternativo.
- **PATCH condicional**: el PATCH con filtros `->>` / `is.null` de PostgREST solo se probó
  con un doble en memoria. Falta confirmarlo contra el Supabase remoto.
- **Varios workers**: el bloqueo por ejecución es local al proceso. Con varios workers, la
  concurrencia depende del PATCH condicional.

## Defectos fuera de alcance

- **Procesos ajenos en los puertos de desarrollo**: un uvicorn en 8001 y un Vite en 5174 que
  esta sesión no arrancó (iniciados a las 04:42). No se detuvieron. Conviene cerrarlos antes de
  la validación en el navegador.
- **Cifras sin redondear en los descriptores de los gráficos**: los descriptores `shape` y
  `groups` del motor (`statistics/chart_shape.py`) guardan flotantes sin redondear, por ejemplo
  `2.9475000000000002`. La narración ya los redondea en su contexto, pero las consultas de
  resultados (`saved_results_context`) siguen enviándolos tal cual. No se modificó porque
  pertenece al motor y a otro flujo.
- **Espacios iniciales en párrafos de Gemini**: Gemini a veces deja un espacio al inicio de un
  párrafo después de un marcador. El Markdown lo ignora al pintar, así que no tiene efecto
  visible.
