# Continuación de las pruebas de despliegue

## Campaña C2 · Repetición tras la PR #48

La PR #48 se fusionó en `58a294f`. GitHub Pages desplegó ese commit y Heroku publicó su subárbol de backend
`e9232514` en el release v20. La portada y `/health` respondieron 200. El índice distingue los casos
repetidos de los que conservan su evidencia de C1.
[GitHub Pages](https://github.com/Agape-exe/statia-platform/actions/runs/49276540553) · [Heroku](https://github.com/Agape-exe/statia-platform/actions/runs/49276576854)

- C2 registró 34 resultados, todos `PASE`. La matriz acumulada queda en 104 `PASE`.
  [Índice](README.md) · [Auditoría de criterios](AUDITORIA-C2.md)
- Se autorizó un máximo de ocho turnos, repartidos entre 2.20, el análisis compartido de 4.2 y los cuatro
  escalones de 4.16. También se autorizó 4.4, 4.17 y cada escalón de 4.16.
- 4.4 pasó. La mediana fue 219 ms y el p95 fue 453 ms. Las treinta solicitudes tuvieron muestra de RSS,
  con un máximo muestreado de 93,6 MiB de Uvicorn. [Evidencia](carga/4.4/resultado.json)
- 4.17 pasó. Las cuatro consultas devolvieron el mismo perfil. La primera tardó 857,0 ms y la mediana de
  las repetidas fue 311,2 ms. El RSS máximo muestreado del árbol de Uvicorn fue 198,0 MiB.
  [Evidencia](carga/4.17/resultado.json)
- 4.16 pasó en los escalones de 10, 25, 30 y 50 usuarios virtuales. Con 50 se hicieron 1.446 lecturas
  estables, el p95 de registros fue 437 ms frente a 2.656 ms en C1, el p95 máximo por tipo fue 547 ms
  y el error fue 0 %. Los umbrales y los escalones del plan se conservaron. Los seis turnos de carga y los
  dos turnos funcionales completaron el presupuesto de ocho turnos de Statia.
  [Resultado y métricas](carga/4.16/resultado.json) · [Muestras](carga/4.16/muestras.csv)
- Pasó el humo público de acceso, disponibilidad, CORS y redirección de Datos, junto con la comprobación
  local de configuración de OpenAI. [Índice con evidencias](README.md)
- 3.14 y 3.15 pasaron. La subida devolvió 422 con los diagnósticos esperados y el listado del proyecto
  quedó vacío. También pasaron los controles de formatos admitidos y el aislamiento entre las dos
  cuentas. [CSV sin filas](caja-negra/3.14/resultado.json) · [Contenido binario](caja-negra/3.15/resultado.json)
- 3.21 pasó con el ajuste autorizado: la API responde 404 y una petición nueva a Storage, sin caché, ya no
  entrega el objeto. **Limitación:** la misma URL ya consultada siguió respondiendo 200 desde el CDN.
  [Evidencia](integracion/3.21/consola.txt) · [Caché de recursos privados](https://supabase.com/kb/troubleshooting/storage-private-bucket-files-still-accessible-after-remove-access-or-logout)
- 5.6 pasó tras corregir el producto: una respuesta de solo tabla la perdía. La PR #50 (`48eb4d0`) la
  añade al final y el contraste se repitió sobre ese despliegue con un turno autorizado.
  [Evidencia](integracion/5.6/consola.txt)
- 4.2, 4.21 y 5 se repitieron con un análisis nuevo y pasaron (dos turnos adicionales autorizados, uno de
  ellos para el contraste de 5.6). El histograma se observó en el chat publicado.
- 2.20 pasó en el despliegue. El contexto conservó el título. Terra presentó 58 válidos y 2 perdidos
  en una encuesta SAV sintética regenerada y Resultados guardó 58 usados y 2 excluidos. La media
  se verificó con una lectura independiente del mismo SAV. [Evidencia](e2e/2.20/resultado.json)
- Se repitió 4.2 por la API publicada con un solo turno. Recuperó media 25 y cuatro observaciones,
  un histograma PNG y el ZIP de Resultados. Se reutilizó el mismo análisis para verificar la integración,
  la concordancia del ZIP, la separación entre Chat y Notebooks y el aislamiento de Notebooks.
  [4.2](e2e/4.2/resultado.json) · [5](integracion/5/resultado.json) · [5.6](integracion/5.6/resultado.json) · [4.21](integracion/4.21/resultado.json) · [4.24](integracion/4.24/resultado.json)
- 4.20 y 4.22 pasaron con el notebook descargado del despliegue y ejecutado en Docker. El intento inicial
  del arnés terminó sin registrar el oráculo al buscar una conversación vacía que todavía no existía.
  El arnés ahora crea ese control y la ejecución aislada completó los dos casos con el mismo análisis
  guardado. [Original y copia alterada](caja-negra/4.20/resultado.json) · [Ejecución aislada](e2e/4.22/resultado.json)
- 4.14 y 4.23 pasaron tras mirarlos en el navegador con la sesión de la propietaria: Hoja2 antes y después
  de recargar, y el estado vacío de Notebooks. [Excel](e2e/4.14/resultado.json) · [Notebooks](humo/4.23/resultado.json)
- 1.4 pasó según la observación manual de la usuaria. Hubo aviso de confirmación, el enlace funcionó
  y el primer ingreso mostró el panel vacío. [Evidencia](e2e/1.4/resultado.json)
- Los proyectos sintéticos inventariados se eliminaron y el listado verificó cero proyectos de C2
  en ambas cuentas. Las dos sesiones temporales se cerraron y se retiraron sus archivos locales.
  Docker Desktop quedó activo porque había cuatro contenedores en marcha tras la prueba aislada.
- Para rehacer los documentos después, incorporar los resultados C2 junto a los casos que conserven
  evidencia C1. Los cambios de producto son el recuento descriptivo verificado, el rechazo previo de CSV
  inválidos, la política de caché de Storage, la reutilización de páginas de registros y la medición de RSS.
  Las fichas 4.4 y 4.17 vuelven a exigir memoria. Las evidencias sustituidas enlazan a sus resultados de C1.

## Historial de la campaña C1 al 14 de diciembre de 2026

| Sesión | Estado |
| --- | --- |
| 1 · Auditoría y diseño | Terminada. [Plan](PLAN.md) aprobado con ajustes. |
| 2 · Preparación y ejecución | **Ejecutada salvo `1.4`** (registro a mano). 96 casos `PASE`, 5 `FALLA` (`2.20`, `3.14`, `3.15`, `3.21`, `4.16`), 2 `OBSERVADO` (`4.4`, `4.17`: memoria no observable). [Índice](README.md). |
| 3 · Informes y entrega | **Terminada** el 14 de diciembre: entregables regenerados y cotejados. |

La [PR #47](https://github.com/Agape-exe/statia-platform/pull/47) quedó fusionada en `1a6fb50`. Ese corte
conserva los resultados de C1 y el estado de los entregables al cierre de esa campaña.

## Reglas de la usuaria

- No escribir contraseñas. En el navegador inicia sesión ella; para los scripts ejecuta ella `soporte/sesion.py`. Borrar la sesión al terminar.
- No mostrar ni guardar contraseñas, tokens ni correos.
- El 14 de diciembre autorizó de una vez los turnos y correcciones del plan (máximo 19 + 4) y la carga en 10, 25, 30 y 50 usuarios, respetando los criterios de parada. Lo que necesite su intervención va al final.
- Un fallo se registra como `FALLA` y se avisa. No repetir hasta que pase ni corregir la aplicación sin permiso.
- Solo datos ficticios y borrar al final lo creado.
- Caso `1.4`: lo hace ella a mano cuando se le pida.

## Hecho en la sesión 2

- Publicado = `develop` (`108606e`): detalle en [campana.json](campana.json).
- `pruebas/` ordenado: 104 fichas con el mismo formato; ejecutores en `soporte/`; matriz con `4.19`–`4.26`. La campaña anterior está en `108606e`.
- Ejecutados 34 casos locales y 5 del despliegue sin sesión (`1`, `1.6`, `1.7`, `1.12`, `1.13`).
- Pruebas nuevas en `frontend/src/test/`: `registro-limites` (caso `1.2`) y `datos-reintento` (caso `4.8`).
- La usuaria creó la sesión de la campaña (`~/.statia-qa/sesion.json`); el ejecutor la renueva solo.
- Ejecutados los 16 casos por API que quedaban: 13 `PASE` y 3 `FALLA`. Recursos sintéticos eliminados y verificados; inventario (`~/.statia-qa/inventario.json`) vacío.
- Casos de navegador ejecutados en el navegador integrado. Los archivos sintéticos se colocan en el selector por script (no adjunta archivos) y las descargas se comparan en memoria.
- **Adjuntar un dataset desde la web envía solo el turno `files_ready` (gasta OpenAI).** Para los casos sin IA se bloqueó `POST …/turns` en la página antes de adjuntar.
- OpenAI: **19 de 19 turnos** y **4 de 4 correcciones** gastados. No queda presupuesto autorizado.
- `4.20` y `4.22`: el notebook descargado se ejecutó en un contenedor `python:3.12-slim` desechable (`soporte/cuaderno.py`).
- Carga (`4.16`): 10, 25 y 30 usuarios cumplen; 30 es el objetivo de aceptación. Límite declarado: los usuarios virtuales comparten la sesión de la cuenta principal. Muestras en `carga/4.16/muestras.csv`.
- Limpieza verificada: solo queda «Prueba Notebooks (ficticio)», anterior a la campaña; la segunda cuenta no tiene proyectos; inventario y sesiones eliminados; sesión del navegador cerrada; Docker apagado.
- Observaciones sin fallo: el diálogo de borrado no parte un nombre largo sin espacios (`2.17`); la línea de filtros de Resultados y de `resumen.md` muestra además una tupla en crudo, `('id', 'in', […])` (`4.2`).

## Hallazgos de C1 antes de la PR #48

- `4.16`: solo el escalón de margen (50) incumple: p95 de la página de registros 2.656 ms frente a 2.500 ms, sin errores. El objetivo de 30 cumple. El plan presenta 50 como margen; el arnés lo cuenta como criterio del caso. Decidir con la usuaria antes de reclasificar.
- `2.20`: la respuesta y la tabla dan n=58 y 2 perdidos, pero el manifiesto guardó `n_usado=60`, `n_excluido=0` y Resultados muestra «60 usados y 0 excluidos».
- `3.14` y `3.15`: en producción (`INGEST_WAIT_SECONDS=0`) la subida responde 201, el procesamiento falla después y el archivo queda registrado como «fallido». El criterio del caso espera el rechazo sin registro, que `docs/ARCHITECTURE.md` solo promete dentro de la espera. En local, las mismas entradas dan el mensaje correcto; en `3.14` el arnés no capturó el mensaje del despliegue.
- `3.21`: tras eliminar, la URL de Storage ya leída devolvió la copia en caché a la propietaria; una URL nueva respondió 400 y a los 90 s también la anterior. El objeto sí se borra.
- Observación de la sonda de `3.21`: entre `DELETE /projects/{id}/files` y el borrado del proyecto, la descarga por la API responde 502.

## Pendientes al cierre de C1

1. `1.4`: la usuaria registra a mano una cuenta nueva y se anota lo observado (modo `manual`).
2. Revisión de la PR #47. No queda trabajo de documentos pendiente.

## Cómo funciona el ejecutor

- `pruebas/<tipo>/<id>/ejecutar.py` devuelve `0` PASE, `1` FALLA, `2` OBSERVADO, `3` NO EJECUTADO.
- Un caso con resultado en la campaña actual no se vuelve a ejecutar.
- `soporte/preparar.py` regenera fichas e índice sin tocar lo ejecutado.
- `pruebas/documentos/` lee el formato actual: ver su [README](documentos/README.md).

## Sesión 3 · Documentos

- Entregables en `OneDrive\Escritorio\EntregablesTaller`: `casos de prueba.xlsx` (104 casos), nueve informes Word/PDF, `resumen_resultados.md` e Informe Capstone Word/PDF. La versión anterior está en `anteriores\antes-sesion-3_2026-12-14`. No tocar «Tesis Archivos».
- `verificar.py` confirma que Excel, informes, Capstone, resumen y README dan las mismas cifras y que no hay correos, claves ni tokens en su texto. Las imágenes se revisaron a la vista.
- Los resultados anotados como registro de trabajo se redactan en `textos.REDACCION` sin cambiar cifras ni estado; `resultado.json` no se tocó.
- Capturas reutilizadas de `108606e` y del manual; ninguna nueva. Sin captura: la pantalla de Resultados que falla en `2.20`, y los casos unitarios, de caja blanca, integración y varios de carga. Las capturas antiguas no muestran la entrada «Notebooks» del menú.
- El Capstone vigente es el de la raíz de `EntregablesTaller`; `Capstone\` guarda una compilación anterior y sus scripts, sin cambios.
- El responsable de los documentos es la constante `RESPONSABLE` de `fuentes.py`. El ejemplo de Canvas para caja negra no llegó adjunto; se siguió la plantilla del curso.

## Sesión 4 · Entrega final

- Documentos actualizados a 104 de 104 casos en PASE: 34 resultados son de C2 y 70 conservan la evidencia de C1. Cada ficha y cada matriz de trazabilidad indica campaña y revisión.
- `2.20`, `3.14`, `3.15`, `4.16`, `5.6`, `4.4` y `4.17` figuran como hallazgos corregidos; `3.21` y `4.21`, como salvedades.
- Los informes recuperan el formato de `anteriores\antes-sesion-3_2026-12-14`: encabezado, «Tabla N», «Evidencia N» con su fuente, imágenes de consola y anexos. La versión anterior a esta sesión está en `anteriores\antes-sesion-4_2026-12-14`.
- Capturas nuevas en `EntregablesTaller\capturas-nuevas`, con los correos tapados. Ya no se usa ninguna captura de la campaña anterior. Las de los casos con Terra y «Corregir dataset» gastaron 11 turnos de chat y 4 operaciones de corrección autorizados solo para ilustrar la pantalla: no repiten los casos ni cambian su resultado, campaña o revisión.
- Sin captura propia: `1.5`, `2.10`, `2.19`, `2.20`, `4.1`, `4.13` y `5.1` a `5.8`. Se sostienen en su consola.
