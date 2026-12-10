# 3.11 Ramas de perfilado de columnas

- **Tipo** · caja-blanca
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Medir app/services/profiling.py con tablas reales de los fixtures en proceso hijo. Añadir valores numéricos no finitos, texto y columna vacía.

## Salida esperada

Se informan líneas y ramas del perfilador. Las pruebas adicionales pasan.

## Resultado y estado final

**PASE** · profiling.py: líneas 265/356 (74.4%, base 242), ramas 78/130 (60.0%, base 69).

[consola.txt](consola.txt) · [Líneas y ramas por archivo en JSON](cobertura.json)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
