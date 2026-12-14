# 4.20 Archivo original exigido por el notebook

## Objetivo y trazabilidad

Tipo caja-negra · área Datos y resultados · severidad 1.

Datos y resultados. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**despliegue.** La evidencia del caso productor de la misma campaña.

## Escenario y entradas

Ejecutar el notebook descargado con el original renombrado y con una copia alterada con el nombre original. Pedir la descarga de una conversación sin análisis.

## Procedimiento y comando

Ejecutar el notebook de 4.22 con el original renombrado y con una copia alterada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/4.20/ejecutar.py
```

## Resultado esperado

El original exacto se admite aunque cambie de nombre. La copia alterada detiene la ejecución. La conversación sin análisis no se lista y su descarga devuelve 404.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El original renombrado se admitió, la copia alterada detuvo la ejecución y sin análisis la descarga dio 404.

- ✔ El original exacto se admite aunque cambie de nombre
- ✔ La copia alterada detiene la ejecución sin resultados
- ✔ La conversación sin análisis no se lista y su descarga devuelve 404

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/caja-negra/4.20/resultado.json).
