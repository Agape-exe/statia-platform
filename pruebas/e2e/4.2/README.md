# 4.2 Chat, análisis y descarga de resultados

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/4.2).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Pedir descriptivos y un histograma sobre una columna con media conocida en navegador local, abrir Resultados y descargar ZIP.

## Procedimiento y comando

Guion canónico de descriptivos e histograma; Resultados y ZIP.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.2/ejecutar.py
```

## Resultado esperado

La respuesta incluye tabla respaldada, media esperada e histograma. Resultados recupera el registro de la conversación y el ZIP contiene CSV, PNG y resumen.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
