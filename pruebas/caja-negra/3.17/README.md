# 3.17 Barras verticales con BOM y UTF-16 sin BOM

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.17).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

La misma tabla de dos filas, separada por barras verticales, como UTF-8 con BOM y como UTF-16 BE sin BOM, subida por la API publicada.

## Procedimiento y comando

Subir la tabla con barras verticales en UTF-8 con BOM y en UTF-16 BE sin BOM.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.17/ejecutar.py
```

## Resultado esperado

Recupera columnas y tildes y avisa del separador para ambas entradas.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · UTF-8 con BOM y UTF-16 BE sin BOM se leyeron con barras verticales y aviso del separador.

- ✔ utf-8-sig: recupera columnas y tildes
- ✔ utf-8-sig: avisa del separador
- ✔ utf-16-be: recupera columnas y tildes
- ✔ utf-16-be: avisa del separador

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/caja-negra/3.17/resultado.json).
