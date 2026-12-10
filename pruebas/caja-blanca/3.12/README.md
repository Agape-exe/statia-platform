# 3.12 Ramas de extracción de instrumentos

- **Tipo** · caja-blanca
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Medir app/services/instruments.py con extracción Word/PDF de la suite. Añadir diagnóstico para un error forzado del extractor PDF y lectura de etiquetas en un libro sintético.

## Salida esperada

Se informan líneas y ramas del extractor. El error se traduce a 422 y el libro conserva la pregunta.

## Resultado y estado final

**PASE** · services/instruments.py: líneas 199/217 (91.7%, base 162), ramas 88/106 (83.0%, base 72).

[consola.txt](consola.txt) · [Líneas y ramas por archivo en JSON](cobertura.json)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
