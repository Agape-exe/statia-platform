# 4.24 Aislamiento de Notebooks entre cuentas

## Objetivo y trazabilidad

Tipo integracion · área Datos y resultados · severidad 1.

Datos y resultados. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

La propietaria lista, abre y descarga su notebook. La segunda cuenta y una petición sin sesión intentan lo mismo, incluida una conversación ajena bajo un proyecto propio.

## Procedimiento y comando

Lista, detalle y descarga con la propietaria, la segunda cuenta y sin sesión.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/4.24/ejecutar.py
```

## Resultado esperado

La propietaria recibe 200. Las consultas ajenas devuelven 404 y sin sesión 401, sin código, listas ni archivos ajenos.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · La propietaria recibió 200; la cuenta ajena 404 y sin sesión 401, sin contenido.

- ✔ La propietaria lista, abre y descarga con 200
- ✔ La segunda cuenta lista su proyecto vacío con 200
- ✔ proyecto ajeno: 404 sin código, listas ni archivos
- ✔ proyecto propio con conversación ajena: 404 sin código, listas ni archivos
- ✔ Sin sesión: 401 sin contenido

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/4.24/resultado.json).
