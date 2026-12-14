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

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
