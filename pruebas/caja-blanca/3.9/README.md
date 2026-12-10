# 3.9 Ramas de formatos estadísticos

- **Tipo** · caja-blanca
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Medir formats.py y statfiles.py con SAV/DTA de los fixtures, selección por extensión, variantes rechazadas y conversión de valores.

## Salida esperada

Coverage.py informa líneas y ramas por archivo. Las pruebas adicionales pasan.

## Resultado y estado final

**PASE** · formats.py: líneas 19/19 (100.0%, base 18), ramas 2/2 (100.0%, base 1). statfiles.py: líneas 82/87 (94.3%, base 77), ramas 28/36 (77.8%, base 26).

[consola.txt](consola.txt) · [Líneas y ramas por archivo en JSON](cobertura.json)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
