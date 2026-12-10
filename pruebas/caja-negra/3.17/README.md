# 3.17 Barras verticales con BOM y UTF-16 sin BOM

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Ingerir la misma tabla de dos filas como UTF-8 con BOM y UTF-16 BE sin BOM, separada por barras verticales.

## Salida esperada

Recupera columnas y tildes y avisa del separador para ambas entradas.

## Resultado y estado final

**PASE** · pytest · aprobadas 2, fallidas 0, errores 0, omitidas 0. UTF-8 con BOM y UTF-16 BE sin BOM conservaron columnas y tildes. Ambas lecturas declararon las barras verticales.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
