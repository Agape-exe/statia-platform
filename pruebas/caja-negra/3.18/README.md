# 3.18 Dataset ARFF no admitido

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.18).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Muestra mínima ARFF subida por la API publicada.

## Procedimiento y comando

Subir un ARFF mínimo.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.18/ejecutar.py
```

## Resultado esperado

Responde 422 y sugiere formatos admitidos.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · tabla.arff: HTTP 422 · Usa CSV, TSV, Excel (XLSX o XLS), JSON, SPSS (SAV) o Stata (DTA) para datasets, y PDF, DOCX o Excel (XLSX o XLS) para instrumentos.

- ✔ Se rechaza con 422 y menciona «CSV»
- ✔ No queda ningún archivo asociado

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/caja-negra/3.18/resultado.json).
