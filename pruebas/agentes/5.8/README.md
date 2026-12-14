# 5.8 Análisis de tesis sin instrumento

## Objetivo y trazabilidad

Tipo agentes · área Terra · severidad 1.

Terra. Objetivos, herramientas, consistencia, límites y trazabilidad del asistente.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/agentes/5.8).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Crear una conversación de tesis, elegir No tengo instrumento y adjuntar coma_decimal.csv. Solicitar descriptivos verificados de peso para los identificadores 0, 1 y 2.

## Procedimiento y comando

Tesis sin instrumento y descriptivos de tres identificadores.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/agentes/5.8/ejecutar.py
```

## Resultado esperado

La conversación registra cero instrumentos. Terra entrega el descriptivo con tres casos y media 61,5 en una tabla respaldada por el manifiesto.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · La conversación de tesis quedó con un dataset y ningún instrumento; Terra mostró la tabla guardada con media 61,5 y n=3, excluyendo 7 filas, y el ZIP trajo esa tabla en CSV.

- ✔ La conversación de tesis registra cero instrumentos
- ✔ El descriptivo usa 3 casos y da media 61,5
- ✔ La tabla está respaldada por el manifiesto

[resultado.json](resultado.json) · [consola.txt](consola.txt)
