# 3.10 Ramas de ingesta y seguimiento

- **Tipo** · caja-blanca
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Medir ingestion.py e ingestion_worker.py en el proceso y su hijo. Añadir tarea interrumpida, estado ausente y lecturas de progreso inválidas.

## Salida esperada

Se informan líneas y ramas de ambos archivos. Las pruebas adicionales pasan.

## Resultado y estado final

**PASE** · ingestion.py: líneas 49/155 (31.6%, base 34), ramas 6/34 (17.6%, base 0). ingestion_worker.py: líneas 56/65 (86.2%, base 48), ramas 6/6 (100.0%, base 5).

[consola.txt](consola.txt) · [Líneas y ramas por archivo en JSON](cobertura.json)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
