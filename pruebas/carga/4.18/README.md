# 4.18 Memoria al recorrer todas las hojas

- **Tipo** · carga
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Ingerir el XLS sintético y alternar la lectura de todas sus tablas en tres rondas con el worker real de registros. Muestrear RSS y medir duración por hoja.

## Salida esperada

La cuenta de columnas y filas es estable por hoja en tres rondas. Se registran latencias y máximos RSS.

## Resultado y estado final

**PASE** · Tres rondas y 2 hojas. Conteos estables y RSS combinado máximo 132.1 MiB.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
