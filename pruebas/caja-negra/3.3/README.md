# 3.3 Formatos estadísticos y no admitidos

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.3).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

SAV, DTA, TSV, XLS y ODS sintéticos subidos por la API publicada.

## Procedimiento y comando

Subir SAV, DTA, TSV, XLS sintéticos y un ODS.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.3/ejecutar.py
```

## Resultado esperado

Los cuatro formatos admitidos generan tablas; ODS es rechazado con error comprensible.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · SAV, DTA, TSV y XLS generaron tablas y ODS se rechazó sin quedar asociado.

- ✔ datos.sav genera una tabla de 3 filas y 3 columnas
- ✔ datos.dta genera una tabla de 3 filas y 3 columnas
- ✔ datos.tsv genera una tabla de 3 filas y 3 columnas
- ✔ datos.xls genera una tabla de 3 filas y 3 columnas
- ✔ ODS se rechaza con 422 y un mensaje que indica a qué convertir
- ✔ El rechazado no queda asociado

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/caja-negra/3.3/resultado.json).
