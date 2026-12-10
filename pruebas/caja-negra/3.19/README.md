# 3.19 Máximo de filas en CSV

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Configurar un máximo de dos filas por tabla y ejecutar el lector con dos y tres filas de datos.

## Salida esperada

El límite se perfila; la tercera fila devuelve 422 con indicación del límite.

## Resultado y estado final

**PASE** · pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. Límite de 2 filas → se perfilaron 2 Tercera fila → 422: La tabla tiene demasiadas filas: el máximo es de 2 filas por tabla. Divide el archivo.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
