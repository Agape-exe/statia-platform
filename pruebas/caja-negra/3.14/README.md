# 3.14 CSV con encabezados y sin registros

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Pasar al subproceso un CSV con dos encabezados y ninguna fila de datos.

## Salida esperada

Informa que no hay registros y no genera un perfil con filas inexistentes.

## Resultado y estado final

**PASE** · pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. CSV con encabezados sin registros → 422: La tabla no contiene registros.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
