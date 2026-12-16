# 5.6 Trazabilidad cruzada de la salida histórica de OpenAI

## Objetivo y trazabilidad

Tipo integracion · área Terra · severidad 1.

Terra. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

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

El primer contraste de C2 falló porque la respuesta no colocó la tabla. Se corrigió en la PR #50 y se repitió sobre ese despliegue con un turno autorizado.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El análisis con tabla y gráfico y el contraste de solo tabla concuerdan entre marcadores, manifiesto y ZIP.

- ✔ El análisis con tabla y gráfico concuerda entre marcadores, manifiesto y ZIP
- ✔ El contraste de solo tabla concuerda
- ✔ Se identifica el alcance de la evidencia conservada

Comprobaciones adicionales

- ✔ Manifiesto y listado concuerdan en cuatro usados y dos excluidos
- ✔ El ZIP contiene la misma media, n e histograma

[resultado.json](resultado.json) · [consola.txt](consola.txt)
