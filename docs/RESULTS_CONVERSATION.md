# Conversación sobre resultados y revisión de pendientes

## Resultados en el chat

**Actualización (sesión de resultados narrados, ver [informe](SESION_RESULTADOS_NARRADOS_REPORT.md)):**
al terminar una ejecución completa o parcial, el chat muestra un mensaje del asistente que
explica los resultados en prosa, componente por componente y variable por variable, con las
tablas y los gráficos reales intercalados donde se comentan. El proveedor escribe marcadores
`{{tabla:N}}` / `{{grafico:N}}`; Statia los resuelve de forma determinista contra el resultado
guardado (el modelo nunca transcribe tablas ni imágenes). La explicación se valida (marcadores
existentes y sin repetir, todos los gráficos y al menos una tabla por componente calculado,
cifras contra la evidencia, sin negar gráficos ni copiar tablas), admite una corrección y se
guarda en `messages.metadata.narration` del evento de la ejecución: recargar muestra lo mismo
sin otra llamada. El bloque plegado «Detalle técnico y descargas» conserva ZIP, muestra,
supuestos, tablas no comentadas, recursos individuales y trazabilidad. Si la narración falla o
no hay proveedor, se conserva la tarjeta estructurada con un aviso y el botón «Explicar
resultados»; los resultados nunca dependen de la narración. Los resultados históricos no se
migran: muestran la tarjeta y el mismo botón para generar y guardar su explicación a petición.
El módulo Resultados no cambia.

El evento de ejecución carga el detalle privado y muestra los componentes, las tablas y los gráficos al abrir o recargar la conversación. El ZIP está en el detalle del módulo Resultados.

**Actualización (sesión del asistente natural, ver [informe](SESION_ASISTENTE_NATURAL_REPORT.md)):**
explicar todos los gráficos de una ejecución con varias figuras («podrías explicar cada
uno de ellos?», «explica el gráfico 3», «qué dicen los diagramas de caja», «compara los
histogramas») ya no falla: el validador numérico acepta las frecuencias y límites de los
histogramas, los cuartiles y atípicos de las cajas, los porcentajes que definen cuartiles
(«el 50 % central») y números con separador de miles. Si una cifra no procede de la
evidencia, la corrección indica cuál y el error final nombra la categoría sin datos.
Con resultados guardados, «compara los histogramas» o «hay atípicos en CGPA» se leen como
consulta del resultado (`saved_result_question`), no como petición de un análisis nuevo,
salvo que el texto pida generar, calcular, proponer u otro análisis.

**Actualización (sesión de interpretación):** el inventario `charts` de cada componente
acompaña cualquier pregunta sobre el resultado («Puedes explicarme los resultados»),
no solo las que mencionan «gráfico». Cada entrada incluye el descriptor `shape`
(ver [motor](STATISTICAL_ENGINE.md)). Un resultado guardado antes del descriptor lleva
`shape_missing`: el gráfico existe, pero no se registró su forma. No se regenera: los
resultados son inmutables y la consulta no solicita el motor Python ni descarga
originales. Un gráfico con variables potencialmente identificadoras aparece como
`omitted`. Las instrucciones comunes de Gemini y Terra prohíben negar un gráfico
inventariado e inventar patrones, y `validate_chart_inventory` rechaza esas negaciones
para pedir una corrección. Las cifras de `shape` pueden citarse sin falsos rechazos del
validador numérico.

«Necesito que me expliques los gráficos» consulta la ejecución guardada. Se puede identificar una ejecución por su UUID, por título o por orden. Para la consulta visual el proveedor recibe agregados y descripciones del gráfico. El histograma conserva límites y frecuencias, la caja conserva grupos, media, mediana y cuartiles, y la dispersión conserva los ejes y el tamaño representado. Las coordenadas individuales de la dispersión permanecen privadas. Para gráficos históricos, el chat identifica los metadatos disponibles. La consulta preserva la preparación y su clave de reintento.

## Causas confirmadas

`process_turn` enviaba todos los mensajes de preparaciones NEEDS_CLARIFICATION, BLOCKED_UNCERTAINTY o PARTIALLY_READY a `preparation_turn`. Un texto ajeno a las opciones se trataba como respuesta metodológica inválida; con preguntas vacías podía repetir el resumen de preparación. Además, `saved_results_context` excluía deliberadamente frecuencias y limitaba tablas numéricas: faltaban agregados categóricos ya calculados. En el frontend, «Revisar componentes pendientes» invocaba `prepare_execution` mediante `onContinue`.

## Enrutamiento y conservación

Las acciones estructuradas conservan prioridad. `preparation_message_route` reconoce respuestas de la pregunta activa; «No lo sé» repetido puede conservar una incertidumbre ya registrada. El resto de las consultas sigue al asistente conversacional. Las respuestas breves ambiguas reciben una pregunta de intención, sin resolver supuestos. Preguntar qué significa independencia ya no equivale a declarar independencia desconocida; delegar la elección del análisis tampoco contesta una pregunta metodológica.

La aplicación reutiliza Gemini para comprender las preguntas libres; no introduce un clasificador basado exclusivamente en palabras clave para toda la conversación. Las pistas de interpretación/revisión y el detector existente de solicitudes estadísticas protegen la finalidad. En modo de consulta se rechazan propuestas o cambios de finalidad, se conserva etapa/título/objetivo y no se modifica la preparación. El mismo enrutamiento determina cuándo hace falta el bloqueo del motor: consultar resultados no solicita Python ni ese bloqueo.

## Contexto de resultados guardados

Se reutiliza `saved_results_context`, siempre filtrado por proyecto y conversación autenticados. Incluye hasta tres ejecuciones completas, parciales o fallidas, estados por componente, motivos, supuestos, estadísticas, agrupación calculada y tablas agregadas. Una ejecución fallida sin resultado aporta su error, sin cifras. Se puede identificar una ejecución por UUID o solicitar el primer resultado; esto no amplía el acceso entre proyectos.

Se incluyen frecuencias y porcentajes efectivamente calculados, además de medias, medianas y dispersión. Los nombres sensibles, identificadores reconocibles y agrupaciones identificadoras se excluyen o reducen; no se envían observaciones originales. En consultas de resultados, el inventario de archivos se reduce a referencias y tipos, sin muestras ni estadísticas de perfil que pudieran confundirse con el análisis ejecutado.

Los límites son explícitos: hasta ocho componentes, seis tablas por componente, doce filas cuantitativas o veinte de frecuencias por tabla, veinte categorías y 16 000 caracteres de contexto agregado. Se indican omisiones; el contexto completo también respeta `gemini_context_chars`. Si no está disponible una tabla conjunta por grupo, no se permite deducirla de frecuencias marginales ni inventar un cálculo. Los hashes y las referencias de continuidad mantienen la procedencia entre ejecuciones.

Se conserva la validación inferencial y se amplía a formas explícitas de cifras descriptivas y porcentajes, con redondeo y notación científica. Se rechazan afirmaciones de significación/causalidad sobre un contexto exclusivamente descriptivo. Estas comprobaciones y las instrucciones del proveedor no constituyen una verificación semántica universal de toda frase natural; si faltan agregados, el asistente debe reconocerlo y consultar los recursos guardados antes de proponer recalcular.

## Revisión de componentes

`AnalysisResultCard` abre/cierra `PendingComponentsReview` con estado local. Reutiliza `ComponentStates`, el resultado ya cargado y las aclaraciones de la preparación actual/archivada. Muestra métodos, variables, bloqueos y respuestas registradas. Abrir detalles no envía turnos, no llama a Gemini, no ejecuta Python ni duplica resultados. Los registros históricos sin estados completos muestran una advertencia compatible, sin inventar la causa del bloqueo.

Seleccionar otra respuesta solo modifica un borrador local. **Guardar respuesta y preparar pendientes** envía la aclaración estructurada; **Volver a preparar componentes pendientes** inicia la preparación explícita. El backend revalida datos/decisiones y conserva componentes completados compatibles. Calcular los pendientes sigue necesitando confirmación posterior. Una aclaración histórica que no está en la preparación vigente requiere volver a preparar, en lugar de enviar una respuesta obsoleta.

El encabezado usa `latest_analysis_run`, un resumen de solo lectura, para distinguir parcial, completado, calculando o fallo. Sin ejecuciones mantiene los estados de preparación/plan existentes. No se modifican mensajes históricos, cronología, scroll ni compositor. No hay migración SQL nueva ni cambios de fórmulas, motor, originales, Auth, RLS, recursos o ZIP.

## Resultados sobre vistas derivadas

Cuando un resultado se calculó sobre una vista (hojas apiladas, unidas o pareadas),
`result.files[].view` conserva su traza agregada: tipo, hojas, clave, tipo de unión,
cardinalidad, filas por hoja, filas emparejadas, filas fuera del análisis, filas resultantes
y cobertura. `analysis_context.result_files` la pasa (con una descripción determinista) al
contexto de consultas y de narración; nunca incluye filas ni valores de claves. La primera
parte de la narración debe explicar la unión (`narration_source`) y ninguna frase que hable
de ella puede citar conteos de filas que no estén guardados. Si tras la corrección el
proveedor sigue sin mencionarla, se antepone la frase de la traza (`repaired: source_note`).
El detalle técnico de la tarjeta y `resumen.md` («Fuente de datos») muestran la misma traza.

## Validación y límites externos

Regresiones con datos genéricos: consultas consecutivas tras un parcial y durante una revisión con aclaración activa, frecuencia/mediana/dispersión, incertidumbre, respuestas explícitas, rechazo de números inventados, privacidad, fallos y selección de resultados antiguos. Las pruebas HTTP usan rutas y cálculo reales con Auth/REST/Storage y proveedor controlados. Las pruebas UI verifican que revisar no envía `prepare_execution`, que editar requiere guardar explícitamente y que el encabezado parcial persiste al remontar.

Integración HTTP adicional con **Gemini real** y datos sintéticos agregados: explicó medias/frecuencias por grupo, desviación estándar y el bloqueo de Pearson en tres consultas consecutivas. Finalidad y preparación quedaron idénticas; se conservó una ejecución y no aumentaron las descargas de originales. El primer intento recibió HTTP 503 del proveedor y conservó igualmente el estado. Auth/REST/Storage fueron dobles locales: no acredita Supabase remoto autenticado.

La herramienta de navegador no estuvo disponible: la conexión falló tanto al abrir como al reiniciar. No se atribuye una prueba visual nueva ni se reutilizan capturas anteriores como evidencia de esta corrección. Queda repetir en navegador autenticado con el chat real: preguntar por el parcial, abrir/cerrar pendientes sin mensajes nuevos, guardar una respuesta explícitamente, revalidar y confirmar la ejecución posterior. Los archivos y servidores temporales de QA se retiraron.

Archivos principales: `backend/app/services/conversation.py`, `execution_preparation.py`, `analysis_context.py`, `gemini.py`, `backend/app/api/chat.py`; `AnalysisResultCard.tsx`, `PendingComponentsReview.tsx`, `StatisticalChat.tsx`, tipos, estilos y regresiones. Los comandos y resultados finales se registran en `VALIDATION.md`.
