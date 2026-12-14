# 4.21 Coherencia entre chat, Resultados y Notebooks

## Objetivo y trazabilidad

Tipo integracion · área Datos y resultados · severidad 1.

Datos y resultados. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**despliegue.** La evidencia del caso productor de la misma campaña.

## Escenario y entradas

Conciliar el manifiesto persistido y Resultados con el listado, el detalle y la descarga de Notebooks. Revisar cabeceras y contenido del archivo.

## Procedimiento y comando

Conciliar manifiesto, Resultados, detalle y descarga de Notebooks del análisis de 4.2.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/4.21/ejecutar.py
```

## Resultado esperado

La celda coincide con el código guardado. Cabeceras privadas, celdas sin salidas y sin datos, claves, enlaces ni identificadores de cuenta. Chat y Resultados no devuelven código.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**OBSERVADO** · Verificación por API con el análisis real de 4.2, sin otro turno. Media 25.0, n 4.0, ZIP 19600 bytes; notebook 189482 bytes. Revisión de criterios: La comparación aplicó strip() y eliminó espacios además del prefijo. No demuestra identidad literal. Se comprobaron las cabeceras privadas, el MIME y la presencia de attachment. Faltó el nombre exacto del adjunto. El arnés buscó algunos formatos de claves y el CSV literal. Faltó comprobar correos, identificadores y otras representaciones de los datos. Se revisó el campo code en el listado, detalle y análisis del chat. No se comprobó el contenido completo de las respuestas.

- — La celda coincide con el código guardado, retirando solo %%analisis 1
- — Detalle y descarga llevan cabeceras privadas, MIME y adjunto correctos
- ✔ Las celdas no tienen salidas
- — El archivo no lleva datos, claves, correos ni identificadores de cuenta o proyecto
- ✔ Resultados y Notebooks muestran las mismas cifras
- — Chat y Resultados no devuelven código

Comprobaciones adicionales

- ✔ El análisis del listado, chat y Resultados se conserva en Notebooks
- — La celda conserva literalmente el código de Notebooks
- — Detalle y descarga tienen cabeceras privadas, MIME y nombre esperados
- — Chat y Resultados no devuelven código; el cuaderno omite salidas, archivos y credenciales

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/4.21/resultado.json).
