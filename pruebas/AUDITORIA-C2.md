# Auditoría de criterios de C2

Texto de referencia en `develop` (`58a294f`). Evidencia previa a la auditoría en `8d4b731`. Se verificó el orden y el texto literal en los 34 casos repetidos. El estado se calcula con los criterios de referencia. Las comprobaciones adicionales aparecen aparte en cada ficha.

## Cierre posterior

Las tablas de abajo describen el momento de la auditoría. Después se completó lo pendiente:

| Caso | Cómo quedó | Cómo se comprobó |
| --- | --- | --- |
| 3.21 | PASE | Petición nueva a Storage sin caché y API en 404; la URL ya consultada sigue en la caché del CDN. |
| 4.2 | PASE | Histograma observado en el chat publicado. |
| 4.14 | PASE | Hoja2 observada antes y después de recargar. |
| 4.21 | PASE | Comprobaciones completas; la celda se compara ignorando solo el salto de línea final que el cuaderno quita. |
| 4.23 | PASE | Navegación y estado vacío observados con sesión. |
| 5 | PASE | Análisis nuevo de 4.2. |
| 5.6 | FALLA | El contraste de solo tabla no colocó la tabla en la respuesta. |

## Criterios corregidos

| Caso | Redacción o alcance previo en C2 | Criterio de develop restaurado | Estado | Evidencia |
| --- | --- | --- | --- | --- |
| 2.20 | Contexto conserva el título y el chat lo usa | Contexto conserva el título guardado y el chat lo usa como referencia | Comprobado | El título se leyó del Contexto guardado y apareció en la respuesta. |
| 2.20 | La tabla declara 58 válidos y 2 perdidos | La tabla declara las 58 observaciones válidas y los 2 perdidos | Comprobado | La tabla de Terra declaró 58 válidos y 2 perdidos. |
| 2.20 | El listado y el manifiesto persistido guardan 58 usados y 2 excluidos | El registro guardado del análisis lleva el número válido de observaciones | Comprobado | El listado y el manifiesto guardaron 58 usados y 2 excluidos. |
| 3.14 | No hay perfil con filas inexistentes ni archivo asociado | No genera un perfil con filas inexistentes | Comprobado | El rechazo fue previo y el listado del proyecto quedó vacío. |
| 3.21 | Se exigía denegar el acceso con la misma URL ya consultada. | La API confirma la eliminación y el objeto deja de leerse | Incumplido | Ajuste autorizado: petición nueva a Storage sin caché y descarga de FastAPI en 404. La URL consultada antes del borrado se conserva como diagnóstico. Incumplido: La API confirma la eliminación y el objeto deja de leerse. Storage respondió 200 al pedir la misma URL después del borrado; la API respondió 404. |
| 4.2 | La respuesta incluye una tabla respaldada por el análisis | La respuesta incluye una tabla respaldada | Comprobado | La respuesta tenía marcador de tabla y el manifiesto recuperado contenía la tabla. |
| 4.2 | La media esperada es 25 con cuatro observaciones y dos excluidas | La media es la esperada (25 con 4 observaciones) | Comprobado | El manifiesto registró media 25 y cuatro observaciones. |
| 4.2 | El chat referencia un histograma servido como PNG | Se muestra el histograma | Pendiente | Se comprobó el marcador y la entrega del PNG por API. Faltó observar el histograma en la interfaz. |
| 4.2 | El ZIP contiene CSV con datos, PNG y resumen concordante | El ZIP contiene CSV, PNG y resumen | Comprobado | El ZIP descargado contenía CSV con datos, PNG y resumen. |
| 4.14 | Cada hoja devuelve sus propias tres filas y la segunda conserva la misma página al volver a solicitarla | La segunda hoja se puede consultar antes de recargar | Pendiente | La respuesta de la API permite comparar las hojas. Falta abrir Hoja2 en el navegador. |
| 4.14 | Cada hoja devuelve sus propias tres filas y la segunda conserva la misma página al volver a solicitarla | La segunda hoja se puede consultar después de recargar | Pendiente | Volver a pedir la página por API no comprueba recargar la interfaz. |
| 4.14 | La descarga conserva exactamente el original | La descarga conserva el original exacto | Comprobado | La descarga por API coincide byte a byte con el XLS original. |
| 4.21 | La celda conserva literalmente el código de Notebooks | La celda coincide con el código guardado, retirando solo %%analisis 1 | Pendiente | La comparación aplicó strip() y eliminó espacios además del prefijo. No demuestra identidad literal. |
| 4.21 | Detalle y descarga tienen cabeceras privadas, MIME y nombre esperados | Detalle y descarga llevan cabeceras privadas, MIME y adjunto correctos | Pendiente | Se comprobaron las cabeceras privadas, el MIME y la presencia de attachment. Faltó el nombre exacto del adjunto. |
| 4.21 | Chat y Resultados no devuelven código; el cuaderno omite salidas, archivos y credenciales | Las celdas no tienen salidas | Comprobado | El arnés comprobó outputs vacíos en todas las celdas. |
| 4.21 | Chat y Resultados no devuelven código; el cuaderno omite salidas, archivos y credenciales | El archivo no lleva datos, claves, correos ni identificadores de cuenta o proyecto | Pendiente | El arnés buscó algunos formatos de claves y el CSV literal. Faltó comprobar correos, identificadores y otras representaciones de los datos. |
| 4.21 | El análisis del listado, chat y Resultados se conserva en Notebooks | Resultados y Notebooks muestran las mismas cifras | Comprobado | El detalle de Resultados y el de Notebooks devolvieron el mismo manifiesto con la media y el n. |
| 4.21 | Chat y Resultados no devuelven código; el cuaderno omite salidas, archivos y credenciales | Chat y Resultados no devuelven código | Pendiente | Se revisó el campo code en el listado, detalle y análisis del chat. No se comprobó el contenido completo de las respuestas. |
| 4.23 | La vista del proyecto vacío muestra el estado vacío en el navegador autenticado | Con sesión muestra navegación y estado vacío | Pendiente | La API autenticada devolvió lista vacía. Falta observar módulos y estado vacío en el navegador con sesión. |
| 4.23 | Sin sesión, el navegador va a /login y la API devuelve 401 | Sin sesión redirige al acceso | Comprobado | La navegación anónima a Notebooks terminó en /login. |
| 4.23 | Sin sesión, el navegador va a /login y la API devuelve 401 | La API deniega sin credencial | Comprobado | GET /notebooks sin credencial devolvió 401. |
| 4.23 | Omitido | No se gasta ningún turno | Comprobado | La ejecución de 4.23 consistió en lecturas y navegación. No se envió ningún turno. |
| 5 | La respuesta se recupera con el análisis de Terra enlazado | El turno real de 4.2 completa | Comprobado | El sondeo de 4.2 llegó a completed y se recuperó su respuesta. |
| 5 | El manifiesto recuperado contiene tablas, histograma y conteos válidos | El resultado de Code Interpreter pasa por el manifiesto y queda persistido en Supabase | Comprobado | La respuesta calculada quedó vinculada al análisis recuperado de Supabase; su detalle incluyó el manifiesto con tabla, gráfico y conteos. |
| 5 | La respuesta se recupera con el análisis de Terra enlazado | Se recupera de la API | Comprobado | El análisis de la conversación se recuperó en listado y detalle de la API. |
| 5.6 | El ZIP contiene la misma media, n e histograma | El análisis con tabla y gráfico concuerda entre marcadores, manifiesto y ZIP | Pendiente | Se verificaron la presencia de los marcadores y las cifras y el PNG del ZIP. Faltó ligar las posiciones exactas de los marcadores a los artefactos exportados. |
| 5.6 | Omitido | El contraste de solo tabla concuerda | Pendiente | El contraste de solo tabla pertenece a C1. En la repetición C2 solo se analizó la salida con tabla e histograma. |
| 5.6 | Omitido | Se identifica el alcance de la evidencia conservada | Comprobado | La evidencia C2 se limita a la respuesta y al manifiesto recuperados de la API y al ZIP. No incluye el JSON crudo del proveedor ni un contraste de solo tabla. |

## Revisión de los casos repetidos

| Caso | Criterios de develop | Comprobados | Incumplidos | Pendientes | Adicionales | Evidencia |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 4 | 4 | 0 | 0 | 0 | [Ficha](humo/1/README.md) · [Consola](humo/1/consola.txt) |
| 1.4 | 0 | 0 | 0 | 0 | 3 | [Ficha](e2e/1.4/README.md) · [Consola](e2e/1.4/consola.txt) |
| 1.6 | 3 | 3 | 0 | 0 | 0 | [Ficha](humo/1.6/README.md) · [Consola](humo/1.6/consola.txt) |
| 1.7 | 4 | 4 | 0 | 0 | 0 | [Ficha](humo/1.7/README.md) · [Consola](humo/1.7/consola.txt) |
| 1.8 | 2 | 2 | 0 | 0 | 0 | [Ficha](humo/1.8/README.md) · [Consola](humo/1.8/consola.txt) |
| 1.9 | 3 | 3 | 0 | 0 | 0 | [Ficha](humo/1.9/README.md) · [Consola](humo/1.9/consola.txt) |
| 1.11 | 1 | 1 | 0 | 0 | 0 | [Ficha](humo/1.11/README.md) · [Consola](humo/1.11/consola.txt) |
| 1.12 | 2 | 2 | 0 | 0 | 0 | [Ficha](humo/1.12/README.md) · [Consola](humo/1.12/consola.txt) |
| 1.19 | 4 | 4 | 0 | 0 | 0 | [Ficha](integracion/1.19/README.md) · [Consola](integracion/1.19/consola.txt) |
| 1.20 | 2 | 2 | 0 | 0 | 0 | [Ficha](integracion/1.20/README.md) · [Consola](integracion/1.20/consola.txt) |
| 2.4 | 8 | 8 | 0 | 0 | 0 | [Ficha](integracion/2.4/README.md) · [Consola](integracion/2.4/consola.txt) |
| 2.20 | 4 | 4 | 0 | 0 | 4 | [Ficha](e2e/2.20/README.md) · [Consola](e2e/2.20/consola.txt) |
| 2.21 | 3 | 3 | 0 | 0 | 0 | [Ficha](integracion/2.21/README.md) · [Consola](integracion/2.21/consola.txt) |
| 3.2 | 12 | 12 | 0 | 0 | 0 | [Ficha](caja-negra/3.2/README.md) · [Consola](caja-negra/3.2/consola.txt) |
| 3.3 | 6 | 6 | 0 | 0 | 0 | [Ficha](caja-negra/3.3/README.md) · [Consola](caja-negra/3.3/consola.txt) |
| 3.13 | 2 | 2 | 0 | 0 | 0 | [Ficha](caja-negra/3.13/README.md) · [Consola](caja-negra/3.13/consola.txt) |
| 3.14 | 2 | 2 | 0 | 0 | 1 | [Ficha](caja-negra/3.14/README.md) · [Consola](caja-negra/3.14/consola.txt) |
| 3.15 | 2 | 2 | 0 | 0 | 0 | [Ficha](caja-negra/3.15/README.md) · [Consola](caja-negra/3.15/consola.txt) |
| 3.16 | 3 | 3 | 0 | 0 | 0 | [Ficha](caja-negra/3.16/README.md) · [Consola](caja-negra/3.16/consola.txt) |
| 3.17 | 4 | 4 | 0 | 0 | 0 | [Ficha](caja-negra/3.17/README.md) · [Consola](caja-negra/3.17/consola.txt) |
| 3.18 | 2 | 2 | 0 | 0 | 0 | [Ficha](caja-negra/3.18/README.md) · [Consola](caja-negra/3.18/consola.txt) |
| 3.21 | 7 | 6 | 1 | 0 | 2 | [Ficha](integracion/3.21/README.md) · [Consola](integracion/3.21/consola.txt) |
| 4.2 | 5 | 4 | 0 | 1 | 4 | [Ficha](e2e/4.2/README.md) · [Consola](e2e/4.2/consola.txt) |
| 4.4 | 3 | 3 | 0 | 0 | 0 | [Ficha](carga/4.4/README.md) · [Consola](carga/4.4/consola.txt) |
| 4.14 | 3 | 1 | 0 | 2 | 2 | [Ficha](e2e/4.14/README.md) · [Consola](e2e/4.14/consola.txt) |
| 4.16 | 4 | 4 | 0 | 0 | 0 | [Ficha](carga/4.16/README.md) · [Consola](carga/4.16/consola.txt) |
| 4.17 | 3 | 3 | 0 | 0 | 0 | [Ficha](carga/4.17/README.md) · [Consola](carga/4.17/consola.txt) |
| 4.20 | 3 | 3 | 0 | 0 | 0 | [Ficha](caja-negra/4.20/README.md) · [Consola](caja-negra/4.20/consola.txt) |
| 4.21 | 6 | 2 | 0 | 4 | 4 | [Ficha](integracion/4.21/README.md) · [Consola](integracion/4.21/consola.txt) |
| 4.22 | 3 | 3 | 0 | 0 | 0 | [Ficha](e2e/4.22/README.md) · [Consola](e2e/4.22/consola.txt) |
| 4.23 | 4 | 3 | 0 | 1 | 2 | [Ficha](humo/4.23/README.md) · [Consola](humo/4.23/consola.txt) |
| 4.24 | 5 | 5 | 0 | 0 | 0 | [Ficha](integracion/4.24/README.md) · [Consola](integracion/4.24/consola.txt) |
| 5 | 3 | 3 | 0 | 0 | 2 | [Ficha](integracion/5/README.md) · [Consola](integracion/5/consola.txt) |
| 5.6 | 3 | 1 | 0 | 2 | 2 | [Ficha](integracion/5.6/README.md) · [Consola](integracion/5.6/consola.txt) |

1.4 carecía de una lista de criterios en el resultado de develop porque aún no se había ejecutado. Se conservan las tres comprobaciones del resultado esperado como evidencia de lo observado manualmente.
Los extras nuevos de 3.21 son las lecturas de registros antes y después del borrado. La respuesta de la URL ya consultada se registra como diagnóstico del CDN.
