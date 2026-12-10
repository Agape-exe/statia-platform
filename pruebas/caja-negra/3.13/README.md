# 3.13 CSV de cero bytes

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Entregar al subproceso de ingesta un CSV temporal vacío y comprobar la entrada después.

## Salida esperada

Rechazo 422 con indicación de archivo vacío y bytes intactos.

## Resultado y estado final

**PASE** · pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. Entrada de 0 bytes → 422: El archivo está vacío.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
