# 3.2 Lectura tolerante de CSV

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Subproceso real de ingesta con UTF-8, UTF-16, Windows-1252, coma, punto y coma, tabulador, encabezados vacíos e ID 007.

## Salida esperada

Conserva la información, asigna nombre a columnas usadas y omite la columna vacía sin nombre; declara los ajustes.

## Resultado y estado final

**PASE** · Comprobación de bordes local sin red. ================= 3 passed, 7 deselected, 1 warning in 11.20s =================

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
