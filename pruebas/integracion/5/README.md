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

**PASE** · El turno de 4.2 terminó y su análisis, construido desde el manifiesto, se recuperó después por GET /projects/<id>/chat-analyses y su detalle, incluso tras recargar.

- ✔ El turno real de 4.2 completa
- ✔ El resultado de Code Interpreter pasa por el manifiesto y queda persistido en Supabase
- ✔ Se recupera de la API

[resultado.json](resultado.json) · [consola.txt](consola.txt)
