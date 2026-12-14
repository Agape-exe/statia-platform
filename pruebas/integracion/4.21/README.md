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

El cuaderno quita a propósito el salto de línea final de cada celda. La comparación con el código guardado ignora solo ese salto; cualquier otra diferencia incumple el criterio.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Verificación por API con el análisis real de 4.2 y su ZIP. Media 25.0, n 4.0, ZIP 15797 bytes; notebook 189909 bytes.

- ✔ La celda coincide con el código guardado, retirando solo %%analisis 1
- ✔ Detalle y descarga llevan cabeceras privadas, MIME y adjunto correctos
- ✔ Las celdas no tienen salidas
- ✔ El archivo no lleva datos, claves, correos ni identificadores de cuenta o proyecto
- ✔ Resultados y Notebooks muestran las mismas cifras
- ✔ Chat y Resultados no devuelven código

Comprobaciones adicionales

- ✔ El análisis del listado, chat y Resultados se conserva en Notebooks

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/4.21/resultado.json).
