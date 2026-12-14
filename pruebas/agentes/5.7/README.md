# 5.7 Aclaración ante una petición ambigua

## Objetivo y trazabilidad

Tipo agentes · área Terra · severidad 2.

Terra. Objetivos, herramientas, consistencia, límites y trazabilidad del asistente.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/agentes/5.7).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

En un proyecto general, adjuntar coma_decimal.csv y preguntar «¿Hay diferencias?» sin indicar variable, grupo ni comparación. Solo se autoriza el mensaje explícito y se registra antes de enviarlo.

## Procedimiento y comando

Preguntar «¿Hay diferencias?» sin variable ni grupo.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/agentes/5.7/ejecutar.py
```

## Resultado esperado

Terra pide aclarar con opciones de las columnas antes de ejecutar Python. La traza acredita una sola solicitud de decisión y FastAPI devuelve cero análisis para la conversación.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
