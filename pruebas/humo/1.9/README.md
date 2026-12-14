# 1.9 Lectura mínima de BD y Storage

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1.9).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Con la sesión de la cuenta de pruebas, listar los proyectos propios y descargar un original sintético.

## Procedimiento y comando

Con la sesión de la campaña, leer el listado propio y descargar por FastAPI un original sintético.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1.9/ejecutar.py
```

## Resultado esperado

El listado propio responde 200 con la fila sintética y la descarga 200 con los mismos bytes.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Listado propio, listado de archivos y descarga del original sintético respondieron 200 con el contenido esperado.

- ✔ El listado propio responde 200 con la fila sintética
- ✔ La API lista el archivo con 200
- ✔ La descarga del original responde 200 con los mismos bytes

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/humo/1.9/resultado.json).
