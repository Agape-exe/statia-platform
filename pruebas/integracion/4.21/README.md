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

**PASE** · La celda de análisis es idéntica al código del detalle (1.232 caracteres); detalle y descarga responden private, no-store, con adjunto notebook.ipynb; las cuatro celdas de código no tienen salidas; no hay correos, JWT, claves, UUID ni el id del proyecto, ni las filas del CSV. Los únicos enlaces son los tres espacios de nombres OOXML del código de apoyo. Las respuestas de conversación, chat-analyses y analysis-runs no traen código. La sección de interpretación repite la que escribió el chat, como documenta ARCHITECTURE.

- ✔ La celda coincide con el código guardado, retirando solo %%analisis 1
- ✔ Detalle y descarga llevan cabeceras privadas, MIME y adjunto correctos
- ✔ Las celdas no tienen salidas
- ✔ El archivo no lleva datos, claves, correos ni identificadores de cuenta o proyecto
- ✔ Resultados y Notebooks muestran las mismas cifras
- ✔ Chat y Resultados no devuelven código

[resultado.json](resultado.json) · [consola.txt](consola.txt)
