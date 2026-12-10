# 4.15 Derivación en tres tamaños de archivo de prueba

- **Tipo** · carga
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Ingerir tres archivos originales sintéticos de Formatos, de formatos y tamaños distintos, en el subproceso de producto. Medir bytes, tiempo y pico RSS.

## Salida esperada

Cada entrada se perfila y deriva. Se registran tiempo, bytes y memoria sin umbral de SLA.

## Resultado y estado final

**PASE** · Ingesta de tres tamaños, con pico RSS combinado: CSV 213 B, 3.08 s, 143.8 MiB · TSV 1417 B, 2.61 s, 143.7 MiB · XLS 13824 B, 2.08 s, 145.2 MiB.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
