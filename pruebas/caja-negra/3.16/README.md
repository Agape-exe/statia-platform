# 3.16 Tres encabezados duplicados en CSV

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.16).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

CSV sintético con tres encabezados del mismo nombre y dos filas, subido por la API publicada.

## Procedimiento y comando

Subir un CSV con tres encabezados iguales.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.16/ejecutar.py
```

## Resultado esperado

Distingue los tres nombres, conserva las filas y anuncia el ajuste.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Columnas ['puntaje', 'puntaje (2)', 'puntaje (3)'] con dos filas y aviso de encabezado repetido.

- ✔ Distingue los tres nombres
- ✔ Conserva las dos filas
- ✔ Anuncia el ajuste

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/caja-negra/3.16/resultado.json).
