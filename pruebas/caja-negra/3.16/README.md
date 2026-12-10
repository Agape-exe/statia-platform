# 3.16 Tres encabezados duplicados en CSV

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Ingerir un CSV sintético con tres encabezados del mismo nombre y dos filas de valores distintos.

## Salida esperada

Distingue los tres nombres, conserva las filas y anuncia el ajuste.

## Resultado y estado final

**PASE** · pytest · aprobadas 1, fallidas 0, errores 0, omitidas 0. Tres nombres distintos y dos filas recuperadas, con aviso de encabezado repetido.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
