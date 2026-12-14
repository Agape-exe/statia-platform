# 5.9 Gráfico verificado y recuperable

## Objetivo y trazabilidad

Tipo agentes · área Terra · severidad 1.

Terra. Objetivos, herramientas, consistencia, límites y trazabilidad del asistente.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/agentes/5.9).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

En un proyecto general y una conversación nueva con coma_decimal.csv, solicitar una tabla de descriptivos y un histograma PNG de peso para los identificadores 0, 1 y 2.

## Procedimiento y comando

Guion canónico repetido en conversación nueva y gráfico recuperable.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/agentes/5.9/ejecutar.py
```

## Resultado esperado

El manifiesto guarda la tabla y el histograma del subconjunto. El PNG carga en el chat y en Resultados, y se recupera del ZIP.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · En una conversación nueva, la tabla dio media 61,5 con n=3 y el histograma cargó en el chat y en Resultados; el ZIP trajo resumen.md, la tabla CSV (61.5 y 3) y un PNG válido de 20.906 bytes.

- ✔ El manifiesto guarda la tabla y el histograma del subconjunto
- ✔ El PNG carga en el chat y en Resultados
- ✔ El PNG se recupera del ZIP

[resultado.json](resultado.json) · [consola.txt](consola.txt)
