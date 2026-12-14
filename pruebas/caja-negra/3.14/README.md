# 3.14 CSV con encabezados y sin registros

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.14).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

CSV con dos encabezados y ninguna fila de datos subido por la API publicada.

## Procedimiento y comando

Subir un CSV con encabezados y sin filas.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.14/ejecutar.py
```

## Resultado esperado

Informa que no hay registros y no genera un perfil con filas inexistentes.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Subida: HTTP 422 · La tabla no contiene registros..

- ✔ Informa que no hay registros
- ✔ No genera un perfil con filas inexistentes

Comprobaciones adicionales

- ✔ No hay perfil con filas inexistentes ni archivo asociado

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/caja-negra/3.14/resultado.json).
