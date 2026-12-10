# 3.8 Ramas de lectura de CSV

- **Tipo** · caja-blanca
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Medir app/services/text_tables.py en el lector real con Coverage.py y seguimiento del subproceso. Añadir UTF-16 sin BOM, Latin-1 y muestra parcial.

## Salida esperada

Se informan líneas y ramas del lector. Las nuevas entradas pasan.

## Resultado y estado final

**PASE** · text_tables.py: líneas 160/292 (54.8%, base 142), ramas 54/132 (40.9%, base 47).

[consola.txt](consola.txt) · [Líneas y ramas por archivo en JSON](cobertura.json)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
