# 5 Integración de FastAPI con OpenAI

## Objetivo y trazabilidad

Tipo integracion · área Terra · severidad 1.

Terra. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/5).

## Entorno y precondiciones

**despliegue.** La evidencia del caso productor de la misma campaña.

## Escenario y entradas

Reutilizar un turno real del recorrido 4.2, con persistencia en Supabase y respuesta de Terra.

## Procedimiento y comando

Usa el turno de 4.2: comprobar manifiesto recuperado desde la API.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/5/ejecutar.py
```

## Resultado esperado

El turno completa; el resultado de Code Interpreter pasa por el manifiesto y se recupera de la API.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Verificación por API con el análisis real de 4.2, sin otro turno. Media 25.0, n 4.0, ZIP 19600 bytes; notebook 189482 bytes.

- ✔ El turno real de 4.2 completa
- ✔ El resultado de Code Interpreter pasa por el manifiesto y queda persistido en Supabase
- ✔ Se recupera de la API

Comprobaciones adicionales

- ✔ La respuesta se recupera con el análisis de Terra enlazado
- ✔ El manifiesto recuperado contiene tablas, histograma y conteos válidos

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/5/resultado.json).
