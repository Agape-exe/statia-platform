# 5.6 Trazabilidad cruzada de la salida histórica de OpenAI

## Objetivo y trazabilidad

Tipo integracion · área Terra · severidad 1.

Terra. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/5.6).

## Entorno y precondiciones

**despliegue.** La evidencia del caso productor de la misma campaña.

## Escenario y entradas

Releer el registro del turno de 4.2 y las dos consolas reales de ese caso. Conciliar la proyección del manifiesto, los marcadores y las entradas del ZIP sin llamar al proveedor.

## Procedimiento y comando

Conciliar el registro, el manifiesto y el ZIP de 4.2, sin turno nuevo.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/5.6/ejecutar.py
```

## Resultado esperado

El análisis de tabla y gráfico y el contraste de solo tabla concuerdan con la evidencia persistida. Se identifica el alcance de la evidencia conservada.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
