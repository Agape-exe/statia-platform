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

**PASE** · 4.2: marcadores {{tabla:1.1}} y {{grafico:1.1}}; manifiesto con 2 tablas y 1 gráfico, 4 usados y 2 excluidos; ZIP con 2 CSV y 1 PNG. Contraste de solo tabla con el análisis de 5.8 (no hubo variante de solo tabla de 4.2 en esta campaña): marcador {{tabla:1.1}} y ZIP con 1 CSV sin PNG. Alcance: lo persistido por la API y el ZIP descargado; sin JSON crudo del proveedor.

- ✔ El análisis con tabla y gráfico concuerda entre marcadores, manifiesto y ZIP
- ✔ El contraste de solo tabla concuerda
- ✔ Se identifica el alcance de la evidencia conservada

[resultado.json](resultado.json) · [consola.txt](consola.txt)
