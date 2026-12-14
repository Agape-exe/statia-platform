# 1.9 Lectura mínima de BD y Storage

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1.9).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Obtener sesión con la cuenta de pruebas y listar una fila de proyectos propia y un objeto del bucket privado como máximo.

## Procedimiento y comando

Con la sesión de la campaña, leer el listado propio y descargar por FastAPI un original sintético.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1.9/ejecutar.py
```

## Resultado esperado

REST y Storage devuelven HTTP 200 y listas JSON; una lista vacía es válida.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Listado propio, listado de archivos y descarga del original sintético respondieron 200 con el contenido esperado.

- ✔ El listado propio responde 200 con la fila sintética
- ✔ La API lista el archivo con 200
- ✔ La descarga del original responde 200 con los mismos bytes

[resultado.json](resultado.json) · [consola.txt](consola.txt)
