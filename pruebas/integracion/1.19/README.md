# 1.19 Rutas privadas sin credencial

## Objetivo y trazabilidad

Tipo integracion · área Acceso · severidad 1.

Acceso. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/1.19).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

API publicada, peticiones sin Authorization a conversaciones, resultados, corrección y contexto.

## Procedimiento y comando

Cuatro GET sin Authorization sobre el UUID del proyecto sintético de la campaña.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/1.19/ejecutar.py
```

## Resultado esperado

Las cuatro rutas devuelven 401 con el mensaje de sesión y sin inventar una cuenta.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Las cuatro rutas privadas devolvieron 401 con el mensaje de sesión.

- ✔ conversations: 401 con mensaje de sesión
- ✔ chat-analyses: 401 con mensaje de sesión
- ✔ dataset-correction: 401 con mensaje de sesión
- ✔ research-context: 401 con mensaje de sesión

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/1.19/resultado.json).
