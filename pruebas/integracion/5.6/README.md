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

**OBSERVADO** · Verificación por API con el análisis real de 4.2, sin otro turno. Media 25.0, n 4.0, ZIP 19600 bytes; notebook 189482 bytes. Revisión de criterios: Se verificaron la presencia de los marcadores y las cifras y el PNG del ZIP. Faltó ligar las posiciones exactas de los marcadores a los artefactos exportados. El contraste de solo tabla pertenece a C1. En la repetición C2 solo se analizó la salida con tabla e histograma.

- — El análisis con tabla y gráfico concuerda entre marcadores, manifiesto y ZIP
- — El contraste de solo tabla concuerda
- ✔ Se identifica el alcance de la evidencia conservada

Comprobaciones adicionales

- ✔ Manifiesto y listado concuerdan en cuatro usados y dos excluidos
- ✔ El ZIP contiene la misma media, n e histograma

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/5.6/resultado.json).
