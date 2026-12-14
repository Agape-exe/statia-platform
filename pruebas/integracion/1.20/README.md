# 1.20 Rechazo de un token inválido

## Objetivo y trazabilidad

Tipo integracion · área Acceso · severidad 1.

Acceso. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/1.20).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Ruta de conversaciones de la API publicada con un Bearer inválido y con la sesión de la propietaria.

## Procedimiento y comando

GET de conversaciones con un Bearer inválido de prueba y con la sesión de la propietaria.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/1.20/ejecutar.py
```

## Resultado esperado

La credencial inválida devuelve 401 y «Tu sesión venció. Vuelve a iniciar sesión.». La sesión válida devuelve 200 en la misma ruta.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Bearer inválido 401 y sesión propietaria 200 en la misma ruta.

- ✔ La credencial inválida recibe 401 «Tu sesión venció. Vuelve a iniciar sesión.»
- ✔ La sesión válida recibe 200 en la misma ruta

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/1.20/resultado.json).
